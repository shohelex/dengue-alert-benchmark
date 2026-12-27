import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dengue_alerts import equity

N = equity.N_WEEKS
SEED = 20261226
Z = 1.96


def windows(onset_week):
    o = onset_week.astype(int).to_numpy()
    return np.maximum(o - 4, 0), np.minimum(o + 8, N - 1)


def gap_and_se(ses, values, cells, years):
    ep = pd.DataFrame({"ses": ses, "detected": values, "cell": cells, "year": years})
    ep = ep[ep["ses"].isin(["low", "high"])]
    gap = ep.loc[ep["ses"] == "low", "detected"].mean() - ep.loc[ep["ses"] == "high", "detected"].mean()
    return float(gap), float(equity.clustered_gap_se(ep)["gap_se_cell_year"])


def placebo(g, alarms, n_boot):
    ep = g[g["epidemic"]]
    lo, hi = windows(ep["onset_week"])
    ep_alarms = alarms[ep["_row"].to_numpy()]
    again = np.array([a[x:y + 1].any() for a, x, y in zip(ep_alarms, lo, hi)])
    assert (again == ep["detected"].astype(bool).to_numpy()).all(), "alarms do not give the detections"
    chance = np.full(len(ep), np.nan)
    lh = g[g["ses"].isin(["low", "high"])].drop_duplicates("cell").sort_values(["city", "ses", "cell"])
    col = {c: i for i, c in enumerate(lh["cell"])}
    rng = np.random.default_rng(SEED)
    w = np.zeros((n_boot, len(lh)), dtype=np.int64)
    for _, s in lh.groupby(["city", "ses"], sort=True):
        idx = np.array([col[c] for c in s["cell"]])
        w[:, idx] = rng.multinomial(len(idx), np.full(len(idx), 1.0 / len(idx)), size=n_boot)
    sums = {t: np.zeros(n_boot) for t in ("low", "high")}
    counts = {t: np.zeros(n_boot) for t in ("low", "high")}
    controls = g[~g["epidemic"]]
    pos = pd.Series(np.arange(len(ep)), index=ep.index)
    for (city, ses, year), e in ep.groupby(["city", "ses", "year"], sort=False):
        k = controls[(controls["city"] == city) & (controls["ses"] == ses) & (controls["year"] == year)]
        if k.empty:
            continue
        ka = alarms[k["_row"].to_numpy()]
        el, eh = windows(e["onset_week"])
        m = np.array([ka[:, x:y + 1].any(axis=1) for x, y in zip(el, eh)], dtype=float)
        p = pos[e.index].to_numpy()
        chance[p] = m.mean(axis=1)
        if ses not in sums or not n_boot:
            continue
        wk = w[:, [col[c] for c in k["cell"]]].astype(float)
        den = wk.sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            ch = (wk @ m.T) / den[:, None]
        we = w[:, [col[c] for c in e["cell"]]].astype(float)
        ok = np.isfinite(ch)
        d = e["detected"].astype(float).to_numpy()[None, :]
        sums[ses] += np.where(ok, we * (d - np.where(ok, ch, 0.0)), 0.0).sum(axis=1)
        counts[ses] += np.where(ok, we, 0.0).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        boot = sums["low"] / counts["low"] - sums["high"] / counts["high"]
    return chance, boot


def preonset_chance(g):
    ep = g[g["epidemic"]]
    rate = g.groupby(["city", "ses"])[["pre_onset_alarms", "pre_onset_weeks"]].sum()
    p = (rate["pre_onset_alarms"] / rate["pre_onset_weeks"]).reindex(pd.MultiIndex.from_frame(ep[["city", "ses"]])).to_numpy()
    lo, hi = windows(ep["onset_week"])
    return 1.0 - (1.0 - p) ** (hi - lo + 1)


