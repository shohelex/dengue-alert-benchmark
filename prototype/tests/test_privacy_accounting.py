import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest

from dengue_alerts import privacy_accounting as pa


def test_basic_composition_sums():
    acc = pa.Accountant()
    for _ in range(52):
        acc.spend(0.1, 1e-8)
    e, d = acc.total("basic")
    assert e == pytest.approx(5.2)
    assert d == pytest.approx(52e-8)


def test_advanced_composition_matches_drv_formula():
    k, eps, dp = 52, 0.1, 1e-6
    acc = pa.Accountant()
    for _ in range(k):
        acc.spend(eps, 1e-9)
    e, d = acc.total("advanced", delta_prime=dp)
    expect = math.sqrt(2 * k * math.log(1 / dp)) * eps + k * eps * (math.exp(eps) - 1)
    assert e == pytest.approx(expect)
    assert d == pytest.approx(k * 1e-9 + dp)
    assert e < acc.total("basic")[0]
    few = pa.Accountant()
    few.spend(1.0)
    few.spend(1.0)
    assert few.total("best")[0] == pytest.approx(2.0)
    assert few.total("advanced")[0] > 2.0


def test_contribution_bound_scales_epsilon():
    acc = pa.Accountant(contribution_bound=3)
    pe, pdl = acc.spend(0.2, 1e-7)
    assert pe == pytest.approx(0.6)
    assert pdl == pytest.approx(3 * math.exp(0.4) * 1e-7)
    for _ in range(9):
        acc.spend(0.2)
    assert acc.total("basic")[0] == pytest.approx(6.0)
    assert len(acc.to_frame()) == 10
    assert acc.remaining(10.0) == pytest.approx(4.0)


def test_weekly_epsilon_for_budget_hits_target():
    for method in ("basic", "advanced"):
        e = pa.weekly_epsilon_for_budget(5.0, 52, contribution_bound=2, method=method)
        acc = pa.Accountant(2)
        for _ in range(52):
            acc.spend(e)
        assert acc.total(method)[0] == pytest.approx(5.0, rel=1e-6)
    assert pa.weekly_epsilon_for_budget(5.0, 52, method="basic") == pytest.approx(5.0 / 52)


def test_donut_displacements_within_bounds():
    rng = np.random.default_rng(1)
    lat = rng.uniform(23.7, 23.9, 5000)
    lon = rng.uniform(90.3, 90.5, 5000)
    for uniform in ("area", "distance"):
        mlat, mlon = pa.donut_mask(lat, lon, 100.0, 400.0, rng, uniform=uniform)
        d = pa.displacement_m(lat, lon, mlat, mlon)
        assert d.min() >= 100.0 - 1e-6 and d.max() <= 400.0 + 1e-6
    mlat, mlon = pa.donut_mask(lat, lon, 100.0, 400.0, rng)
    d = pa.displacement_m(lat, lon, mlat, mlon)
    assert d.mean() == pytest.approx(2 / 3 * (400 ** 3 - 100 ** 3) / (400 ** 2 - 100 ** 2), rel=0.02)
    with pytest.raises(ValueError):
        pa.donut_mask(lat, lon, 300.0, 100.0, rng)


def _pop_grid(n_side=80, spacing_m=20.0, lat0=23.8, lon0=90.4):
    i, j = np.meshgrid(np.arange(n_side) - n_side / 2, np.arange(n_side) - n_side / 2)
    plat = lat0 + i.ravel() * spacing_m / pa.METRES_PER_DEG_LAT
    plon = lon0 + j.ravel() * spacing_m / (pa.METRES_PER_DEG_LAT * math.cos(math.radians(lat0)))
    return pd.DataFrame({"lat": plat, "lon": plon, "pop": 1.0})


