import numpy as np
import pandas as pd


def weekly_estimate(weekly, min_days=5):
    w = weekly.copy()
    ok = w["observed_days"] >= min_days
    w["value"] = np.where(ok, w["admissions"].astype(float) * 7.0 / w["observed_days"].clip(lower=1), np.nan)
    return w


def season_arrays(weekly, unit_col="unit", week_col="week", value_col="value", start_month=1, n_weeks=52,
                  max_missing=4):
    out = {}
    w = weekly[[unit_col, week_col, value_col]].copy()
    w[week_col] = pd.to_datetime(w[week_col])
    years = range(w[week_col].dt.year.min() - 1, w[week_col].dt.year.max() + 1)
    for unit, g in w.groupby(unit_col):
        s = g.set_index(week_col)[value_col].sort_index()
        seasons = {}
        for y in years:
            first = pd.Timestamp(y, start_month, 1)
            first += pd.Timedelta(days=(6 - first.day_of_week) % 7)
            idx = pd.date_range(first, periods=n_weeks, freq="7D")
            arr = s.reindex(idx)
            if arr.isna().sum() > max_missing:
                continue
            seasons[y] = arr.interpolate(limit_direction="both").to_numpy(float)
        if seasons:
            out[unit] = seasons
    return out


def _poisson_loglinear(y, iters=30):
    s = np.arange(y.size, dtype=float)
    a, b = np.log(max(y.mean(), 0.5)), 0.0
    for _ in range(iters):
        mu = np.exp(np.clip(a + b * s, -30, 30))
        g = np.array([np.sum(y - mu), np.sum((y - mu) * s)])
        h = np.array([[mu.sum(), (mu * s).sum()], [(mu * s).sum(), (mu * s * s).sum()]])
        try:
            step = np.linalg.solve(h, g)
        except np.linalg.LinAlgError:
            break
        a, b = a + step[0], b + step[1]
        if np.abs(step).max() < 1e-8:
            break
    mu = np.exp(np.clip(a + b * s, -30, 30))
    return a, b, float(np.sum(y * np.log(mu) - mu))


def changepoint_onset(y, baseline_weeks=16, ratio=2.0, min_count=5.0, persist=3):
    y = np.asarray(y, float)
    on = define_onset(y, baseline_weeks, ratio, min_count, persist)
    if on is None:
        return None
    filled = np.where(np.isfinite(y), y, -np.inf)
    peak = on + int(np.argmax(filled[on:]))
    best, best_ll = None, -np.inf
    for t in range(baseline_weeks, peak - 1):
        pre, post = y[:t], y[t:peak + 1]
        pre = pre[np.isfinite(pre)]
        ok = np.isfinite(post)
        if pre.size == 0 or ok.sum() < 3:
            continue
        lam = max(pre.mean(), 1e-9)
        ll0 = float(np.sum(pre * np.log(lam) - lam))
        s = np.arange(post.size, dtype=float)[ok]
        a, b, _ = _poisson_loglinear(post[ok] if ok.all() else np.interp(np.arange(post.size), s, post[ok]))
        if b <= 0:
            continue
        mu = np.exp(np.clip(a + b * s, -30, 30))
        ll = ll0 + float(np.sum(post[ok] * np.log(mu) - mu))
        if ll > best_ll:
            best, best_ll = t, ll
    return on if best is None else best


def define_onset(y, baseline_weeks=16, ratio=2.0, min_count=5.0, persist=3, method="threshold"):
    if method == "changepoint":
        return changepoint_onset(y, baseline_weeks, ratio, min_count, persist)
    if method != "threshold":
        raise ValueError(f"unknown onset method {method!r}")
    y = np.asarray(y, float)
    base = max(float(np.median(y[:baseline_weeks])), 0.5)
    level = max(ratio * base, min_count)
    above = y >= level
    for t in range(baseline_weeks, y.size - persist + 1):
        if above[t:t + persist].all():
            return t
    return None


def evaluate_unit_season(alarms, onset, early=4, late=8):
    a = np.asarray(alarms, bool)
    if onset is None:
        pre = a
        return {"epidemic": False, "detected": np.nan, "lag": np.nan, "detected_by_onset": np.nan,
                "pre_onset_alarms": int(pre.sum()), "pre_onset_weeks": int(pre.size)}
    lo, hi = max(onset - early, 0), min(onset + late, a.size - 1)
    hits = np.where(a[lo:hi + 1])[0]
    lag = float(lo + hits[0] - onset) if hits.size else np.nan
    pre = a[:lo]
    return {"epidemic": True, "detected": bool(hits.size), "lag": lag,
            "detected_by_onset": bool(hits.size and lag <= 0), "pre_onset_alarms": int(pre.sum()),
            "pre_onset_weeks": int(pre.size)}


def run(seasons, detectors, populations=None, eval_seasons=None, min_history=None, onset_kw=None, flags=None):
    populations = populations or {}
    onset_kw = onset_kw or {}
    min_history = min_history or {}
    rows = []
    for unit, by_season in seasons.items():
        keys = sorted(by_season)
        for i, season in enumerate(keys):
            if eval_seasons is not None and season not in eval_seasons:
                continue
            y = by_season[season]
            history = [by_season[k] for k in keys[:i]]
            onset = define_onset(y, **onset_kw)
            base = {"unit": unit, "season": season, "history_seasons": len(history),
                    "onset_week": onset, "season_total": float(np.nansum(y))}
            for name, fn in detectors.items():
                if len(history) < min_history.get(name, 0):
                    continue
                alarms = fn(y, history, populations.get(unit, np.nan))
                rows.append({**base, "rule": name, **evaluate_unit_season(alarms, onset)})
            for name, by_unit in (flags or {}).items():
                arr = by_unit.get(unit, {}).get(season)
                if arr is not None:
                    rows.append({**base, "rule": name, **evaluate_unit_season(arr, onset)})
    return pd.DataFrame(rows)


def summarise(detail):
    def agg(g):
        ep = g[g["epidemic"]]
        weeks = g["pre_onset_weeks"].sum()
        return pd.Series({
            "unit_seasons": len(g), "epidemics": len(ep),
            "detected_share": ep["detected"].mean() if len(ep) else np.nan,
            "warned_by_onset_share": ep["detected_by_onset"].mean() if len(ep) else np.nan,
            "median_lag_weeks": ep["lag"].median() if len(ep) else np.nan,
            "pre_onset_false_alarms_per_unit_year": 52.0 * g["pre_onset_alarms"].sum() / weeks if weeks else np.nan,
        })
    return detail.groupby("rule").apply(agg, include_groups=False).reset_index()
