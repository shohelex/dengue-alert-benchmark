import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

METRICS = ["mean_delay_penalised", "sensitivity", "false_alarms_per_cell_year", "ppv"]
REFERENCE = {"main": "ears_c1", "federated": "fed_central"}


def load(root):
    matched, amoc = [], []
    for seed_dir in sorted(Path(root).glob("seed_*")):
        seed = int(re.sub(r"\D", "", seed_dir.name))
        for city_dir in sorted(p for p in seed_dir.iterdir() if (p / "amoc.csv").exists()):
            for fam, mfile, afile in (("main", "matched_1fa_per_52_cell_weeks.csv", "amoc.csv"),
                                      ("federated", "federated_matched_1fa_per_52_cell_weeks.csv",
                                       "federated_amoc.csv")):
                m = pd.read_csv(city_dir / mfile).assign(seed=seed, city=city_dir.name, family=fam)
                a = pd.read_csv(city_dir / afile).assign(seed=seed, city=city_dir.name, family=fam)
                matched.append(m)
                amoc.append(a[~a["rule"].str.endswith("@default")])
    if not matched:
        raise SystemExit(f"no seed_*/<city> folders under {root}")
    return pd.concat(matched, ignore_index=True), pd.concat(amoc, ignore_index=True)


def _describe(values):
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    n = v.size
    sd = float(v.std(ddof=1)) if n > 1 else np.nan
    return {"mean": float(v.mean()) if n else np.nan, "sd": sd, "mcse": sd / math.sqrt(n) if n > 1 else np.nan, "n": n}


def in_sample(matched):
    rows = []
    for (fam, city, rule), g in matched.groupby(["family", "city", "rule"]):
        row = {"family": fam, "city": city, "rule": rule, "seeds_reaching_target": int(g["threshold"].notna().sum()),
               "seeds": int(g["seed"].nunique())}
        for m in METRICS:
            for k, v in _describe(g[m]).items():
                row[f"{m}_{k}"] = v
        rows.append(row)
    return pd.DataFrame(rows)


def _choose(train, target):
    n_seeds = train["seed"].nunique()
    agg = train.groupby("threshold").agg(fa=("false_alarms_per_cell_year", "mean"),
                                         delay=("mean_delay_penalised", "mean"), n=("seed", "nunique"))
    agg = agg[(agg["n"] == n_seeds) & (agg["fa"] <= target)]
    return np.nan if agg.empty else float(agg.sort_values(["delay", "fa"]).index[0])


def cross_fitted(amoc, target=1.0):
    rows = []
    for (fam, city, rule), g in amoc.groupby(["family", "city", "rule"]):
        seeds = np.sort(g["seed"].unique())
        halves = (seeds[::2], seeds[1::2])
        scored, chosen = [], []
        for train_s, test_s in (halves, halves[::-1]):
            if len(train_s) == 0 or len(test_s) == 0:
                continue
            thr = _choose(g[g["seed"].isin(train_s)], target)
            chosen.append(thr)
            if np.isfinite(thr):
                scored.append(g[g["seed"].isin(test_s) & np.isclose(g["threshold"], thr)])
        row = {"family": fam, "city": city, "rule": rule, "thresholds_chosen": ";".join(f"{t:g}" for t in chosen)}
        test = pd.concat(scored) if scored else g.iloc[0:0]
        row["seeds_scored"] = int(test["seed"].nunique())
        for m in METRICS:
            for k, v in _describe(test[m]).items():
                row[f"{m}_{k}"] = v
        rows.append(row)
    return pd.DataFrame(rows)


def cross_fitted_per_seed(amoc, target=1.0):
    rows = []
    for (fam, city, rule), g in amoc.groupby(["family", "city", "rule"]):
        seeds = np.sort(g["seed"].unique())
        halves = (seeds[::2], seeds[1::2])
        for train_s, test_s in (halves, halves[::-1]):
            if len(train_s) == 0 or len(test_s) == 0:
                continue
            thr = _choose(g[g["seed"].isin(train_s)], target)
            if np.isfinite(thr):
                rows.append(g[g["seed"].isin(test_s) & np.isclose(g["threshold"], thr)])
    return pd.concat(rows, ignore_index=True) if rows else amoc.iloc[0:0]


def paired_cross_fitted(amoc, reference=None, target=1.0, metric="mean_delay_penalised"):
    return paired_vs_reference(cross_fitted_per_seed(amoc, target), metric, reference)