def test_k_anonymity_grows_with_r_max_and_matches_uniform_density():
    rng = np.random.default_rng(2)
    pop = _pop_grid()
    lat = np.full(400, 23.8)
    lon = np.full(400, 90.4)
    med = []
    for r_max in (100.0, 200.0, 400.0):
        mlat, mlon = pa.donut_mask(lat, lon, 50.0, r_max, rng)
        k = pa.k_anonymity(lat, lon, mlat, mlon, pop)
        med.append(np.mean(k))
    assert med[0] < med[1] < med[2]
    density = 1e6 / 20.0 ** 2
    assert med[1] == pytest.approx(pa.expected_k_donut(density, 50.0, 200.0), rel=0.1)
    mlat, mlon = pa.donut_mask(lat, lon, 50.0, 200.0, rng)
    k1 = pa.k_anonymity(lat, lon, mlat, mlon, pop)
    k2 = pa.k_anonymity(lat, lon, mlat, mlon, pop.assign(pop=2.0))
    assert np.allclose(k2, 2 * k1)


def test_donut_radii_for_k_and_pop_points_from_cells():
    a, b = pa.donut_radii_for_k(10, 100, 10_000)
    assert pa.expected_k_donut(10_000, a, a) == pytest.approx(10)
    assert pa.expected_k_donut(10_000, b, b) == pytest.approx(100)
    c = h3.latlng_to_cell(23.8, 90.4, 8)
    pts = pa.pop_points_from_cells(pd.DataFrame({"h3": [c], "pop": [700.0]}), child_res=9)
    assert len(pts) == 7 and pts["pop"].sum() == pytest.approx(700.0)


def test_compare_masks_reports_both_mechanisms():
    rng = np.random.default_rng(3)
    centres = [(23.80, 90.40), (23.83, 90.43), (23.77, 90.37)]
    lat = np.concatenate([rng.normal(c[0], 0.002, 300) for c in centres] + [rng.uniform(23.74, 23.86, 300)])
    lon = np.concatenate([rng.normal(c[1], 0.002, 300) for c in centres] + [rng.uniform(90.34, 90.46, 300)])
    pop = _pop_grid(n_side=60, spacing_m=250.0)
    out = pa.compare_masks(lat, lon, rng, pop_points=pop, laplace_eps_per_m=(0.02,),
                           donut_radii_m=((50.0, 150.0), (500.0, 1500.0)), n_rep=2)
    assert list(out["mechanism"]) == ["planar_laplace", "donut", "donut"]
    assert {"hotspot_jaccard", "risk_50m", "median_k", "share_k_below_5"} <= set(out.columns)
    small, large = out.iloc[1], out.iloc[2]
    assert small["min_disp_m"] >= 50.0 - 1e-6
    assert small["hotspot_jaccard"] > large["hotspot_jaccard"]
    assert large["median_k"] > small["median_k"]
    assert small["risk_50m"] == 0.0


def test_edge_cases_nan_empty_and_invalid_inputs():
    rng = np.random.default_rng(4)
    pop = _pop_grid(n_side=20)
    k = pa.k_anonymity([23.8, np.nan], [90.4, 90.4], [23.8005, 23.8], [90.4, 90.4], pop)
    assert np.isnan(k[1]) and k[0] > 0
    assert pa.k_anonymity([], [], [], [], pop).size == 0
    assert pa.k_anonymity([23.8], [90.4], [23.801], [90.4], pop.iloc[:0])[0] == 0.0
    out = pa.compare_masks([23.8, np.nan, 23.81], [90.4, 90.4, 90.41], rng, n_rep=1)
    assert len(out) == 4 and out["mean_disp_m"].notna().all()
    with pytest.raises(ValueError):
        pa.compare_masks([], [], rng)
    with pytest.raises(ValueError):
        pa.Accountant().spend(float("nan"))
    with pytest.raises(ValueError):
        pa.weekly_epsilon_for_budget(1.0, 0)
    assert pa.group_privacy(1.0, 0.0, 1.5)[0] == pytest.approx(2.0)
    assert pa.Accountant().total("best") == (0.0, 0.0)
