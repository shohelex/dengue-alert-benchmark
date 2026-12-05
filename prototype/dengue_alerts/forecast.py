import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
import statsmodels.api as sm

QUANTILES = [0.05, 0.25, 0.5, 0.75, 0.95]


def monthly_counts(official):
    off = official.copy()
    off["date"] = pd.to_datetime(off["date"])
    m = (off.groupby(["city", pd.Grouper(key="date", freq="MS")])["admissions_reported"].sum()
         .reset_index().rename(columns={"date": "month", "admissions_reported": "y"}))
    full = []
    for city, g in m.groupby("city"):
        idx = pd.date_range(g["month"].min(), g["month"].max(), freq="MS")
        full.append(g.set_index("month").reindex(idx).fillna({"y": 0}).assign(city=city)
                    .rename_axis("month").reset_index())
    return pd.concat(full, ignore_index=True)


def climatology(wm, train_end):
    hist = wm[wm["month"] <= train_end]
    clim = hist.groupby(["city", hist["month"].dt.month]).agg(
        t_clim=("t_mean", "mean"), rain_clim=("rain_mm", "mean"), rh_clim=("rh", "mean"))
    return clim.rename_axis(["city", "moy"]).reset_index()


def _features(series, origin_idx, h, clim_row, pop):
    y = series
    t = origin_idx + h
    def ly(i):
        return np.log1p(y[i]) if 0 <= i < len(y) else np.nan
    same_month = t - 12 * int(np.ceil(h / 12))
    return {
        "lag0": ly(origin_idx), "lag1": ly(origin_idx - 1), "lag2": ly(origin_idx - 2),
        "same_month_prev": ly(same_month), "same_month_prev2": ly(same_month - 12),
        "t_clim": clim_row["t_clim"], "rain_clim": np.log1p(clim_row["rain_clim"]), "rh_clim": clim_row["rh_clim"],
        "log_pop": np.log(pop), "h": h,
    }


def build_rows(mc, clim, pops, h, origin_lo, origin_hi):
    rows = []
    for city, g in mc.groupby("city"):
        g = g.sort_values("month").reset_index(drop=True)
        y = g["y"].to_numpy(float)
        months = g["month"]
        cl = clim[clim["city"] == city].set_index("moy")
        for o in range(len(g)):
            if not (origin_lo <= months[o] <= origin_hi):
                continue
            t = o + h
            tm = months[o] + pd.DateOffset(months=h)
            feats = _features(y, o, h, cl.loc[tm.month], pops.get(city, 1e6))
            feats.update({"city": city, "origin": months[o], "target_month": tm,
                          "moy_sin": np.sin(2 * np.pi * tm.month / 12), "moy_cos": np.cos(2 * np.pi * tm.month / 12),
                          "y": y[t] if t < len(y) else np.nan})
            rows.append(feats)
    return pd.DataFrame(rows)


FEATURES = ["lag0", "lag1", "lag2", "same_month_prev", "same_month_prev2", "t_clim", "rain_clim", "rh_clim",
            "log_pop", "moy_sin", "moy_cos"]


def _nb_quantiles(mu, alpha, qs):
    mu = np.maximum(mu, 1e-6)
    if alpha <= 1e-8:
        return np.stack([stats.poisson.ppf(q, mu) for q in qs], axis=1)
    n = 1.0 / alpha
    p = n / (n + mu)
    return np.stack([stats.nbinom.ppf(q, n, p) for q in qs], axis=1)


def fit_predict(train, test, model):
    tr = train.dropna(subset=FEATURES + ["y"])
    Xte = test[FEATURES].fillna(tr[FEATURES].median())
    if model == "seasonal_naive":
        base = np.expm1(test["same_month_prev"].fillna(test["lag0"]).to_numpy())
        resid = np.log1p(tr["y"]) - tr["same_month_prev"].fillna(tr["lag0"])
        qs = np.quantile(resid.dropna(), QUANTILES) if len(resid.dropna()) else np.zeros(len(QUANTILES))
        return np.clip(np.expm1(np.log1p(base)[:, None] + qs[None, :]), 0, None)
    if model == "climatology":
        out = []
        for _, r in test.iterrows():
            hist = tr[(tr["city"] == r["city"]) & (tr["target_month"].dt.month == r["target_month"].month)]["y"]
            vals = hist.to_numpy() if len(hist) else tr["y"].to_numpy()
            out.append(np.quantile(vals, QUANTILES))
        return np.array(out)
    if model == "glm_nb":
        X = sm.add_constant(tr[FEATURES], has_constant="add")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = sm.GLM(tr["y"], X, family=sm.families.Poisson()).fit(maxiter=200)
        mu_tr = res.predict(X)
        alpha = max(float(np.mean(((tr["y"] - mu_tr) ** 2 - mu_tr) / np.maximum(mu_tr, 1e-6) ** 2)), 1e-6)
        mu = res.predict(sm.add_constant(Xte, has_constant="add"))
        return _nb_quantiles(np.clip(mu.to_numpy(), 0, 1e7), alpha, QUANTILES)
    if model == "gbm_quantile":
        out = []
        for q in QUANTILES:
            m = HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300, learning_rate=0.05,
                                              max_leaf_nodes=15, min_samples_leaf=8, random_state=0)
            m.fit(tr[FEATURES], np.log1p(tr["y"]))
            out.append(np.expm1(m.predict(Xte)))
        return np.sort(np.clip(np.stack(out, axis=1), 0, None), axis=1)
    raise ValueError(model)


