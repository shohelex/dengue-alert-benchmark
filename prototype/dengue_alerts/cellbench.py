import h3
import numpy as np
import pandas as pd

from . import alerts
from .alerts import inject_outbreak

WEEKS_PER_YEAR = 52.0


def _cells_of(reports, res):
    if "h3_cell" in reports:
        return reports["h3_cell"].to_numpy()
    return np.array([h3.latlng_to_cell(a, b, res) for a, b in zip(reports["lat"], reports["lon"])], dtype=object)


def _week_start(ts):
    ts = pd.to_datetime(ts)
    if ts.dt.tz is not None:
        ts = ts.dt.tz_localize(None)
    return ts.dt.to_period("W-SAT").dt.start_time


def _select(reports, statuses):
    sel = reports[reports["case_status"].isin(statuses)]
    need = ["submitted_at"] + (["h3_cell"] if "h3_cell" in sel else ["lat", "lon"])
    return sel.dropna(subset=need)


def build_cell_weeks(reports, res=8, statuses=("confirmed", "suspected"), cells=None, start=None, end=None):
    sel = _select(reports, statuses)
    df = pd.DataFrame({"h3_cell": _cells_of(sel, res), "week": _week_start(sel["submitted_at"]).to_numpy()})
    cnt = df.groupby(["h3_cell", "week"]).size().rename("count")
    all_cells = set(df["h3_cell"])
    if cells is not None:
        all_cells |= set(cells)
    bounds = list(df["week"])
    for b in (start, end):
        if b is not None:
            bounds.append(_week_start(pd.Series([pd.Timestamp(b)])).iloc[0])
    if not all_cells or not bounds:
        return pd.DataFrame({"h3_cell": pd.Series(dtype=object), "week": pd.Series(dtype="datetime64[ns]"),
                             "count": pd.Series(dtype=int)})
    weeks = pd.date_range(min(bounds), max(bounds), freq="7D")
    idx = pd.MultiIndex.from_product([sorted(all_cells), weeks], names=["h3_cell", "week"])
    out = cnt.reindex(idx, fill_value=0).reset_index()
    out["count"] = out["count"].astype(int)
    return out


def rolling_window_flags(reports, window_days, threshold=10, res=8, statuses=("confirmed", "suspected")):
    sel = _select(reports, statuses)
    df = pd.DataFrame({"h3_cell": _cells_of(sel, res),
                       "day": pd.to_datetime(sel["submitted_at"]).dt.floor("D").to_numpy()})
    if df.empty:
        return pd.DataFrame(columns=["h3_cell", "week", "alert"])
    days = pd.date_range(df["day"].min(), df["day"].max(), freq="D")
    daily = df.groupby(["h3_cell", "day"]).size().unstack("h3_cell").reindex(days, fill_value=0).fillna(0)
    roll = daily.rolling(window_days, min_periods=1).sum() >= threshold
    roll.index.name = "day"
    long = roll.stack().rename("alert").reset_index()
    long["week"] = _week_start(long["day"])
    return long.groupby(["h3_cell", "week"])["alert"].any().reset_index()


def _footprint_cells(centre, cell_set):
    return [centre] + [c for c in h3.grid_disk(centre, 1) if c != centre and c in cell_set]


def inject_cell_outbreaks(cell_weeks, n_outbreaks, sizes, rng, duration_sd=0.5, centre_share=0.5,
                          season_len=52, start_range=None, max_tries=2000, centre_p=None):
    cw = cell_weeks.sort_values(["h3_cell", "week"]).reset_index(drop=True)
    cells = list(dict.fromkeys(cw["h3_cell"]))
    weeks = np.sort(cw["week"].unique())
    n_c, n_w = len(cells), len(weeks)
    if len(cw) != n_c * n_w:
        raise ValueError("cell_weeks must be zero-filled (every cell has every week)")
    cidx = {c: i for i, c in enumerate(cells)}
    base = cw["count"].to_numpy(int).reshape(n_c, n_w)
    extra = np.zeros_like(base)
    truth = np.full((n_c, n_w), -1, dtype=int)
    if start_range is None:
        lo = max(0, n_w - season_len) + 4
        start_range = (lo, max(lo + 1, n_w - 8))
    if not (0 <= start_range[0] < start_range[1] <= n_w):
        raise ValueError(f"start_range {tuple(start_range)} does not fit {n_w} weeks")
    rows = []
    cell_set = set(cells)
    for o in range(n_outbreaks):
        for _ in range(max_tries):
            size = int(rng.choice(np.asarray(sizes)))
            centre = cells[int(rng.integers(n_c) if centre_p is None else rng.choice(n_c, p=centre_p))]
            start = int(rng.integers(start_range[0], start_range[1]))
            fp = [cidx[c] for c in _footprint_cells(centre, cell_set)]
            y, flag = inject_outbreak(np.zeros(n_w), start, size, rng, duration_sd)
            if (truth[np.ix_(fp, np.where(flag)[0])] < 0).all():
                break
        else:
            raise ValueError("could not place non-overlapping outbreaks; lower n_outbreaks")
        w = np.full(len(fp), (1 - centre_share) / max(len(fp) - 1, 1))
        w[0] = centre_share if len(fp) > 1 else 1.0
        for t in np.nonzero(y)[0]:
            extra[fp, t] += rng.multinomial(int(y[t]), w)
        truth[np.ix_(fp, np.where(flag)[0])] = o
        rows.append({"outbreak_id": o, "centre": centre, "size": size, "start_index": start,
                     "start_week": pd.Timestamp(weeks[start]), "n_cells": len(fp),
                     "duration_weeks": int(flag.sum())})
    out = cw.copy()
    out["baseline_count"] = base.ravel()
    out["outbreak_cases"] = extra.ravel()
    out["count"] = (base + extra).ravel()
    out["outbreak_id"] = truth.ravel()
    return out, pd.DataFrame(rows)