def tabulate(folder, label, n_boot):
    d = pd.read_csv(folder / "detail.csv.gz")
    d["_row"] = np.arange(len(d))
    d["epidemic"] = d["epidemic"].astype(bool)
    alarms_path = folder / "alarms.npz"
    alarms = np.load(alarms_path)["alarms"] if alarms_path.exists() else None
    if alarms is not None:
        assert alarms.shape == (len(d), N), (alarms.shape, len(d))
    own = pd.read_csv(folder / "gap_low_minus_high.csv").set_index("rule")
    gaps, thirds = [], []
    for rule, g in d.groupby("rule", sort=False):
        ep = g[g["epidemic"]].copy()
        ep["detected"] = ep["detected"].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0}).astype(float)
        g = g.copy()
        g.loc[ep.index, "detected"] = ep["detected"]
        obs, obs_se = gap_and_se(ep["ses"], ep["detected"], ep["cell"], ep["year"])
        assert np.isclose(obs, own.loc[rule, "gap_low_minus_high"], rtol=0, atol=1e-12), (label, rule, obs)
        assert np.isclose(obs_se, own.loc[rule, "gap_se_cell_year"], rtol=1e-9, atol=1e-12), (label, rule, obs_se)
        row = {"audit": label, "rule": rule, "epidemics_low": int((ep["ses"] == "low").sum()),
               "epidemics_high": int((ep["ses"] == "high").sum()), "observed_gap": obs, "observed_se": obs_se,
               "observed_lo": obs - Z * obs_se, "observed_hi": obs + Z * obs_se}
        pre = preonset_chance(g)
        pg, pse = gap_and_se(ep["ses"], ep["detected"] - pre, ep["cell"], ep["year"])
        row |= {"preonset_gap": pg, "preonset_se": pse, "preonset_lo": pg - Z * pse, "preonset_hi": pg + Z * pse}
        ch = np.full(len(ep), np.nan)
        if alarms is not None:
            ch, boot = placebo(g, alarms, n_boot)
            has = np.isfinite(ch)
            sub = ep[has]
            og, ose = gap_and_se(sub["ses"], sub["detected"], sub["cell"], sub["year"])
            plg, plse = gap_and_se(sub["ses"], sub["detected"] - ch[has], sub["cell"], sub["year"])
            b = boot[np.isfinite(boot)]
            row |= {"no_controls_low": int((~has & (ep["ses"] == "low").to_numpy()).sum()),
                    "no_controls_high": int((~has & (ep["ses"] == "high").to_numpy()).sum()),
                    "observed_gap_with_controls": og, "placebo_gap": plg, "placebo_se": plse,
                    "placebo_lo": plg - Z * plse, "placebo_hi": plg + Z * plse,
                    "placebo_boot_lo": float(np.percentile(b, 2.5)) if b.size else np.nan,
                    "placebo_boot_hi": float(np.percentile(b, 97.5)) if b.size else np.nan,
                    "bootstrap_replicates": int(b.size)}
        gaps.append(row)
        for t in ("low", "middle", "high"):
            m = (ep["ses"] == t).to_numpy()
            thirds.append({"audit": label, "rule": rule, "ses": t, "epidemics": int(m.sum()),
                           "detected_share": float(ep.loc[m, "detected"].mean()) if m.any() else np.nan,
                           "preonset_chance": float(np.nanmean(pre[m])) if m.any() else np.nan,
                           "placebo_epidemics": int(np.isfinite(ch[m]).sum()),
                           "placebo_chance": float(np.nanmean(ch[m])) if np.isfinite(ch[m]).any() else np.nan})
    return gaps, thirds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("audits", nargs="+")
    ap.add_argument("--bootstrap", type=int, default=2000)
    a = ap.parse_args()
    gaps, thirds = [], []
    for f in a.audits:
        folder = Path(f)
        for sub in ("", "matched"):
            if not (folder / sub / "detail.csv.gz").exists():
                continue
            label = folder.name + ("/matched" if sub else "")
            g, t = tabulate(folder / sub, label, a.bootstrap)
            gaps += g
            thirds += t
            print(f"{label}: {len(g)} rules", flush=True)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(gaps).to_csv(out / "chance_gap.csv", index=False)
    pd.DataFrame(thirds).to_csv(out / "chance_by_third.csv", index=False)
    print(f"wrote {out / 'chance_gap.csv'} and chance_by_third.csv", flush=True)


if __name__ == "__main__":
    main()