def transferred(amoc_train, amoc_test, target=1.0):
    rows = []
    for (fam, city, rule), test in amoc_test.groupby(["family", "city", "rule"]):
        train = amoc_train[(amoc_train["family"] == fam) & (amoc_train["city"] == city) & (amoc_train["rule"] == rule)]
        thr = _choose(train, target) if len(train) else np.nan
        scored = test[np.isclose(test["threshold"], thr)] if np.isfinite(thr) else test.iloc[0:0]
        row = {"family": fam, "city": city, "rule": rule, "thresholds_chosen": f"{thr:g}",
               "seeds_scored": int(scored["seed"].nunique())}
        for m in METRICS:
            for k, v in _describe(scored[m]).items():
                row[f"{m}_{k}"] = v
        rows.append(row)
    return pd.DataFrame(rows)


def paired_vs_reference(matched, metric="mean_delay_penalised", reference=None):
    reference = REFERENCE if reference is None else reference
    rows = []
    for (fam, city), g in matched.groupby(["family", "city"]):
        if fam not in reference:
            continue
        ref = reference[fam]
        wide = g.pivot_table(index="seed", columns="rule", values=metric)
        if ref not in wide:
            continue
        for rule in wide.columns:
            if rule == ref:
                continue
            d = (wide[rule] - wide[ref]).dropna()
            row = {"family": fam, "city": city, "rule": rule, "reference": ref}
            row.update({f"diff_{k}": v for k, v in _describe(d).items()})
            rows.append(row)
    return pd.DataFrame(rows)


def seeds_needed(table, target_mcse=0.1, metric="mean_delay_penalised"):
    out = table[["family", "city", "rule", f"{metric}_sd"]].copy()
    out["target_mcse_weeks"] = target_mcse
    out["seeds_needed"] = np.ceil((out[f"{metric}_sd"] / target_mcse) ** 2)
    return out


def summary_markdown(cf):
    lines = ["# Multi-seed alert benchmark (cross-fitted thresholds)", "",
             "Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the",
             "other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.", ""]
    for fam, g in cf.groupby("family"):
        lines += [f"## {'All report streams' if fam == 'main' else 'Facility stream (federated)'}", ""]
        wide = g.assign(cell=g.apply(lambda r: "n/a" if not np.isfinite(r["mean_delay_penalised_mean"]) else
                                     f"{r['mean_delay_penalised_mean']:.2f} ± {r['mean_delay_penalised_mcse']:.2f}", axis=1))
        tab = wide.pivot(index="rule", columns="city", values="cell")
        order = g.groupby("rule")["mean_delay_penalised_mean"].mean().sort_values().index
        tab = tab.reindex(order)
        lines.append("| Rule | " + " | ".join(tab.columns) + " |")
        lines.append("|---|" + "---|" * len(tab.columns))
        for rule, r in tab.iterrows():
            lines.append(f"| {rule} | " + " | ".join(str(x) for x in r.values) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--target-fa", type=float, default=1.0)
    ap.add_argument("--target-mcse", type=float, default=0.1)
    ap.add_argument("--train-root", help="choose thresholds on this run instead (writes transferred.csv)")
    a = ap.parse_args()
    root = Path(a.root)
    matched, amoc = load(root)
    if a.train_root:
        transferred(load(Path(a.train_root))[1], amoc, a.target_fa).to_csv(root / "transferred.csv", index=False)
    ins = in_sample(matched)
    cf = cross_fitted(amoc, a.target_fa)
    ins.to_csv(root / "in_sample.csv", index=False)
    cf.to_csv(root / "cross_fitted.csv", index=False)
    paired_vs_reference(matched).to_csv(root / "paired_vs_reference.csv", index=False)
    paired_vs_reference(matched, reference={"federated": "fed_central_z"}).to_csv(root / "paired_vs_central_z.csv", index=False)
    paired_cross_fitted(amoc, target=a.target_fa).to_csv(root / "paired_cf_vs_reference.csv", index=False)
    paired_cross_fitted(amoc, reference={"federated": "fed_central_z"}, target=a.target_fa).to_csv(
        root / "paired_cf_vs_central_z.csv", index=False)
    seeds_needed(ins, a.target_mcse).to_csv(root / "seeds_needed.csv", index=False)
    (root / "summary.md").write_text(summary_markdown(cf), encoding="utf-8")
    print(f"{matched['seed'].nunique()} seeds, {matched['city'].nunique()} cities -> {root}", file=sys.stderr)


if __name__ == "__main__":
    main()