def shrunken_yield(reports_by_cell, true_by_cell, prior_cases=50.0):
    t = true_by_cell.astype(float)
    r = reports_by_cell.reindex(t.index, fill_value=0).astype(float)
    overall = r.sum() / max(t.sum(), 1.0)
    return ((r + prior_cases * overall) / (t + prior_cases)).clip(0.0, 1.0)


def thin_outbreaks(cell_weeks_with_truth, yield_by_cell, rng):
    out = cell_weeks_with_truth.copy()
    p = out["h3_cell"].map(yield_by_cell).fillna(float(yield_by_cell.mean())).to_numpy()
    out["outbreak_true_cases"] = out["outbreak_cases"]
    out["outbreak_cases"] = rng.binomial(out["outbreak_cases"].to_numpy(int), p)
    out["count"] = out["baseline_count"] + out["outbreak_cases"]
    return out


MISSPEC = ("none", "saturation", "drift", "delay")


def reporting_profile(weekly_total, scenario, season_len=52, delay_share=0.4):
    v = np.asarray(weekly_total, float)
    p = np.ones(v.size)
    if scenario == "saturation":
        p = 1.0 / (1.0 + v / max(2.0 * float(np.median(v[v > 0])) if (v > 0).any() else 1.0, 1.0))
    elif scenario == "drift":
        pos = (np.arange(v.size) - v.size) % season_len
        p = 1.0 - 0.5 * pos / (season_len - 1)
    elif scenario not in ("none", "delay"):
        raise ValueError(f"unknown scenario {scenario!r}")
    return p, (delay_share if scenario == "delay" else 0.0)


def distort_counts(counts, p, delayed, rng):
    c = rng.binomial(np.asarray(counts, int), np.broadcast_to(p, np.shape(counts)))
    if delayed > 0:
        late = rng.binomial(c, delayed)
        c = c - late
        c[..., 1:] += late[..., :-1]
    return c


def distort_truth(cell_weeks_with_truth, scenario, rng, season_len=52):
    cw = cell_weeks_with_truth.sort_values(["h3_cell", "week"]).reset_index(drop=True)
    cells, y, _ = _matrices(cw)
    n_w = y.shape[1]
    base = cw["baseline_count"].to_numpy(int).reshape(len(cells), n_w)
    extra = cw["outbreak_cases"].to_numpy(int).reshape(len(cells), n_w)
    p, delayed = reporting_profile((base + extra).sum(axis=0), scenario, season_len)
    out = cw.copy()
    if scenario != "none":
        b2, e2 = distort_counts(base, p, delayed, rng), distort_counts(extra, p, delayed, rng)
        out["baseline_count"], out["outbreak_cases"] = b2.ravel(), e2.ravel()
        out["count"] = out["baseline_count"] + out["outbreak_cases"]
    weeks = np.sort(cw["week"].unique())
    return out, pd.Series(p, index=pd.to_datetime(weeks)), delayed


def distort_points(points, p_by_week, delayed, rng, time_col="submitted_at"):
    if points.empty:
        return points
    wk = _week_start(points[time_col])
    p = wk.map(p_by_week).fillna(1.0).to_numpy()
    keep = rng.random(len(points)) < p
    out = points[keep].copy()
    if delayed > 0:
        late = rng.random(len(out)) < delayed
        out.loc[late, time_col] = pd.to_datetime(out.loc[late, time_col]) + pd.Timedelta(days=7)
    return out


