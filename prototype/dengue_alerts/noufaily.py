import numpy as np
from scipy import stats


def _fit_poisson(X, y, w, n_iter=50, tol=1e-8):
    mu = np.full(y.size, max(np.average(y, weights=w), 0.5))
    eta = np.log(mu)
    beta = np.zeros(X.shape[1])
    dev_old = np.inf
    for _ in range(n_iter):
        z = eta + (y - mu) / mu
        sw = np.sqrt(w * mu)
        beta = np.linalg.lstsq(X * sw[:, None], z * sw, rcond=None)[0]
        eta = np.clip(X @ beta, -30.0, 30.0)
        mu = np.exp(eta)
        dev = 2 * np.sum(w * (np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0) - (y - mu)))
        if abs(dev - dev_old) < tol * (abs(dev) + 0.1):
            break
        dev_old = dev
    Wx = X * np.sqrt(w * mu)[:, None]
    xtwx_inv = np.linalg.pinv(Wx.T @ Wx)
    hat = np.einsum("ij,jk,ik->i", Wx, xtwx_inv, Wx)
    n, p = X.shape
    phi = np.sum(w * (y - mu) ** 2 / mu) / max(n - p, 1)
    return beta, mu, np.clip(hat, 0.0, 0.999), phi, xtwx_inv


def _anscombe(y, mu, hat, phi):
    return 1.5 * (y ** (2 / 3) - mu ** (2 / 3)) / (mu ** (1 / 6) * np.sqrt(phi * (1 - hat)))


def _design(d, freq, w, n_periods, trend):
    q = (d - (w + 1)) % freq
    n_out = freq - (2 * w + 1)
    level = np.where(q >= n_out, 0, 1 + (q * (n_periods - 1)) // max(n_out, 1))
    level[d == 0] = 0
    cols = [np.ones(d.size)]
    if trend:
        cols.append(-d / freq)
    used = set(level[:-1].tolist())
    for k in range(1, n_periods):
        if k in used:
            cols.append((level == k).astype(float))
    return np.column_stack(cols)


def _fit_reweighted(X, y, threshold):
    _, mu, hat, phi, _ = _fit_poisson(X, y, np.ones(y.size))
    s = _anscombe(y, mu, hat, max(phi, 1.0))
    wts = np.where(s > threshold, 1.0 / np.maximum(s, 1e-12) ** 2, 1.0)
    wts *= y.size / wts.sum()
    beta, mu, hat, phi, cov = _fit_poisson(X, y, wts)
    return beta, phi, cov, wts


def improved_farrington(series, t, b=5, w=3, alpha=0.05, freq=52, n_periods=10, past_weeks_excluded=26,
                        weights_threshold=2.58, p_trend=0.05, reweight=True, limit=(5, 4)):
    y_all = np.asarray(series, dtype=float)
    t = int(t)
    nan = {"expected": np.nan, "upper": np.nan, "alarm": False, "phi": np.nan, "trend": False,
           "years": 0, "weights": np.array([])}
    years = min(int(b), (t + w) // freq)
    if years < 1 or t >= y_all.size:
        return nan
    start = max(0, t - freq * years - w)
    stop = t - max(int(past_weeks_excluded), 0) - 1
    idx = np.arange(start, stop + 1)
    idx = idx[np.isfinite(y_all[idx])] if idx.size else idx
    if idx.size < 5:
        return nan
    y = y_all[idx]
    d = np.append(t - idx, 0)
    if not np.any(((d[:-1] + w) % freq) <= 2 * w):
        return nan
    y_t = y_all[t]
    recent = y_all[max(0, t - limit[1] + 1):t + 1]
    enough = np.nansum(recent) >= limit[0]
    if y.sum() == 0:
        return {**nan, "expected": 0.0, "upper": 0.0, "alarm": bool(enough and y_t > 0), "phi": 1.0,
                "years": years, "weights": np.ones(y.size)}
    use_trend = years >= 3
    while True:
        X = _design(d, freq, w, n_periods, use_trend)
        Xb, x_t = X[:-1], X[-1]
        if reweight:
            beta, phi, cov, wts = _fit_reweighted(Xb, y, weights_threshold)
        else:
            beta, _, _, phi, cov = _fit_poisson(Xb, y, np.ones(y.size))
            wts = np.ones(y.size)
        mu_t = float(np.exp(np.clip(x_t @ beta, -30.0, 30.0)))
        if not use_trend:
            break
        se = np.sqrt(max(phi, 1e-12) * cov[1, 1])
        df = max(y.size - Xb.shape[1], 1)
        p = 2 * stats.t.sf(abs(beta[1]) / se, df) if se > 0 else 1.0
        if p < p_trend and mu_t <= y.max():
            break
        use_trend = False
    phi = max(phi, 1.0)
    if phi > 1.0:
        size = mu_t / (phi - 1.0)
        upper = float(stats.nbinom.ppf(1 - alpha, size, size / (size + mu_t)))
    else:
        upper = float(stats.poisson.ppf(1 - alpha, mu_t))
    return {"expected": mu_t, "upper": upper, "alarm": bool(enough and y_t > upper), "phi": float(phi),
            "trend": bool(use_trend), "years": years, "weights": wts}


def noufaily_detector(y_season, history_by_season, pop=None, b=5, w=3, alpha=0.05):
    y_season = np.asarray(y_season, dtype=float)
    out = np.zeros(y_season.size, bool)
    if history_by_season is None or len(history_by_season) == 0:
        return out
    hist = [np.asarray(s, dtype=float) for s in history_by_season]
    freq = int(np.median([s.size for s in hist])) or 52
    series = np.concatenate(hist + [y_season])
    offset = series.size - y_season.size
    for k in range(y_season.size):
        out[k] = improved_farrington(series, offset + k, b=b, w=w, alpha=alpha, freq=freq)["alarm"]
    return out
