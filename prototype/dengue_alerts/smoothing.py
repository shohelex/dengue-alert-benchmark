import h3
import numpy as np
import pandas as pd
from scipy import stats

_MIN_VAR_SHARE = 1e-6


def _moments(y, n):
    ok = n > 0
    y, n = y[ok], n[ok]
    if n.size == 0 or n.sum() <= 0:
        return np.nan, np.nan
    m = y.sum() / n.sum()
    r = y / n
    s2 = np.sum(n * (r - m) ** 2) / n.sum()
    return m, s2 - m / n.mean()


def _prior_var(m, a, fallback):
    if np.isfinite(a) and a > 0:
        return a
    if fallback is not None and np.isfinite(fallback) and fallback > 0:
        return fallback
    return max(_MIN_VAR_SHARE * m ** 2, 1e-300)


def _exposure_col(df, exposure):
    if exposure is not None:
        return exposure
    if "expected" in df:
        return "expected"
    if "pop" in df:
        return "pop"
    raise ValueError("need a 'pop' or 'expected' column (or pass exposure=)")


def eb_smooth(df, local=True, rings=1, threshold=1.5, exposure=None, reference_rate=None, include_self=False):
    col = _exposure_col(df, exposure)
    for c in ("h3_cell", "count", col):
        if c not in df:
            raise ValueError(f"missing column {c!r}")
    if len(df) == 0:
        out = df.copy()
        names = ["raw_rate", "prior_mean", "prior_var", "shrinkage", "smoothed_rate", "post_shape",
                 "post_rate", "reference_rate", "relative_risk", "exceedance_prob"]
        if col == "pop":
            names.append("smoothed_rate_per_10k")
        for name in names:
            out[name] = pd.Series(dtype=float)
        return out
    if local and df["h3_cell"].duplicated().any():
        raise ValueError("duplicate h3_cell values: local smoothing needs one row per cell (one period)")
    y = df["count"].to_numpy(float)
    n = df[col].to_numpy(float)
    if np.any(y < 0) or np.any(n < 0) or np.any(~np.isfinite(y)) or np.any(~np.isfinite(n)):
        raise ValueError("counts and exposures must be finite and non-negative")

    m_glob, a_glob = _moments(y, n)
    if not np.isfinite(m_glob):
        raise ValueError("total exposure is zero")
    a_glob_use = _prior_var(m_glob, a_glob, None)

    if local:
        cells = df["h3_cell"].to_numpy()
        idx = {c: i for i, c in enumerate(cells)}
        m = np.empty(len(df))
        a = np.empty(len(df))
        for i, c in enumerate(cells):
            nb = [idx[x] for x in h3.grid_disk(c, rings) if x in idx and (include_self or x != c)]
            mi, ai = _moments(y[nb], n[nb])
            if not np.isfinite(mi):
                mi, ai = m_glob, a_glob_use
            m[i], a[i] = mi, _prior_var(mi, ai, a_glob_use)
    else:
        m = np.full(len(df), m_glob)
        a = np.full(len(df), a_glob_use)

    m = np.where(m > 0, m, m_glob * 1e-3 if m_glob > 0 else 1e-12)
    a = np.where(a > 0, a, _MIN_VAR_SHARE * m ** 2)
    alpha, beta = m ** 2 / a, m / a
    shape, rate = alpha + y, beta + n

    if reference_rate is None:
        reference_rate = 1.0 if col == "expected" else (m_glob if m_glob > 0 else np.nan)
    elif not reference_rate > 0:
        raise ValueError("reference_rate must be positive")

    out = df.copy()
    with np.errstate(divide="ignore", invalid="ignore"):
        out["raw_rate"] = np.where(n > 0, y / np.where(n > 0, n, 1), np.nan)
    out["prior_mean"] = m
    out["prior_var"] = a
    out["shrinkage"] = m / (m + a * n)
    out["smoothed_rate"] = shape / rate
    out["post_shape"] = shape
    out["post_rate"] = rate
    out["reference_rate"] = reference_rate
    out["relative_risk"] = out["smoothed_rate"] / reference_rate
    out["exceedance_prob"] = exceedance_prob(out, threshold)
    if col == "pop":
        out["smoothed_rate_per_10k"] = out["smoothed_rate"] * 1e4
    return out


def exceedance_prob(sm, threshold=1.5, reference_rate=None):
    ref = sm["reference_rate"].to_numpy(float) if reference_rate is None else float(reference_rate)
    p = stats.gamma.sf(threshold * ref, a=sm["post_shape"].to_numpy(float),
                       scale=1.0 / sm["post_rate"].to_numpy(float))
    return np.where(np.isnan(ref), 0.0, p)