def _matrices(cw):
    cw = cw.sort_values(["h3_cell", "week"])
    cells = list(dict.fromkeys(cw["h3_cell"]))
    n_w = cw["week"].nunique()
    if len(cw) != len(cells) * n_w:
        raise ValueError("cell_weeks must be zero-filled (every cell has every week)")
    y = cw["count"].to_numpy(int).reshape(len(cells), n_w)
    ob = cw["outbreak_id"].to_numpy(int).reshape(len(cells), n_w) if "outbreak_id" in cw else np.full(y.shape, -1)
    return cells, y, ob


def _split(y_row, season_len):
    cur_start = max(0, y_row.size - season_len)
    hist = [y_row[s:s + season_len] for s in range(cur_start % season_len, cur_start, season_len)]
    return y_row[cur_start:], hist


def _run(fn, y, populations, cells, season_len):
    out = []
    for i, c in enumerate(cells):
        cur, hist = _split(y[i], season_len)
        out.append(np.asarray(fn(cur, hist, populations.get(c, 1)), dtype=float))
    return np.vstack(out)


def _score(alert, ob, starts, durations):
    ids = np.array(sorted(starts))
    delays = np.full(ids.size, np.nan)
    for k, o in enumerate(ids):
        hit = (alert & (ob == o)).any(axis=0)
        if hit.any():
            delays[k] = int(np.argmax(hit)) - starts[o]
    non = ob < 0
    n_alert = int(alert.sum())
    fpr = float(alert[non].mean()) if non.any() else 0.0
    penal = np.where(np.isnan(delays), [durations[o] for o in ids], delays) if ids.size else delays
    return {"ids": ids, "delays": delays, "false_positive_rate": fpr,
            "false_alarms_per_cell_year": fpr * WEEKS_PER_YEAR,
            "ppv": int((alert & ~non).sum()) / n_alert if n_alert else np.nan,
            "mean_delay": float(np.nanmean(delays)) if np.isfinite(delays).any() else np.nan,
            "mean_delay_penalised": float(np.mean(penal)) if ids.size else np.nan,
            "sensitivity": float(np.isfinite(delays).mean()) if ids.size else np.nan}


def _truth(ob_cur):
    starts, durations = {}, {}
    for o in np.unique(ob_cur[ob_cur >= 0]):
        cols = np.where((ob_cur == o).any(axis=0))[0]
        starts[o], durations[o] = int(cols.min()), int(cols.size)
    return starts, durations


def _summary_rows(name, s, size_of):
    groups = [("all", np.ones(s["ids"].size, bool))]
    if size_of:
        sz = np.array([size_of.get(o, np.nan) for o in s["ids"]])
        groups += [(v, sz == v) for v in sorted(set(sz[np.isfinite(sz)]))]
    rows = []
    for label, m in groups:
        d = s["delays"][m]
        fin = d[np.isfinite(d)]
        rows.append({"detector": name, "size": label, "n_outbreaks": int(m.sum()),
                     "sensitivity": float(fin.size / m.sum()) if m.sum() else np.nan,
                     "median_delay": float(np.median(fin)) if fin.size else np.nan,
                     "mean_delay": float(fin.mean()) if fin.size else np.nan,
                     "false_positive_rate": s["false_positive_rate"],
                     "false_alarms_per_cell_year": s["false_alarms_per_cell_year"], "ppv": s["ppv"]})
    return rows


def _flag_score(flags, cell_weeks_with_truth, season_len):
    cells, y, ob = _matrices(cell_weeks_with_truth)
    weeks = np.sort(cell_weeks_with_truth["week"].unique())
    alert = np.zeros(y.shape, bool)
    f = flags[flags["alert"].astype(bool)]
    ci = {c: i for i, c in enumerate(cells)}
    wi = {pd.Timestamp(w): j for j, w in enumerate(weeks)}
    for c, w in zip(f["h3_cell"], f["week"]):
        i, j = ci.get(c), wi.get(pd.Timestamp(w))
        if i is not None and j is not None:
            alert[i, j] = True
    cur = max(0, y.shape[1] - season_len)
    starts, durations = _truth(ob[:, cur:])
    return _score(alert[:, cur:], ob[:, cur:], starts, durations)


def evaluate_flags(flags, cell_weeks_with_truth, name="flags", season_len=52, outbreaks=None):
    size_of = dict(zip(outbreaks["outbreak_id"], outbreaks["size"])) if outbreaks is not None and len(outbreaks) else {}
    return pd.DataFrame(_summary_rows(name, _flag_score(flags, cell_weeks_with_truth, season_len), size_of))


