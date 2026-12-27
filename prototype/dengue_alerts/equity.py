import numpy as np
import pandas as pd

from . import realcheck

N_WEEKS = 52


def week_bins(ts):
    ts = pd.to_datetime(pd.Series(ts).reset_index(drop=True))
    return ts.dt.year.to_numpy(), ((ts.dt.dayofyear.to_numpy() - 1) // 7)


def cell_year_matrix(cells, years, bins, values=None):
    df = pd.DataFrame({"cell": cells, "year": years, "bin": bins,
                       "value": 1.0 if values is None else np.asarray(values, float)})
    df = df[df["bin"] < N_WEEKS]
    out = {}
    for (cell, year), g in df.groupby(["cell", "year"]):
        arr = np.zeros(N_WEEKS)
        np.add.at(arr, g["bin"].to_numpy(), g["value"].to_numpy())
        out.setdefault(cell, {})[int(year)] = arr
    return out


def cell_year_max(cells, years, bins, values):
    df = pd.DataFrame({"cell": cells, "year": years, "bin": bins, "value": np.asarray(values, float)})
    df = df[df["bin"] < N_WEEKS]
    out = {}
    for (cell, year), g in df.groupby(["cell", "year"]):
        arr = np.zeros(N_WEEKS)
        np.maximum.at(arr, g["bin"].to_numpy(), g["value"].to_numpy())
        out.setdefault(cell, {})[int(year)] = arr
    return out


def ses_tertiles(ses_by_cell):
    s = pd.Series(ses_by_cell)
    return pd.qcut(s.rank(method="first"), 3, labels=["low", "middle", "high"]).astype(str)


def audit(truth, reports, tertile, detectors, flags=None, years=None, onset_kw=None):
    onset_kw = onset_kw or {"baseline_weeks": 16, "min_count": 5}
    rows = []
    for cell, by_year in truth.items():
        rep = reports.get(cell, {})
        for year in sorted(by_year):
            if years is not None and year not in years:
                continue
            onset = realcheck.define_onset(by_year[year], **onset_kw)
            y = rep.get(year, np.zeros(N_WEEKS))
            history = [rep.get(k, np.zeros(N_WEEKS)) for k in sorted(by_year) if k < year]
            base = {"cell": cell, "year": year, "ses": tertile[cell], "true_onsets": float(by_year[year].sum()),
                    "reports": float(y.sum()), "onset_week": onset}
            for name, fn in detectors.items():
                rows.append({**base, "rule": name, **realcheck.evaluate_unit_season(fn(y, history, np.nan), onset)})
            for name, by_cell in (flags or {}).items():
                arr = by_cell.get(cell, {}).get(year, np.zeros(N_WEEKS, bool))
                rows.append({**base, "rule": name, **realcheck.evaluate_unit_season(arr, onset)})
    return pd.DataFrame(rows)


def audit_matched(truth, reports, tertile, scorers, target=1.0, point_scores=None, years=None, onset_kw=None):
    onset_kw = onset_kw or {"baseline_weeks": 16, "min_count": 5}
    rules = {**{k: v[1:] for k, v in scorers.items()}, **{k: v[1:] for k, v in (point_scores or {}).items()}}
    base, onsets, pre, score = [], [], [], {name: [] for name in rules}
    for cell, by_year in truth.items():
        rep = reports.get(cell, {})
        for year in sorted(by_year):
            if years is not None and year not in years:
                continue
            onset = realcheck.define_onset(by_year[year], **onset_kw)
            y = rep.get(year, np.zeros(N_WEEKS))
            history = [rep.get(k, np.zeros(N_WEEKS)) for k in sorted(by_year) if k < year]
            base.append({"cell": cell, "year": year, "ses": tertile[cell], "true_onsets": float(by_year[year].sum()),
                         "reports": float(y.sum()), "onset_week": onset})
            onsets.append(onset)
            quiet = np.zeros(N_WEEKS, bool)
            quiet[:realcheck.evaluate_unit_season(np.zeros(N_WEEKS, bool), onset)["pre_onset_weeks"]] = True
            pre.append(quiet)
            for name, (fn, _, _) in scorers.items():
                score[name].append(np.asarray(fn(y, history, np.nan), float))
            for name, (by_cell, _, _) in (point_scores or {}).items():
                score[name].append(np.asarray(by_cell.get(cell, {}).get(year, np.zeros(N_WEEKS)), float))
    pre = np.array(pre, bool).reshape(-1, N_WEEKS)
    weeks = int(pre.sum())
    rows, chosen = [], []
    for name, (grid, strict) in rules.items():
        grid = np.asarray(grid, float)
        s = np.array(score[name], float).reshape(-1, N_WEEKS)
        if not weeks or not grid.size:
            continue
        rates = np.array([52.0 * (((s > thr) if strict else (s >= thr)) & pre).sum() / weeks for thr in grid])
        gap = np.abs(rates - target)
        best = np.flatnonzero(np.isclose(gap, gap.min(), rtol=0, atol=1e-12))
        best = best[np.isclose(rates[best], rates[best].min(), rtol=0, atol=1e-12)]
        i = int(best[np.argmin(grid[best])])
        alarms = (s > grid[i]) if strict else (s >= grid[i])
        for b, a, onset in zip(base, alarms, onsets):
            rows.append({**b, "rule": name, **realcheck.evaluate_unit_season(a, onset)})
        chosen.append({"rule": name, "threshold": float(grid[i]), "target_false_alarms_per_cell_year": float(target),
                       "pre_onset_false_alarms_per_cell_year": float(rates[i]), "cell_years": len(base),
                       "at_grid_end": bool(grid[i] in (grid.min(), grid.max()))})
    return pd.DataFrame(rows), pd.DataFrame(chosen)


def clustered_gap_se(ep, clusters=("cell", "year")):
    low = (ep["ses"] == "low").to_numpy()
    d = ep["detected"].astype(float).to_numpy()
    n_l, n_h = low.sum(), (~low).sum()
    if n_l == 0 or n_h == 0:
        return {"gap_se_cell": np.nan, "gap_se_year": np.nan, "gap_se_cell_year": np.nan}
    resid = d - np.where(low, d[low].mean(), d[~low].mean())
    psi = np.where(low, 1.0 / n_l, -1.0 / n_h) * resid

    def v(keys):
        return float((pd.Series(psi).groupby(keys).sum() ** 2).sum())

    cell = ep[clusters[0]].astype(str).to_numpy()
    year = ep[clusters[1]].astype(str).to_numpy()
    v_cell, v_year, v_row = v(cell), v(year), float(np.sum(psi ** 2))
    two = v_cell + v_year - v_row
    if two < 0:
        two = max(v_cell, v_year)
    return {"gap_se_cell": np.sqrt(v_cell), "gap_se_year": np.sqrt(v_year), "gap_se_cell_year": np.sqrt(two),
            "year_clusters": int(len(set(year)))}


def summarise(detail):
    def agg(g):
        ep = g[g["epidemic"]]
        weeks = g["pre_onset_weeks"].sum()
        return pd.Series({"cell_years": len(g), "epidemics": len(ep),
                          "detected_share": ep["detected"].astype(float).mean() if len(ep) else np.nan,
                          "warned_by_onset_share": ep["detected_by_onset"].astype(float).mean() if len(ep) else np.nan,
                          "median_lag_weeks": ep["lag"].median() if len(ep) else np.nan,
                          "pre_onset_false_alarms_per_cell_year": 52.0 * g["pre_onset_alarms"].sum() / weeks if weeks else np.nan,
                          "reports_per_true_case": g["reports"].sum() / max(g["true_onsets"].sum(), 1.0)})
    table = detail.groupby(["rule", "ses"]).apply(agg, include_groups=False).reset_index()
    gaps = []
    for rule, g in table.groupby("rule"):
        t = g.set_index("ses")
        if {"low", "high"} <= set(t.index) and t.loc["low", "epidemics"] and t.loc["high", "epidemics"]:
            pl, ph = t.loc["low", "detected_share"], t.loc["high", "detected_share"]
            nl, nh = t.loc["low", "epidemics"], t.loc["high", "epidemics"]
            ep = detail[(detail["rule"] == rule) & detail["epidemic"].astype(bool) & detail["ses"].isin(["low", "high"])]
            gaps.append({"rule": rule, "detected_low": pl, "detected_high": ph, "gap_low_minus_high": pl - ph,
                         "gap_se": float(np.sqrt(pl * (1 - pl) / nl + ph * (1 - ph) / nh)),
                         **clustered_gap_se(ep)})
    return table, pd.DataFrame(gaps)