MODELS = ["seasonal_naive", "climatology", "glm_nb", "gbm_quantile"]


def wis(y, q):
    y = np.asarray(y, float)
    med = q[:, 2]
    score = 0.5 * np.abs(y - med)
    for lo_i, hi_i, alpha in ((1, 3, 0.5), (0, 4, 0.1)):
        lo, hi = q[:, lo_i], q[:, hi_i]
        isc = (hi - lo) + 2 / alpha * (lo - y) * (y < lo) + 2 / alpha * (y - hi) * (y > hi)
        score = score + alpha / 2 * isc
    return score / 2.5


def run_forecasts(mc, wm, pops, train_start, train_end, horizons=24, models=None, chronos_context=60):
    models = list(models or MODELS)
    use_chronos = "chronos" in models
    models = [m for m in models if m != "chronos"]
    clim = climatology(wm, train_end)
    chronos_q = {}
    if use_chronos:
        from .foundation import available, chronos_quantiles
        if available():
            for city, g in mc[mc["month"] <= train_end].groupby("city"):
                ctx = g.sort_values("month")["y"].to_numpy()[-chronos_context:]
                chronos_q[city] = chronos_quantiles(ctx, horizons, QUANTILES)
    out = []
    for h in range(1, horizons + 1):
        train = build_rows(mc, clim, pops, h, train_start + pd.DateOffset(months=12),
                           train_end - pd.DateOffset(months=h))
        test = build_rows(mc_extend(mc, train_end, horizons), clim, pops, h, train_end, train_end)
        if train.empty or test.empty:
            continue
        preds = {}
        for m in models:
            preds[m] = fit_predict(train, test, m)
        if chronos_q:
            preds["chronos"] = np.stack([chronos_q[c][h - 1] for c in test["city"]])
        if "glm_nb" in preds and "gbm_quantile" in preds:
            preds["ensemble"] = (preds["glm_nb"] + preds["gbm_quantile"]) / 2
            if "chronos" in preds:
                preds["ensemble_with_chronos"] = (preds["glm_nb"] + preds["gbm_quantile"] + preds["chronos"]) / 3
        for m, q in preds.items():
            for i, (_, r) in enumerate(test.iterrows()):
                out.append({"model": m, "city": r["city"], "origin": r["origin"], "target_month": r["target_month"],
                            "h": h, **{f"q{int(qq * 100):02d}": q[i, j] for j, qq in enumerate(QUANTILES)}})
    return pd.DataFrame(out)


def mc_extend(mc, train_end, horizons):
    parts = []
    for city, g in mc.groupby("city"):
        g = g[g["month"] <= train_end]
        fut = pd.date_range(train_end + pd.DateOffset(months=1), periods=horizons, freq="MS")
        parts.append(pd.concat([g, pd.DataFrame({"month": fut, "y": np.nan, "city": city})], ignore_index=True))
    return pd.concat(parts, ignore_index=True)


def score(fc, mc):
    m = fc.merge(mc.rename(columns={"month": "target_month"}), on=["city", "target_month"], how="inner")
    if m.empty:
        return pd.DataFrame()
    q = m[[f"q{int(x * 100):02d}" for x in QUANTILES]].to_numpy()
    m["abs_err"] = np.abs(m["y"] - m["q50"])
    m["wis"] = wis(m["y"].to_numpy(), q)
    m["covered_90"] = (m["y"] >= m["q05"]) & (m["y"] <= m["q95"])
    return (m.groupby("model").agg(mae=("abs_err", "mean"), wis=("wis", "mean"), coverage_90=("covered_90", "mean"),
                                   n=("y", "size")).reset_index().sort_values("wis"))
