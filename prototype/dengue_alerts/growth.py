import numpy as np
from scipy import optimize, special, stats


def weekly_serial_interval(mean_days=16.0, sd_days=6.0, max_weeks=6):
    shape = (mean_days / sd_days) ** 2
    scale = sd_days ** 2 / mean_days
    edges = np.arange(max_weeks + 1) * 7.0 + 3.5
    cdf = stats.gamma.cdf(edges, shape, scale=scale)
    w = np.diff(cdf)
    return w / w.sum()


def _with_lead_in(y, history, n):
    lead = np.asarray(history[-1][-n:], float) if history and len(history[-1]) else np.zeros(0)
    return np.concatenate([lead, np.asarray(y, float)]), lead.size


def rt_prob_above_one(y, history=None, window=2, si=None, prior_shape=1.0, prior_scale=5.0):
    si = weekly_serial_interval() if si is None else np.asarray(si, float)
    x, lead = _with_lead_in(y, history or [], len(si) + window)
    lam = np.zeros_like(x)
    for s, ws in enumerate(si, start=1):
        lam[s:] += ws * x[:-s]
    csum = lambda v: np.concatenate([[0.0], np.cumsum(v)])
    ci, cl = csum(x), csum(lam)
    t = np.arange(x.size)
    lo = np.maximum(t - window + 1, 0)
    sum_i, sum_l = ci[t + 1] - ci[lo], cl[t + 1] - cl[lo]
    a = prior_shape + sum_i
    rate = 1.0 / prior_scale + sum_l
    p = np.where(sum_l > 0, stats.gamma.sf(1.0, a, scale=1.0 / rate), 0.0)
    return p[lead:], (ci[t + 1] - ci[lo])[lead:]


def rt_score(y, history, pop, window=2, min_cases=5):
    p, cases = rt_prob_above_one(y, history, window)
    return np.where(cases >= min_cases, p, 0.0)


def rt_detector(y, history, pop, q=0.95, window=2, min_cases=5):
    return rt_score(y, history, pop, window, min_cases) >= q


def _nb_logpmf(y, mu, size):
    return special.gammaln(y + size) - special.gammaln(size) - special.gammaln(y + 1) + \
        size * np.log(size / (size + mu)) + y * np.log(mu / (size + mu))


def _emission_logp(y, mu, size, zero_share):
    lp = np.column_stack([_nb_logpmf(y, mu[0], size), _nb_logpmf(y, mu[1], size)])
    if zero_share > 0:
        zi = np.where(y == 0, np.logaddexp(np.log(zero_share), np.log1p(-zero_share) + lp[:, 0]),
                      np.log1p(-zero_share) + lp[:, 0])
        lp[:, 0] = zi
    return lp


def _log(x):
    return np.log(np.maximum(x, 1e-300))


def _forward(lp, trans, init):
    n = lp.shape[0]
    alpha = np.zeros((n, 2))
    ll = 0.0
    prev = init
    lt = np.log(trans)
    for t in range(n):
        if t:
            prev = np.exp(special.logsumexp(_log(alpha[t - 1])[:, None] + lt, axis=0))
        a = _log(prev) + lp[t]
        c = special.logsumexp(a)
        alpha[t] = np.exp(a - c)
        ll += c
    return alpha, ll


def _posteriors(lp, trans, init):
    alpha, ll = _forward(lp, trans, init)
    n = lp.shape[0]
    beta = np.ones((n, 2))
    lt = np.log(trans)
    xi = np.zeros((2, 2))
    for t in range(n - 2, -1, -1):
        m = lt + lp[t + 1][None, :] + _log(beta[t + 1])[None, :]
        b = special.logsumexp(m, axis=1)
        beta[t] = np.exp(b - special.logsumexp(_log(alpha[t]) + b))
        joint = _log(alpha[t])[:, None] + m
        xi += np.exp(joint - special.logsumexp(joint))
    gamma = alpha * beta
    gamma /= gamma.sum(axis=1, keepdims=True)
    return gamma, xi, ll


def fit_hmm(y, zero_inflated=True, n_iter=50, tol=1e-6, min_ratio=2.0):
    y = np.asarray(y, float)
    m = max(y.mean(), 0.1)
    mu0 = max(np.percentile(y, 40), 0.1)
    mu = np.array([mu0, max(np.percentile(y, 90), 2 * m, 1.0, 1.5 * min_ratio * mu0)])
    size, zero_share = 1.0, (0.2 if zero_inflated and (y == 0).any() else 0.0)
    trans = np.array([[0.95, 0.05], [0.15, 0.85]])
    init = np.array([0.9, 0.1])
    prev = -np.inf
    for _ in range(n_iter):
        lp = _emission_logp(y, mu, size, zero_share)
        gamma, xi, ll = _posteriors(lp, trans, init)
        init = np.clip(gamma[0], 1e-3, 1 - 1e-3)
        init /= init.sum()
        trans = np.clip(xi / xi.sum(axis=1, keepdims=True), 1e-4, 1 - 1e-4)
        trans /= trans.sum(axis=1, keepdims=True)

        def means(theta):
            m0 = np.exp(theta[0])
            return np.array([m0, m0 * (min_ratio + np.exp(theta[1]))])

        def nll(theta):
            zs = special.expit(theta[3]) if zero_inflated else 0.0
            return -(gamma * _emission_logp(y, means(theta), np.exp(theta[2]), zs)).sum()

        phi0 = np.log(max(mu[1] / mu[0] - min_ratio, 1e-3))
        theta0 = np.r_[np.log(mu[0]), phi0, np.log(size),
                       special.logit(min(max(zero_share, 1e-3), 0.999)) if zero_inflated else 0.0]
        res = optimize.minimize(nll, theta0, method="L-BFGS-B",
                                bounds=[(-5, 12), (-10, 8), (-5, 8), (-8, 8)])
        mu, size = means(res.x), float(np.exp(res.x[2]))
        zero_share = float(special.expit(res.x[3])) if zero_inflated else 0.0
        if abs(ll - prev) < tol * max(1.0, abs(ll)):
            break
        prev = ll
    return {"mu": mu, "size": size, "zero_share": zero_share, "trans": trans, "init": init, "loglik": ll}


def hmm_epidemic_prob(y, history, pop=None, zero_inflated=True):
    y = np.asarray(y, float)
    past = np.concatenate([np.asarray(s, float) for s in history]) if history else np.zeros(0)
    if past.size < 26 or past.sum() == 0:
        return np.zeros(y.size)
    p = fit_hmm(past, zero_inflated)
    alpha_hist, _ = _forward(_emission_logp(past, p["mu"], p["size"], p["zero_share"]), p["trans"], p["init"])
    start = alpha_hist[-1] @ p["trans"]
    alpha, _ = _forward(_emission_logp(y, p["mu"], p["size"], p["zero_share"]), p["trans"], start)
    return alpha[:, 1]


def hmm_score(y, history, pop):
    return hmm_epidemic_prob(y, history, pop)


def hmm_detector(y, history, pop, q=0.9):
    return hmm_score(y, history, pop) >= q
