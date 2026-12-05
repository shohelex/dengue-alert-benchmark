import numpy as np

DEFAULT_IMPORT_CURVE = np.array([0.2, 0.1, 0.1, 0.2, 0.4, 0.8, 1.5, 2.0, 2.2, 2.0, 1.5, 0.6])


class SeasonModel:
    def __init__(self, geo, drivers, params, dates):
        self.geo = geo
        self.dates = dates
        self.T = len(dates)
        self.city_index = {k: i for i, k in enumerate(geo.city_keys)}
        self.cidx = np.array([self.city_index[k] for k in geo.city_of_cell])
        self.M = geo.exposure_matrix(params)
        self.MT = self.M.T.tocsr()
        self.N = geo.pop.astype(float)
        self.presence = self.MT @ self.N
        stack = lambda key: np.stack([drivers[k][key] for k in geo.city_keys])[self.cidx]
        self.a, self.b, self.c = stack("a"), stack("b"), stack("c")
        self.pdr, self.mu = stack("pdr"), stack("mu")
        self.m_shape = stack("m_rel") * stack("habitat")
        self.s0 = params("transmission.susceptible_fraction_start_of_year")
        self.p_ei = 1 - np.exp(-1 / params("transmission.intrinsic_incubation_mean_days"))
        self.p_ir = 1 - np.exp(-1 / params("transmission.human_infectious_days"))
        self.import_rate = params("transmission.importation_per_100k_per_day")
        self.p_sym = params("transmission.symptomatic_fraction")
        self.month_idx = np.array([d.month for d in dates]) - 1
        self.g_bounds = tuple(params("transmission.shape_multiplier_bounds"))
        self.report_lag_days = 10

    def import_curve(self, monthly=None):
        months = np.array([d.month for d in self.dates]) - 1
        curve = (np.asarray(monthly, dtype=float) if monthly is not None else DEFAULT_IMPORT_CURVE)
        daily = curve[months]
        return daily / daily.mean()

    def run(self, m0_city, import_curve, rng=None, g_month=None, init_rate=None):
        n, T = self.geo.n, self.T
        m0 = np.asarray(m0_city)[self.cidx] * self.geo.risk
        g = np.ones(12) if g_month is None else np.asarray(g_month)
        g_day = self.daily_from_monthly(g)
        r0 = np.zeros(n) if init_rate is None else np.asarray(init_rate, dtype=float)
        e0 = r0 / self.p_ei
        i0 = r0 / self.p_ir
        if rng is None:
            S = self.s0 * self.N - e0 - i0
            E = e0.copy()
            I = i0.copy()
        else:
            E = rng.poisson(e0).astype(np.int64)
            I = rng.poisson(i0).astype(np.int64)
            S = np.round(self.s0 * self.N).astype(np.int64) - E - I
        Sv, Ev, Iv = np.ones(n), np.zeros(n), np.zeros(n)
        new_local = np.zeros((n, T), dtype=np.float32)
        new_imp = np.zeros((n, T), dtype=np.float32)
        phi_all = np.zeros((n, T), dtype=np.float32)
        mosq = np.zeros((n, T), dtype=np.float32)
        imp_mean = self.import_rate * self.N / 1e5
        for t in range(T):
            a, b, c = self.a[:, t], self.b[:, t], self.c[:, t]
            m = m0 * self.m_shape[:, t] * g_day[t]
            phi = a * b * m * Iv
            lam_v = a * c * (self.MT @ I) / np.maximum(self.presence, 1.0)
            p_v = 1 - np.exp(-lam_v)
            p_die = 1 - np.exp(-self.mu[:, t])
            p_eip = 1 - np.exp(-self.pdr[:, t])
            Sv, Ev, Iv = (Sv * (1 - p_v) * (1 - p_die) + p_die,
                          (Ev * (1 - p_eip) + Sv * p_v) * (1 - p_die),
                          (Iv + Ev * p_eip) * (1 - p_die))
            p_h = 1 - np.exp(-(self.M @ phi))
            if rng is None:
                new = S * p_h
                imp = np.minimum(imp_mean * import_curve[t], S - new)
                d_ei, d_ir = E * self.p_ei, I * self.p_ir
            else:
                new = rng.binomial(S, p_h)
                imp = np.minimum(rng.poisson(imp_mean * import_curve[t]), S - new)
                d_ei, d_ir = rng.binomial(E, self.p_ei), rng.binomial(I, self.p_ir)
            S = S - new - imp
            E = E + new + imp - d_ei
            I = I + d_ei - d_ir
            new_local[:, t], new_imp[:, t] = new, imp
            phi_all[:, t], mosq[:, t] = phi, m0 * self.m_shape[:, t]
        return {"new_local": new_local, "new_imp": new_imp, "phi": phi_all, "mosq": mosq}

    def symptomatic_by_city(self, out):
        total = (out["new_local"] + out["new_imp"]).sum(axis=1) * self.p_sym
        return np.bincount(self.cidx, weights=total, minlength=len(self.city_index))

    def daily_from_monthly(self, g):
        doy = np.array([d.dayofyear for d in self.dates], dtype=float)
        mids = np.array([15.5 + 30.42 * k for k in range(12)])
        x = np.concatenate([mids - 365, mids, mids + 365])
        y = np.log(np.tile(np.asarray(g, dtype=float), 3))
        return np.exp(np.interp(doy, x, y))

    def monthly_share(self, out):
        daily = (out["new_local"] + out["new_imp"]).sum(axis=0)
        lag = self.report_lag_days
        shifted = np.concatenate([np.zeros(lag), daily[:-lag]])
        by_month = np.bincount(self.month_idx, weights=shifted, minlength=12)
        return by_month / max(by_month.sum(), 1e-12)

    def init_rate_for(self, target_sym_city, month_share):
        jan = np.asarray(target_sym_city) * month_share[0] / self.p_sym / 31.0
        w = self.N * self.geo.risk
        tot = np.bincount(self.cidx, weights=w, minlength=len(self.city_index))
        return jan[self.cidx] * w / tot[self.cidx]

    def calibrate_season(self, target_sym_city, month_share, import_curve, scale_iters, shape_iters=6, log=print):
        month_share = np.asarray(month_share, dtype=float)
        month_share = month_share / month_share.sum()
        init = self.init_rate_for(target_sym_city, month_share)
        g = np.ones(12)
        m0 = None
        for it in range(shape_iters):
            m0 = self.calibrate(target_sym_city, import_curve, scale_iters, log=lambda s: None,
                                g_month=g, init_rate=init, m0_start=m0)
            sim_share = self.monthly_share(self.run(m0, import_curve, g_month=g, init_rate=init))
            ratio = (month_share + 1e-4) / (sim_share + 1e-4)
            err = np.abs(sim_share - month_share).sum() / 2
            log(f"    shape {it + 1}: total variation distance {err:.3f}")
            if err < 0.04:
                break
            step = 0.5 * np.log(ratio) + 0.5 * np.log(np.roll(ratio, -1))
            for _ in range(2):
                step = (np.roll(step, 1) + 2 * step + np.roll(step, -1)) / 4
            g = np.clip(g * np.exp(0.5 * step), *self.g_bounds)
            g = g / np.exp(np.log(g).mean())
            g = np.clip(g, *self.g_bounds)
        return m0, g, init

    def calibrate(self, target_sym_city, import_curve, iterations, log=print, g_month=None, init_rate=None,
                  m0_start=None):
        k = len(self.city_index)
        target = np.maximum(np.asarray(target_sym_city, dtype=float), 1.0)
        m0 = np.full(k, 2.0) if m0_start is None else np.asarray(m0_start, dtype=float).copy()
        lo, hi = np.full(k, np.nan), np.full(k, np.nan)
        for it in range(iterations):
            sim = self.symptomatic_by_city(self.run(m0, import_curve, g_month=g_month, init_rate=init_rate))
            below = sim < target
            lo = np.where(below, m0, lo)
            hi = np.where(~below, m0, hi)
            both = ~np.isnan(lo) & ~np.isnan(hi)
            m0 = np.where(both, np.sqrt(np.nan_to_num(lo, nan=1) * np.nan_to_num(hi, nan=1)),
                          np.where(below, m0 * 2.0, m0 / 2.0))
            err = np.max(np.abs(sim / target - 1))
            log(f"    calibration {it + 1:2d}: max relative error {err:6.3f}")
            if err < 0.03:
                break
        return m0
