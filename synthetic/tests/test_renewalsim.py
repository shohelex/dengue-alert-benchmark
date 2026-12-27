import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest
import yaml

import renewalsim as rs

CFG = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs" / "renewal.yaml").read_text(encoding="utf-8"))
ROOT = Path(__file__).resolve().parents[2]


def _state(n=6, pop=20000.0, seed=0):
    rng = np.random.default_rng(seed)
    N = np.full(n, pop)
    return {"M": rs.radiation_matrix(N, rng.uniform(23.7, 23.8, n), rng.uniform(90.3, 90.4, n), 0.6), "N": N,
            "w": rs.serial_interval(16, 6), "pop_share": N / N.sum(), "S": np.floor(np.array([.6, .5, .75, .85])[:, None] * N),
            "hist": np.zeros((4, n, 6))}


def test_serial_interval_is_a_distribution_around_two_weeks():
    w = rs.serial_interval(16, 6)
    assert w.sum() == pytest.approx(1.0) and 2.0 < (np.arange(1, 7) * w).sum() < 2.8


def test_radiation_matrix_is_row_stochastic_and_prefers_near_cells():
    M = rs.radiation_matrix([1000, 1000, 1000], [23.0, 23.01, 23.5], [90.0, 90.0, 90.0], 0.6)
    assert M.sum(axis=1) == pytest.approx(np.ones(3))
    assert np.allclose(np.diag(M), 0.6)
    assert M[0, 1] > M[0, 2]


def test_seasonality_peaks_at_the_peak_week():
    s = rs.seasonal(np.arange(52), 38, 0.8)
    assert s.argmax() == 38 and s.max() == pytest.approx(1.8)


def test_susceptibles_never_go_negative_and_immunity_builds():
    st = _state()
    inf, sec, S, hist = rs.simulate_year(st, 3.0, np.array([.1, .6, .2, .1]), CFG, np.random.default_rng(1))
    assert (S >= 0).all() and inf.sum() > 0
    assert (S <= st["S"]).all()
    assert sec[:, -1].mean() >= sec[:, 0].mean()


def test_same_seed_reproduces_and_calibration_hits_the_target():
    st = _state()
    mix = np.array([.1, .6, .2, .1])
    a = rs.simulate_year(st, 2.0, mix, CFG, np.random.default_rng(5))[0]
    b = rs.simulate_year(st, 2.0, mix, CFG, np.random.default_rng(5))[0]
    assert np.array_equal(a, b)
    R = rs.calibrate_year(st, 2023, 80, CFG)
    inf, sec, _, _ = rs.simulate_year(st, R, rs.serotype_mix(CFG, 2023), CFG, None)
    assert rs.observed_admissions(inf, sec, CFG) == pytest.approx(80, rel=0.02)


def test_cases_peak_in_the_real_season_on_expected_dynamics():
    st = _state(pop=200000.0)
    R = rs.calibrate_year(st, 2023, 800, CFG)
    inf, _, _, _ = rs.simulate_year(st, R, rs.serotype_mix(CFG, 2023), CFG, None)
    assert 28 <= inf.sum(axis=(0, 1)).argmax() <= 44


def test_secondary_infections_raise_admissions():
    inf = np.zeros((4, 1, 52))
    inf[0, 0, 0] = 1000
    none = rs.observed_admissions(inf, np.zeros((1, 52)), CFG)
    allsec = rs.observed_admissions(inf, np.ones((1, 52)), CFG)
    assert allsec > 3 * none


def test_city_targets_are_positive_and_below_the_national_total():
    cells = pd.read_csv(ROOT / CFG["cells_csv"])
    t = rs.city_targets(CFG, cells)
    total_2023 = sum(v for (c, y), v in t.items() if y == 2023)
    assert all(v >= 1 for v in t.values()) and 0 < total_2023 < 321179
    assert t[("dhaka_north", 2023)] > t[("sylhet", 2023)]


