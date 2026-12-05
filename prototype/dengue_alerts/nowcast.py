import warnings

import numpy as np
import pandas as pd

EVENT_COLS = ["event_date", "onset_date", "admission_date", "date"]
REPORT_COLS = ["report_date", "reported_at", "submitted_at", "notification_date"]


def _pick(df, given, candidates, what):
    if given is not None:
        return given
    for c in candidates:
        if c in df.columns:
            return c
    raise KeyError(f"no {what} column; pass it explicitly (tried {candidates})")


def _triangle(linelist, max_delay, now=None, window=None, event_col=None, report_col=None, freq="W-SUN"):
    ec = _pick(linelist, event_col, EVENT_COLS, "event date")
    rc = _pick(linelist, report_col, REPORT_COLS, "report date")
    ev = pd.to_datetime(linelist[ec])
    rp = pd.to_datetime(linelist[rc])
    now = rp.max() if now is None else pd.Timestamp(now)
    if pd.isna(now):
        raise ValueError("no report dates in the line list; pass `now` explicitly")
    keep = (rp <= now) & ev.notna()
    ev_o = ev[keep].dt.to_period(freq).array.asi8
    rp_o = rp[keep].dt.to_period(freq).array.asi8
    last = now.to_period(freq)
    first = last - max(last.ordinal - ev_o.min(), 0) if len(ev_o) else last
    if window is not None:
        first = max(first, last - (int(window) - 1))
    weeks = pd.period_range(first, last, freq=freq)
    t, d = ev_o - first.ordinal, rp_o - ev_o
    ok = (t >= 0) & (t < len(weeks))
    t, d = t[ok], np.clip(d[ok], 0, max_delay)
    n = np.zeros((len(weeks), max_delay + 1))
    np.add.at(n, (t, d), 1.0)
    avail = np.minimum(len(weeks) - 1 - np.arange(len(weeks)), max_delay)
    return weeks.start_time, n, avail


def _pmf(n, avail, weights=None):
    D = n.shape[1] - 1
    obs = np.arange(D + 1)[None, :] <= avail[:, None]
    num_cells = n * obs
    den_cells = np.cumsum(n, axis=1) * obs
    w = np.ones((1, n.shape[0])) if weights is None else np.atleast_2d(weights)
    num, den = w @ num_cells, w @ den_cells
    g = np.divide(num, den, out=np.zeros_like(num), where=den > 0)
    g[:, 0] = 1.0
    surv = np.cumprod((1.0 - g)[:, ::-1], axis=1)[:, ::-1]
    after = np.concatenate([surv[:, 1:], np.ones((g.shape[0], 1))], axis=1)
    p = g * after
    return p, g


def delay_distribution(linelist, max_delay, now=None, window=None, event_col=None, report_col=None,
                       freq="W-SUN"):
    _, n, avail = _triangle(linelist, max_delay, now, window, event_col, report_col, freq)
    p, g = _pmf(n, avail)
    return pd.DataFrame({"delay": np.arange(max_delay + 1), "n": n.sum(axis=0).astype(int),
                         "reverse_hazard": g[0], "prob": p[0], "cum_prob": np.cumsum(p[0])})


def _weekly_crowd(crowd, freq):
    if isinstance(crowd, pd.DataFrame):
        dcol = next((c for c in ("week", "date", "week_start") if c in crowd.columns), crowd.columns[0])
        vcol = [c for c in crowd.columns if c != dcol and pd.api.types.is_numeric_dtype(crowd[c])][0]
        crowd = crowd.set_index(dcol)[vcol]
    s = pd.Series(np.asarray(crowd, float), index=pd.to_datetime(crowd.index))
    return s.groupby(s.index.to_period(freq).start_time).sum(min_count=1)


def _crowd_prior(weeks, totals, complete, crowd, freq, min_weeks=8, min_t=3.0):
    c = _weekly_crowd(crowd, freq).reindex(weeks).to_numpy()
    fit = complete & np.isfinite(c)
    if fit.sum() < min_weeks:
        warnings.warn(f"crowd signal ignored: {fit.sum()} complete weeks with crowd data (< {min_weeks})")
        return None
    cf, nf = c[fit] + 0.5, totals[fit] + 0.5
    if np.ptp(np.log(cf)) < 1e-8:
        warnings.warn("crowd signal ignored: crowd counts do not vary over the complete weeks")
        return None
    X = np.column_stack([np.ones(cf.size), np.log(cf)])
    y = np.log(nf)
    v = np.ones(cf.size)
    for _ in range(3):
        sw = 1.0 / np.sqrt(v)
        beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
        r2 = (y - X @ beta) ** 2
        tau2 = max(np.mean(r2 - beta[1] ** 2 / cf - 1.0 / nf), 1e-4)
        v = tau2 + beta[1] ** 2 / cf + 1.0 / nf
    cov = np.linalg.pinv((X / v[:, None]).T @ X)
    if beta[1] / np.sqrt(cov[1, 1]) < min_t:
        warnings.warn("crowd signal ignored: no clear positive association with complete weekly totals")
        return None
    has = np.isfinite(c)
    c0 = np.where(has, c, 0.0) + 0.5
    x0 = np.column_stack([np.ones(c0.size), np.log(c0)])
    v0 = tau2 + beta[1] ** 2 / c0 + np.einsum("ij,jk,ik->i", x0, cov, x0)
    mean = np.exp(x0 @ beta + v0 / 2)
    shape = 1.0 / np.expm1(v0)
    return np.where(has, shape, 0.0), np.where(has, shape / mean, 0.0)


def nowcast(linelist, now, max_delay=8, crowd=None, n_boot=200, seed=0, window=None, n_weeks=None,
            event_col=None, report_col=None, freq="W-SUN", draws_per_boot=25):
    rng = np.random.default_rng(seed)
    weeks, n, avail = _triangle(linelist, max_delay, now, window, event_col, report_col, freq)
    W = len(weeks)
    observed = n.sum(axis=1)
    p_hat, _ = _pmf(n, avail)
    idx = rng.integers(0, W, size=(n_boot, W))
    boot_w = np.zeros((n_boot, W))
    np.add.at(boot_w, (np.repeat(np.arange(n_boot), W), idx.ravel()), 1.0)
    p_b, _ = _pmf(n, avail, boot_w)

    a0, b0 = np.zeros(W), np.zeros(W)
    if crowd is not None:
        prior = _crowd_prior(weeks, observed, avail >= max_delay, crowd, freq)
        if prior is not None:
            a0, b0 = prior

    k = min(max_delay + 1 if n_weeks is None else int(n_weeks), W)
    cdf_b, cdf_hat = np.cumsum(p_b, axis=1), np.cumsum(p_hat[0])
    rows = []
    for t in range(W - k, W):
        L = avail[t]
        F = np.clip(cdf_b[:, L], 1e-3, 1.0)
        shape = a0[t] + observed[t]
        rate = b0[t] + F
        if shape > 0:
            lam = rng.gamma(shape, 1.0 / np.repeat(rate, draws_per_boot))
            unrep = rng.poisson(lam * np.repeat(1.0 - F, draws_per_boot))
        else:
            unrep = np.zeros(n_boot * draws_per_boot)
        total = observed[t] + unrep
        lo, med, hi = np.quantile(total, [0.05, 0.5, 0.95])
        rows.append({"week": weeks[t], "observed": int(observed[t]), "nowcast": float(med),
                     "lo90": float(lo), "hi90": float(hi),
                     "frac_reported": float(cdf_hat[L])})
    return pd.DataFrame(rows, columns=["week", "observed", "nowcast", "lo90", "hi90", "frac_reported"])
