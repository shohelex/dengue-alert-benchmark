import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from dengue_alerts import alerts, forecast


def test_injected_outbreak_is_detected_by_ears():
    rng = np.random.default_rng(0)
    base = rng.poisson(5, 52)
    y, flag = alerts.inject_outbreak(base, 30, 80, rng)
    assert y.sum() == base.sum() + 80
    assert flag[30]
    res = alerts.evaluate(alerts.ears_c1(y), flag)
    assert res["detected"]


def test_fixed_count_rule():
    assert alerts.fixed_count([3, 10, 12], 10).tolist() == [False, True, True]


def test_wis_is_zero_for_perfect_point_forecast():
    q = np.array([[5, 5, 5, 5, 5]], dtype=float)
    assert forecast.wis([5], q)[0] == 0


def test_direct_forecast_runs_and_is_monotone_in_quantiles():
    months = pd.date_range("2019-01-01", "2023-12-01", freq="MS")
    rng = np.random.default_rng(1)
    rows, wrows = [], []
    for city in ("a", "b"):
        season = 50 + 400 * np.exp(-((months.month - 9) / 1.5) ** 2)
        rows.append(pd.DataFrame({"city": city, "month": months, "y": rng.poisson(season)}))
        wrows.append(pd.DataFrame({"city": city, "month": months, "t_mean": 26 + 4 * np.sin(months.month / 2),
                                   "rain_mm": 100 + 200 * (months.month.isin([6, 7, 8, 9])), "rh": 75.0}))
    mc, wm = pd.concat(rows), pd.concat(wrows)
    fc = forecast.run_forecasts(mc, wm, {"a": 1e6, "b": 2e6}, months[0], months[-1], horizons=3,
                                models=["seasonal_naive", "glm_nb", "gbm_quantile"])
    assert set(fc["model"]) >= {"seasonal_naive", "glm_nb", "gbm_quantile", "ensemble"}
    q = fc[["q05", "q25", "q50", "q75", "q95"]].to_numpy()
    assert np.all(np.diff(q, axis=1) >= -1e-9)


def test_trust_flags_catch_new_account_bursts():
    from dengue_alerts import trust
    t0 = pd.Timestamp("2023-09-01 10:00")
    n = 12
    rep = pd.DataFrame({
        "stream": ["citizen"] * (n + 3),
        "reporter_type": ["citizen_self_case"] * (n + 3),
        "submitted_at": [t0] * (n + 3),
        "account_created_at": [t0 - pd.Timedelta(hours=5)] * n + [t0 - pd.Timedelta(days=200)] * 3,
        "account_id": [f"sy{i}" for i in range(n)] + ["g1", "g2", "g3"],
        "device_id": ["dev-x"] * n + ["d1", "d2", "d3"],
        "h3_cell": ["c1"] * (n + 3),
    })
    flags = trust.trust_flags(rep)
    assert flags["suspicious"].iloc[:n].all()
    assert not flags["suspicious"].iloc[n:].any()