def test_small_run_writes_the_tables_the_prototype_reads(tmp_path):
    cfg = dict(CFG, years=[2022, 2023], cities=["sylhet", "barishal"], calibration_iterations=4)
    cells = pd.read_csv(ROOT / cfg["cells_csv"])
    small = cells[cells["city"].isin(list(rs.DHAKA) + cfg["cities"])]
    assert len(small) > 0
    rs.run(cfg, tmp_path, seed=3)
    rep = pd.read_parquet(tmp_path / "reports.parquet")
    truth = pd.read_parquet(tmp_path / "ground_truth.parquet")
    lat = pd.read_parquet(tmp_path / "latent_cell_week.parquet")
    assert set(rep["report_id"]) == set(truth["report_id"]) and rep["report_id"].is_unique
    assert {"case_status", "submitted_at", "lat", "lon", "reporter_type", "facility_id", "stream"} <= set(rep.columns)
    assert set(rep["case_status"]) <= {"confirmed", "suspected", "discarded"}
    assert {"true_new_symptomatic_onsets", "ses_index", "week_start", "h3_cell"} <= set(lat.columns)
    assert set(rep["city"]) <= {"sylhet", "barishal", "dhaka_north", "dhaka_south"}


def test_gradient_override_keeps_the_epidemics_and_changes_only_the_reports(tmp_path):
    cfg = dict(CFG, cities=["barishal"], years=[2022, 2023], calibration_iterations=4)
    rs.run(cfg, tmp_path / "base", 7001)
    rs.run(dict(cfg, citizen_ses_log_ratio_override=0.0), tmp_path / "flat", 7001)
    rs.run(dict(cfg, citizen_ses_log_ratio_override=1.2), tmp_path / "steep", 7001)
    lat = {k: pd.read_parquet(tmp_path / k / "latent_cell_week.parquet") for k in ("base", "flat", "steep")}
    pd.testing.assert_frame_equal(lat["base"], lat["flat"])
    pd.testing.assert_frame_equal(lat["base"], lat["steep"])
    ses = lat["base"].drop_duplicates("h3_cell").set_index("h3_cell")["ses_index"]

    def citizen_share_in_richer_half(name):
        rep = pd.read_parquet(tmp_path / name / "reports.parquet")
        rep = rep[rep["stream"] == "citizen"]
        cell = pd.Series([rs.h3.latlng_to_cell(a, b, 8) for a, b in zip(rep["lat"], rep["lon"])])
        return float((cell.map(ses) > ses.median()).mean())

    assert citizen_share_in_richer_half("flat") < citizen_share_in_richer_half("base") < citizen_share_in_richer_half("steep")
    n_fac = {k: int((pd.read_parquet(tmp_path / k / "reports.parquet")["stream"] == "facility").sum()) for k in lat}
    assert abs(n_fac["flat"] - n_fac["base"]) < 0.2 * n_fac["base"]


def test_ofi_override_keeps_the_epidemics_and_lowers_the_dengue_share(tmp_path):
    cfg = dict(CFG, cities=["barishal"], years=[2022, 2023], calibration_iterations=4)
    rs.run(cfg, tmp_path / "base", 7001)
    rs.run(dict(cfg, ofi_per_person_year_override=3 * cfg["ofi_per_person_year"]), tmp_path / "noisy", 7001)
    lat = {k: pd.read_parquet(tmp_path / k / "latent_cell_week.parquet") for k in ("base", "noisy")}
    pd.testing.assert_frame_equal(lat["base"], lat["noisy"])

    def dengue_share(name):
        rep = pd.read_parquet(tmp_path / name / "reports.parquet")
        truth = pd.read_parquet(tmp_path / name / "ground_truth.parquet")
        return float(rep.merge(truth, on="report_id")["true_condition"].eq("dengue").mean())

    assert dengue_share("noisy") < dengue_share("base")
