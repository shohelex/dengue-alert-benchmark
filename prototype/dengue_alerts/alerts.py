import numpy as np
import pandas as pd
from scipy import stats


def fixed_count(y, threshold=10):
    return np.asarray(y) >= threshold


def rate_threshold(y, population, per_100k=5.0):
    return np.asarray(y) / max(population, 1) * 1e5 >= per_100k


def _ears(y, lag, k_sd, min_sd=0.2):
    y = np.asarray(y, dtype=float)
    out = np.zeros(y.size, bool)
    stat = np.zeros(y.size)
    for t in range(y.size):
        lo, hi = t - lag - 7, t - lag
        if lo < 0:
            continue
        base = y[lo:hi]
        mu, sd = base.mean(), max(base.std(ddof=1), min_sd)
        stat[t] = (y[t] - mu) / sd
    return stat


def ears_c1(y, k=3.0):
    return _ears(y, 0, k) > k


def ears_c2(y, k=3.0):
    return _ears(y, 2, k) > k


def ears_c3(y, k=2.0):
    s = np.maximum(_ears(y, 2, k) - 1.0, 0)
    c3 = s + np.concatenate([[0], s[:-1]]) + np.concatenate([[0, 0], s[:-2]])
    return c3 > k


def _same_weeks(history_by_season, week, window=2):
    vals = []
    for season in history_by_season:
        lo, hi = max(0, week - window), min(len(season), week + window + 1)
        vals.extend(season[lo:hi])
    return np.asarray(vals, dtype=float)


def nb_percentile(y_season, history_by_season, q=0.9, window=2):
    out = np.zeros(len(y_season), bool)
    for w, val in enumerate(y_season):
        h = _same_weeks(history_by_season, w, window)
        if h.size < 3:
            continue
        mu, var = h.mean(), h.var(ddof=1)
        if var <= mu or mu == 0:
            thr = stats.poisson.ppf(q, max(mu, 0.5))
        else:
            p = mu / var
            n = mu * p / (1 - p)
            thr = stats.nbinom.ppf(q, n, p)
        out[w] = val > thr
    return out


def historical_limits(y_season, history_by_season, k_sd=2.0, window=2):
    out = np.zeros(len(y_season), bool)
    for w, val in enumerate(y_season):
        h = _same_weeks(history_by_season, w, window)
        if h.size < 3:
            continue
        out[w] = val > h.mean() + k_sd * h.std(ddof=1)
    return out


def farrington_like(y_season, history_by_season, z=2.58, window=3):
    out = np.zeros(len(y_season), bool)
    n_past = len(history_by_season)
    if n_past < 2:
        return out
    for w, val in enumerate(y_season):
        xs, ys = [], []
        for s, season in enumerate(history_by_season):
            lo, hi = max(0, w - window), min(len(season), w + window + 1)
            xs.extend([s] * (hi - lo))
            ys.extend(season[lo:hi])
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        if ys.sum() == 0:
            out[w] = val >= 3
            continue
        coef = np.polyfit(xs, np.log(ys + 0.5), 1)
        mu = max(np.exp(np.polyval(coef, n_past)) - 0.5, 0.1)
        fitted = np.maximum(np.exp(np.polyval(coef, xs)) - 0.5, 0.1)
        phi = max(np.sum((ys - fitted) ** 2 / fitted) / max(len(ys) - 2, 1), 1.0)
        tau = phi * mu
        upper = (mu ** (2 / 3) + z * (4 / 9) ** 0.5 * tau ** 0.5 * mu ** (-1 / 6)) ** 1.5
        out[w] = val > upper
    return out


def inject_outbreak(baseline, start, size, rng, duration_sd=0.5):
    y = np.asarray(baseline, dtype=float).copy()
    weeks = np.arange(y.size - start)
    if weeks.size == 0:
        return y.astype(int), np.zeros(y.size, bool)
    dens = stats.lognorm.pdf(weeks + 0.5, s=duration_sd, scale=3.0)
    dens /= dens.sum()
    extra = rng.multinomial(int(size), dens)
    y[start:] += extra
    flag = np.zeros(y.size, bool)
    flag[start:start + max(1, int(np.argmax(np.cumsum(dens) > 0.95)) + 1)] = True
    return np.round(y).astype(int), flag


def evaluate(alerts, outbreak_flag):
    alerts = np.asarray(alerts, bool)
    flag = np.asarray(outbreak_flag, bool)
    in_ob = np.where(flag)[0]
    detected = bool(alerts[flag].any()) if flag.any() else False
    delay = int(np.argmax(alerts[in_ob])) if detected else None
    non = ~flag
    fp_rate = float(alerts[non].mean()) if non.any() else 0.0
    tp = int((alerts & flag).sum())
    ppv = tp / max(int(alerts.sum()), 1)
    return {"detected": detected, "delay_weeks": delay, "false_positive_rate": fp_rate, "ppv": ppv}


DETECTORS = {
    "fixed_count_10": lambda y, h, pop: fixed_count(y, 10),
    "rate_5_per_100k": lambda y, h, pop: rate_threshold(y, pop, 5.0),
    "ears_c1": lambda y, h, pop: ears_c1(y),
    "ears_c2": lambda y, h, pop: ears_c2(y),
    "ears_c3": lambda y, h, pop: ears_c3(y),
    "nb_percentile_90": lambda y, h, pop: nb_percentile(y, h) if h else np.zeros(len(y), bool),
    "historical_limits": lambda y, h, pop: historical_limits(y, h) if h else np.zeros(len(y), bool),
    "farrington_like": lambda y, h, pop: farrington_like(y, h),
}


def weekly_series(rep, unit_col, statuses=("confirmed", "suspected")):
    sel = rep[rep["case_status"].isin(statuses)]
    wk = sel["submitted_at"].dt.to_period("W-SAT").dt.start_time
    return sel.groupby([unit_col, wk]).size().rename("count").reset_index().rename(columns={"submitted_at": "week"})


def benchmark(series_by_unit, pop_by_unit, rng, n_replicates=20, sizes=(10, 25, 50), season_len=52):
    rows = []
    for unit, seasons in series_by_unit.items():
        if len(seasons) < 1:
            continue
        history, current = seasons[:-1], np.asarray(seasons[-1])
        for size in sizes:
            for rep_i in range(n_replicates):
                start = int(rng.integers(4, max(5, len(current) - 8)))
                y, flag = inject_outbreak(current, start, size, rng)
                for name, fn in DETECTORS.items():
                    res = evaluate(fn(y, history, pop_by_unit.get(unit, 1)), flag)
                    rows.append({"unit": unit, "size": size, "replicate": rep_i, "detector": name, **res})
    df = pd.DataFrame(rows)
    if df.empty:
        return df, df
    summary = (df.groupby(["detector", "size"])
               .agg(sensitivity=("detected", "mean"), median_delay=("delay_weeks", "median"),
                    false_positive_rate=("false_positive_rate", "mean"), ppv=("ppv", "mean"))
               .reset_index())
    return df, summary


from .noufaily import noufaily_detector

DETECTORS["noufaily_improved_farrington"] = noufaily_detector

from .growth import hmm_detector, rt_detector

DETECTORS["rt_growth"] = rt_detector
DETECTORS["hmm_nb"] = hmm_detector
