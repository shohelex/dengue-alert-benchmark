import numpy as np
import pandas as pd
from scipy import stats

MODES = ("central", "central_z", "largest_site", "federated_fisher", "federated_stouffer", "secagg_dp", "local_dp")


def site_unit_week_array(reports, site_col="facility_pseudonym", unit_col="h3_cell", week_col="week",
                         units=None, weeks=None):
    sites = sorted(reports[site_col].dropna().unique())
    units = sorted(reports[unit_col].unique()) if units is None else list(units)
    weeks = np.sort(reports[week_col].unique()) if weeks is None else np.asarray(weeks)
    si = {s: i for i, s in enumerate(sites)}
    ui = {u: i for i, u in enumerate(units)}
    wi = {pd.Timestamp(w): i for i, w in enumerate(weeks)}
    arr = np.zeros((len(sites), len(units), len(weeks)), int)
    for s, u, w in zip(reports[site_col], reports[unit_col], reports[week_col]):
        i, j, k = si.get(s), ui.get(u), wi.get(pd.Timestamp(w))
        if i is not None and j is not None and k is not None:
            arr[i, j, k] += 1
    return arr, sites, units, weeks


def _windows(x, cur_weeks, base_weeks, guard):
    c = np.concatenate([np.zeros(x.shape[:-1] + (1,), x.dtype), np.cumsum(x, axis=-1)], axis=-1)
    t = np.arange(x.shape[-1])
    lo_c = np.maximum(t - cur_weeks + 1, 0)
    cur = c[..., t + 1] - c[..., lo_c]
    hi_b = t - cur_weeks - guard + 1
    lo_b = hi_b - base_weeks
    valid = lo_b >= 0
    base = np.where(valid, c[..., np.clip(hi_b, 0, None)] - c[..., np.clip(lo_b, 0, None)], 0)
    return cur, base, valid


def rate_ratio_pvalue(x_cur, x_base, cur_weeks, base_weeks, theta=0.3, mid=False):
    x_cur = np.asarray(x_cur)
    n = x_cur + np.asarray(x_base)
    r = (1.0 + theta) * cur_weeks / base_weeks
    p0 = r / (1.0 + r)
    p = stats.binom.sf(x_cur, n, p0) + 0.5 * stats.binom.pmf(x_cur, n, p0) if mid else stats.binom.sf(x_cur - 1, n, p0)
    return np.where(n > 0, p, 1.0)


def noise_aware_pvalue(x_cur, x_base, cur_weeks, base_weeks, theta, noise_var_cur, noise_var_base):
    r = (1.0 + theta) * cur_weeks / base_weeks
    xc, xb = np.asarray(x_cur, float), np.asarray(x_base, float)
    lam = np.maximum((xc + xb) / (1.0 + r), 0.5)
    z = (xc - r * xb) / np.sqrt(r * (1.0 + r) * lam + noise_var_cur + r * r * noise_var_base)
    return stats.norm.sf(z)


def fisher(p, informative):
    k = informative.sum(axis=0)
    x = -2.0 * np.where(informative, np.log(np.clip(p, 1e-300, 1.0)), 0.0).sum(axis=0)
    return np.where(k > 0, stats.chi2.sf(x, 2 * np.maximum(k, 1)), 1.0)


def stouffer(p, informative, weights):
    w = np.where(informative, weights, 0.0)
    z = np.where(informative, stats.norm.isf(np.clip(p, 1e-15, 1 - 1e-15)), 0.0)
    den = np.sqrt((w ** 2).sum(axis=0))
    return np.where(den > 0, stats.norm.sf((w * z).sum(axis=0) / np.where(den > 0, den, 1.0)), 1.0)


def surveillance_pvalues(counts, cur_weeks=1, base_weeks=8, guard=1, theta=0.3, epsilon=1.0, rng=None,
                         modes=MODES):
    counts = np.asarray(counts)
    n_sites = counts.shape[0]
    cur_s, base_s, valid = _windows(counts, cur_weeks, base_weeks, guard)
    out = {}
    if "central" in modes:
        out["central"] = rate_ratio_pvalue(cur_s.sum(0), base_s.sum(0), cur_weeks, base_weeks, theta)
    if "central_z" in modes:
        out["central_z"] = noise_aware_pvalue(cur_s.sum(0), base_s.sum(0), cur_weeks, base_weeks, theta, 0.0, 0.0)
    site_p = rate_ratio_pvalue(cur_s, base_s, cur_weeks, base_weeks, theta)
    informative = (cur_s + base_s) > 0
    if "largest_site" in modes:
        biggest = counts.sum(axis=2).argmax(axis=0)
        out["largest_site"] = np.take_along_axis(site_p, biggest[None, :, None], axis=0)[0]
    if "federated_fisher" in modes:
        out["federated_fisher"] = fisher(site_p, informative)
    if "federated_stouffer" in modes:
        share = base_s / np.maximum(base_s.sum(axis=0, keepdims=True), 1)
        mid_p = rate_ratio_pvalue(cur_s, base_s, cur_weeks, base_weeks, theta, mid=True)
        out["federated_stouffer"] = stouffer(mid_p, informative, np.sqrt(share + 1e-6))
    var_week = 2.0 / epsilon ** 2
    for mode, draws in (("secagg_dp", 1), ("local_dp", n_sites)):
        if mode not in modes:
            continue
        if rng is None:
            raise ValueError("DP modes need rng")
        noisy = counts.sum(0) + rng.laplace(0.0, 1.0 / epsilon, size=(draws,) + counts.shape[1:]).sum(0)
        cur, base, _ = _windows(noisy, cur_weeks, base_weeks, guard)
        out[mode] = noise_aware_pvalue(cur, base, cur_weeks, base_weeks, theta,
                                       draws * cur_weeks * var_week, draws * base_weeks * var_week)
    return {m: np.where(valid, p, 1.0) for m, p in out.items()}


def flags_from_pvalues(pvalues, units, weeks, alpha=0.01, unit_col="h3_cell"):
    out = {}
    for mode, p in pvalues.items():
        i, j = np.nonzero(p < alpha)
        out[mode] = pd.DataFrame({unit_col: np.asarray(units, dtype=object)[i],
                                  "week": pd.to_datetime(np.asarray(weeks)[j]), "alert": True})
    return out


def allocate_cases_to_sites(extra, counts, rng):
    extra = np.asarray(extra, int)
    by_unit = counts.sum(axis=2).astype(float)
    overall = counts.sum(axis=(1, 2)).astype(float)
    overall = overall / overall.sum() if overall.sum() > 0 else np.full(counts.shape[0], 1.0 / counts.shape[0])
    out = np.zeros(counts.shape, int)
    for u, t in zip(*np.nonzero(extra)):
        w = by_unit[:, u]
        w = w / w.sum() if w.sum() > 0 else overall
        out[:, u, t] = rng.multinomial(extra[u, t], w)
    return out
