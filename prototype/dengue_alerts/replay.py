import numpy as np
import pandas as pd
from scipy.cluster.vq import kmeans2

from . import alerts, realcheck

EARLY, LATE = 4, 8
KS = tuple(np.arange(1.0, 20.01, 0.25))
SEASON_WEEKS = 52
DAY0 = pd.Timestamp("2012-12-30")


def assign_zones(lat, lon, n_zones=6, seed=1):
    xy = np.column_stack([np.asarray(lat, float), np.asarray(lon, float)])
    _, labels = kmeans2(xy, n_zones, minit="++", seed=seed)
    return labels


def prepare_cases(df, n_zones=6, seed=1, max_delay=60):
    d = df.dropna(subset=["lat", "lon", "date_symptom_onset", "date_notification"]).copy()
    d = d[d["date_symptom_onset"] >= DAY0]
    delay = (d["date_notification"] - d["date_symptom_onset"]).dt.days
    d = d[delay.between(0, max_delay)]
    hosp_date = pd.to_datetime(d["date_hospitalization"], errors="coerce")
    onset_day = (d["date_symptom_onset"] - DAY0).dt.days
    hosp_day = (hosp_date - DAY0).dt.days
    valid_hosp = d["hospitalized"].eq(1) & hosp_day.notna() & (hosp_day >= onset_day) & (hosp_day <= onset_day + max_delay)
    return pd.DataFrame({"onset_day": onset_day.to_numpy(int), "notified_day": (d["date_notification"] - DAY0).dt.days.to_numpy(int),
                         "hospital_day": hosp_day.where(valid_hosp).to_numpy(float),
                         "dengue": d["case_status"].eq("confirmed").to_numpy(),
                         "zone": assign_zones(d["lat"], d["lon"], n_zones, seed)})


def weekly_counts(days, zones, n_zones, n_weeks):
    w = np.asarray(days, int) // 7
    ok = (w >= 0) & (w < n_weeks)
    c = np.bincount(np.asarray(zones, int)[ok] * n_weeks + w[ok], minlength=n_zones * n_weeks).reshape(n_zones, n_weeks)
    return np.vstack([c, c.sum(axis=0)]).astype(float)


def season_starts(years, start_month=9):
    out = {}
    for y in years:
        first = pd.Timestamp(y, start_month, 1)
        first += pd.Timedelta(days=(6 - first.day_of_week) % 7)
        out[y] = (first - DAY0).days // 7
    return out


def onsets(truth_counts, starts, **kw):
    kw = {"baseline_weeks": 16, "min_count": 5, **kw}
    return {(u, s): realcheck.define_onset(truth_counts[u, st:st + SEASON_WEEKS], **kw)
            for u in range(truth_counts.shape[0]) for s, st in starts.items()}


def ears_c1_stat(counts, min_sd=0.2):
    x = np.asarray(counts, float)
    win = np.lib.stride_tricks.sliding_window_view(x, 7, axis=-1)[..., :-1, :]
    mu = win.mean(axis=-1)
    sd = np.maximum(win.std(axis=-1, ddof=1), min_sd)
    z = np.zeros(x.shape)
    z[..., 7:] = (x[..., 7:] - mu) / sd
    return z


def z_scores(counts, starts):
    z = ears_c1_stat(counts)
    return {(u, s): z[u, st:st + SEASON_WEEKS] for u in range(counts.shape[0]) for s, st in starts.items()}


def score_stream(z, onset, ks=KS):
    lags, fa = {}, {}
    keys = list(z)
    for k in ks:
        lag_k, alarms, weeks = {}, 0, 0
        for key in keys:
            a = z[key] > k
            on = onset[key]
            if on is None:
                alarms += int(a.sum())
                weeks += a.size
                continue
            lo, hi = max(on - EARLY, 0), min(on + LATE, a.size - 1)
            hits = np.where(a[lo:hi + 1])[0]
            lag_k[key] = float(lo + hits[0] - on) if hits.size else float(LATE + 1)
            alarms += int(a[:lo].sum())
            weeks += lo
        lags[k], fa[k] = lag_k, 52.0 * alarms / max(weeks, 1)
    return lags, fa


def matched_k(fa, target=1.0):
    for k in sorted(fa):
        if fa[k] <= target:
            return k
    return max(fa)


def community_days(cases, p, delay_days, rng):
    keep = rng.random(len(cases)) < p
    c = cases[keep]
    if delay_days is None:
        return c["notified_day"].to_numpy(), c["zone"].to_numpy()
    return c["onset_day"].to_numpy() + rng.integers(delay_days[0], delay_days[1] + 1, len(c)), c["zone"].to_numpy()


def lead_table(comm_lags, comp_lags, units=None):
    keys = [k for k in comp_lags if k in comm_lags and (units is None or k[0] in units)]
    return pd.DataFrame({"unit": [k[0] for k in keys], "season": [k[1] for k in keys],
                         "lead": [comp_lags[k] - comm_lags[k] for k in keys]})


def bootstrap_mean(table, rng, n_boot=2000):
    seasons = table["season"].unique()
    if len(seasons) == 0:
        return np.nan, np.nan, np.nan
    by = {s: table.loc[table["season"] == s, "lead"].to_numpy() for s in seasons}
    idx = rng.integers(0, len(seasons), (n_boot, len(seasons)))
    arr = [by[s] for s in seasons]
    means = np.array([np.concatenate([arr[i] for i in row]).mean() for row in idx])
    return float(table["lead"].mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