def flags_amoc_point(flags, cell_weeks_with_truth, rule, threshold, season_len=52):
    s = _flag_score(flags, cell_weeks_with_truth, season_len)
    return {"rule": rule, "threshold": float(threshold),
            **{k: s[k] for k in ("false_alarms_per_cell_year", "mean_delay", "mean_delay_penalised",
                                 "sensitivity", "ppv")}}


def evaluate(detectors, cell_weeks_with_truth, populations=None, sweeps=None, season_len=52, outbreaks=None):
    populations = populations or {}
    cw = cell_weeks_with_truth
    cells, y, ob = _matrices(cw)
    ob_cur = ob[:, max(0, y.shape[1] - season_len):]
    starts, durations = _truth(ob_cur)
    size_of = {}
    if outbreaks is not None and len(outbreaks):
        size_of = dict(zip(outbreaks["outbreak_id"], outbreaks["size"]))
    rows = []
    for name, fn in detectors.items():
        alert = _run(fn, y, populations, cells, season_len).astype(bool)
        rows += _summary_rows(name, _score(alert, ob_cur, starts, durations), size_of)
    amoc = []
    for name, (score_fn, thresholds) in (sweeps or {}).items():
        score = _run(score_fn, y, populations, cells, season_len)
        for thr in thresholds:
            s = _score(score >= thr, ob_cur, starts, durations)
            amoc.append({"rule": name, "threshold": float(thr),
                         **{k: s[k] for k in ("false_alarms_per_cell_year", "mean_delay", "mean_delay_penalised",
                                              "sensitivity", "ppv")}})
    return pd.DataFrame(rows), pd.DataFrame(amoc)


def _prev_week(history):
    return float(history[-1][-1]) if history and len(history[-1]) else 0.0


def window_7d_score(y, history, pop):
    return np.asarray(y, dtype=float)


def window_14d_score(y, history, pop):
    y = np.asarray(y, dtype=float)
    return y + np.concatenate([[_prev_week(history)], y[:-1]])


def rate_score(y, history, pop):
    return np.asarray(y, dtype=float) / max(pop, 1) * 1e5


def ears_c1_score(y, history, pop):
    return alerts._ears(y, 0, 3.0)


def ears_c3_score(y, history, pop):
    s = np.concatenate([[0.0, 0.0], np.maximum(alerts._ears(y, 2, 2.0) - 1.0, 0)])
    return s[2:] + s[1:-1] + s[:-2]


CELL_DETECTORS = {
    **alerts.DETECTORS,
    "fixed_count_7d_10": lambda y, h, pop: window_7d_score(y, h, pop) >= 10,
    "fixed_count_14d_10": lambda y, h, pop: window_14d_score(y, h, pop) >= 10,
}

THRESHOLD_SWEEPS = {
    "fixed_count_7d": (window_7d_score, np.arange(1, 31)),
    "fixed_count_14d": (window_14d_score, np.arange(1, 41)),
    "rate_per_100k": (rate_score, np.array([1, 2, 5, 10, 20, 50, 100, 200, 500], float)),
    "ears_c1": (ears_c1_score, np.arange(0.5, 6.01, 0.5)),
    "ears_c3": (ears_c3_score, np.arange(0.5, 8.01, 0.5)),
}


def at_matched_false_alarms(amoc, target=1.0):
    rows = []
    for rule, g in amoc.groupby("rule", sort=False):
        ok = g[g["false_alarms_per_cell_year"] <= target]
        if ok.empty:
            rows.append({"rule": rule, "target_false_alarms_per_cell_year": target, "threshold": np.nan,
                         "false_alarms_per_cell_year": np.nan, "mean_delay_penalised": np.nan,
                         "mean_delay": np.nan, "sensitivity": np.nan, "ppv": np.nan})
            continue
        best = ok.sort_values(["mean_delay_penalised", "false_alarms_per_cell_year"]).iloc[0]
        rows.append({"rule": rule, "target_false_alarms_per_cell_year": target, **{
            k: best[k] for k in ("threshold", "false_alarms_per_cell_year", "mean_delay_penalised",
                                 "mean_delay", "sensitivity", "ppv")}})
    return pd.DataFrame(rows)


def benchmark(cell_weeks, populations, rng, n_outbreaks=10, sizes=(10, 25, 50), detectors=None,
              sweeps=None, season_len=52, **inject_kw):
    cw, obs = inject_cell_outbreaks(cell_weeks, n_outbreaks, sizes, rng, season_len=season_len, **inject_kw)
    summary, amoc = evaluate(CELL_DETECTORS if detectors is None else detectors, cw, populations,
                             THRESHOLD_SWEEPS if sweeps is None else sweeps, season_len, obs)
    return cw, obs, summary, amoc
