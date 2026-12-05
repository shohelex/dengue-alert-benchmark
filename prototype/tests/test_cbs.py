import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest

from dengue_alerts import cbs, cellbench

LAT0, LON0 = 23.80, 90.40
M_PER_DEG = 111_320.0


def _pt(dx_m, dy_m):
    return LAT0 + dy_m / M_PER_DEG, LON0 + dx_m / (M_PER_DEG * np.cos(np.radians(LAT0)))


def _reports(points, days, status="suspected"):
    lat, lon = zip(*points)
    t = pd.Timestamp("2025-07-01") + pd.to_timedelta(days, unit="D")
    return pd.DataFrame({"lat": lat, "lon": lon, "submitted_at": t, "case_status": status})


def test_third_case_within_500m_and_14_days_raises_the_alert():
    rep = _reports([_pt(0, 0), _pt(200, 0), _pt(0, 300)], [0, 5, 12])
    out = cbs.cbs_alerts(rep)
    assert out["row"].tolist() == [2] and out["n_cases"].tolist() == [3]


def test_no_alert_when_cases_are_too_far_apart_in_space_or_time():
    assert cbs.cbs_alerts(_reports([_pt(0, 0), _pt(400, 0), _pt(800, 0)], [0, 1, 2])).empty
    assert cbs.cbs_alerts(_reports([_pt(0, 0), _pt(50, 0), _pt(0, 50)], [0, 10, 20])).empty


def test_window_includes_the_report_and_excludes_exactly_14_days_back():
    rep = _reports([_pt(0, 0), _pt(10, 0), _pt(0, 10)], [0, 1, 14])
    assert cbs.cbs_alerts(rep).empty
    assert len(cbs.cbs_alerts(rep, window_days=15)) == 1


def test_discarded_reports_do_not_count():
    rep = _reports([_pt(0, 0), _pt(10, 0), _pt(0, 10)], [0, 1, 2])
    rep.loc[1, "case_status"] = "discarded"
    assert cbs.cbs_alerts(rep).empty


def test_alerts_across_block_boundaries_match_a_brute_force_count():
    rng = np.random.default_rng(0)
    n = 400
    pts = [_pt(*xy) for xy in rng.uniform(0, 3000, size=(n, 2))]
    rep = _reports(pts, rng.uniform(0, 120, size=n))
    got = cbs.cbs_alerts(rep)
    xy = np.column_stack([(rep["lon"] - LON0) * M_PER_DEG * np.cos(np.radians(LAT0)), (rep["lat"] - LAT0) * M_PER_DEG])
    t = rep["submitted_at"].to_numpy()
    d = np.hypot(*(xy[:, None, :] - xy[None, :, :]).transpose(2, 0, 1))
    dt = t[:, None] - t[None, :]
    within = (d <= 500) & (dt >= np.timedelta64(0, "D")) & (dt < np.timedelta64(14, "D"))
    expected = set(np.where(within.sum(axis=1) >= 3)[0])
    assert set(got["row"]) == expected


def test_clusters_merge_nearby_alerts_and_separate_distant_ones():
    a = _reports([_pt(0, 0), _pt(20, 0), _pt(0, 20), _pt(30, 30)], [0, 1, 2, 3])
    b = _reports([_pt(5000, 0), _pt(5020, 0), _pt(5000, 20)], [0, 1, 2])
    alerts = cbs.cbs_alerts(pd.concat([a, b], ignore_index=True))
    _, summary = cbs.cbs_clusters(alerts)
    assert len(alerts) == 3 and len(summary) == 2
    assert sorted(summary["n_alerts"]) == [1, 2]


def test_cell_week_flags_use_epidemiological_weeks():
    alerts = cbs.cbs_alerts(_reports([_pt(0, 0), _pt(10, 0), _pt(0, 10)], [0, 1, 2]))
    flags = cbs.cell_week_flags(alerts)
    assert flags["week"].tolist() == [pd.Timestamp("2025-06-29")]
    assert flags["h3_cell"].tolist() == [h3.latlng_to_cell(*_pt(0, 10), 8)]


def test_alert_burden_reproduces_the_pilot_arithmetic():
    assert cbs.alert_burden(10191, 128626, 6) == pytest.approx(13.2, abs=0.05)


def test_points_from_cell_weeks_land_in_their_cell_and_week():
    rng = np.random.default_rng(1)
    cell = h3.latlng_to_cell(LAT0, LON0, 8)
    cw = pd.DataFrame({"h3_cell": [cell, cell], "week": pd.to_datetime(["2025-06-29", "2025-07-06"]),
                       "outbreak_cases": [7, 0]})
    pts = cbs.points_from_cell_weeks(cw, rng)
    assert len(pts) == 7
    assert all(h3.latlng_to_cell(a, b, 8) == cell for a, b in zip(pts["lat"], pts["lon"]))
    assert pts["submitted_at"].between(pd.Timestamp("2025-06-29"), pd.Timestamp("2025-07-06")).all()


def test_injected_outbreak_is_detected_end_to_end():
    rng = np.random.default_rng(2)
    centre = h3.latlng_to_cell(LAT0, LON0, 8)
    cells = list(h3.grid_disk(centre, 3))
    n = 300
    bg_cells = rng.choice(cells, size=n)
    lat_lon = np.array([h3.cell_to_latlng(c) for c in bg_cells])
    bg = pd.DataFrame({"lat": lat_lon[:, 0], "lon": lat_lon[:, 1],
                       "submitted_at": pd.Timestamp("2024-01-07") + pd.to_timedelta(rng.uniform(0, 728, n), unit="D"),
                       "case_status": "suspected"})
    cw = cellbench.build_cell_weeks(bg, cells=cells)
    truth, obs = cellbench.inject_cell_outbreaks(cw, n_outbreaks=3, sizes=(40,), rng=rng)
    pts = cbs.points_from_cell_weeks(truth, rng)
    flags = cbs.cell_week_flags(cbs.cbs_alerts(pd.concat([bg, pts], ignore_index=True)))
    res = cellbench.evaluate_flags(flags, truth, name="cbs_3_500m_14d", outbreaks=obs)
    row = res[res["size"] == "all"].iloc[0]
    assert row["n_outbreaks"] == 3 and row["sensitivity"] == 1.0
    assert row["false_alarms_per_cell_year"] < 1.0


def test_yield_is_shrunk_and_clipped():
    t = pd.Series({"big": 1000.0, "small": 2.0, "none": 0.0})
    r = pd.Series({"big": 100.0, "small": 2.0})
    y = cellbench.shrunken_yield(r, t, prior_cases=50.0)
    overall = 102 / 1002
    assert y["big"] == pytest.approx((100 + 50 * overall) / 1050)
    assert y["small"] == pytest.approx((2 + 50 * overall) / 52)
    assert y["none"] == pytest.approx(overall)


def test_thinning_keeps_footprints_and_reports_the_right_share():
    rng = np.random.default_rng(6)
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(LAT0, LON0, 8), 2))
    weeks = pd.date_range("2024-01-07", periods=104, freq="7D")
    cw = pd.DataFrame([(c, w, 1) for c in cells for w in weeks], columns=["h3_cell", "week", "count"])
    truth, _ = cellbench.inject_cell_outbreaks(cw, n_outbreaks=4, sizes=(2000,), rng=rng)
    thin = cellbench.thin_outbreaks(truth, pd.Series(0.1, index=cells), rng)
    assert thin["outbreak_cases"].sum() / truth["outbreak_cases"].sum() == pytest.approx(0.1, abs=0.02)
    assert (thin["count"] == thin["baseline_count"] + thin["outbreak_cases"]).all()
    assert thin["outbreak_id"].equals(truth["outbreak_id"])
    assert thin["outbreak_true_cases"].sum() == truth["outbreak_cases"].sum()


def test_reporting_profiles():
    v = np.r_[np.full(40, 10.0), np.full(12, 200.0)]
    p, d = cellbench.reporting_profile(v, "saturation")
    assert d == 0 and p[-1] < p[0] < 1
    p, _ = cellbench.reporting_profile(np.ones(104), "drift")
    assert p[-52] == pytest.approx(1.0) and p[-1] == pytest.approx(0.5)
    p, d = cellbench.reporting_profile(np.ones(10), "delay")
    assert np.all(p == 1) and d == 0.4
    with pytest.raises(ValueError):
        cellbench.reporting_profile(np.ones(3), "nonsense")


def test_delay_moves_reports_without_losing_them():
    rng = np.random.default_rng(0)
    c = np.full((3, 20), 50)
    out = cellbench.distort_counts(c, np.ones(20), 0.4, rng)
    assert out[:, :-1].sum() + out[:, -1].sum() <= c.sum() and out[:, 0].mean() < 40
    assert abs(out.sum() - c.sum()) <= 3 * 50


def test_distort_truth_keeps_footprints_and_thins_both_parts():
    rng = np.random.default_rng(1)
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(LAT0, LON0, 8), 1))
    weeks = pd.date_range("2024-01-07", periods=104, freq="7D")
    cw = pd.DataFrame([(c, w, 20) for c in cells for w in weeks], columns=["h3_cell", "week", "count"])
    truth, _ = cellbench.inject_cell_outbreaks(cw, n_outbreaks=2, sizes=(300,), rng=rng)
    out, p, d = cellbench.distort_truth(truth, "drift", rng)
    assert out["outbreak_id"].equals(truth.sort_values(["h3_cell", "week"]).reset_index(drop=True)["outbreak_id"])
    assert out["baseline_count"].sum() < truth["baseline_count"].sum()
    assert out["outbreak_cases"].sum() <= truth["outbreak_cases"].sum()
    assert (out["count"] == out["baseline_count"] + out["outbreak_cases"]).all()
    same, _, _ = cellbench.distort_truth(truth, "none", rng)
    assert same["count"].sum() == truth["count"].sum()


def test_distort_points_thins_by_week_and_delays():
    rng = np.random.default_rng(2)
    pts = pd.DataFrame({"submitted_at": pd.Timestamp("2025-07-02") + pd.to_timedelta(np.zeros(4000), unit="D")})
    p = pd.Series([0.25], index=[pd.Timestamp("2025-06-29")])
    out = cellbench.distort_points(pts, p, 0.0, rng)
    assert abs(len(out) / 4000 - 0.25) < 0.03
    late = cellbench.distort_points(pts, pd.Series(dtype=float), 1.0, rng)
    assert (late["submitted_at"] == pd.Timestamp("2025-07-09")).all()


def test_matched_false_alarm_selection_is_conservative():
    amoc = pd.DataFrame({"rule": ["a"] * 3 + ["b"] * 2,
                         "threshold": [1, 2, 3, 5, 6],
                         "false_alarms_per_cell_year": [3.0, 0.9, 0.2, 2.0, 1.5],
                         "mean_delay_penalised": [0.5, 1.0, 2.0, 0.1, 0.2],
                         "mean_delay": [0.5, 1.0, 2.0, 0.1, 0.2], "sensitivity": [1, 1, 0.8, 1, 1],
                         "ppv": [0.1, 0.3, 0.5, 0.1, 0.1]})
    out = cellbench.at_matched_false_alarms(amoc, target=1.0).set_index("rule")
    assert out.loc["a", "threshold"] == 2 and out.loc["a", "mean_delay_penalised"] == 1.0
    assert np.isnan(out.loc["b", "threshold"])


def test_evaluate_flags_matches_evaluate_for_the_same_rule():
    rng = np.random.default_rng(3)
    cells = list(h3.grid_disk(h3.latlng_to_cell(LAT0, LON0, 8), 2))
    weeks = pd.date_range("2024-01-07", periods=104, freq="7D")
    cw = pd.DataFrame([(c, w, int(rng.poisson(0.5))) for c in cells for w in weeks], columns=["h3_cell", "week", "count"])
    truth, obs = cellbench.inject_cell_outbreaks(cw, n_outbreaks=4, sizes=(30,), rng=rng)
    rule = cellbench.CELL_DETECTORS["fixed_count_7d_10"]
    direct, _ = cellbench.evaluate({"r": rule}, truth, sweeps={}, outbreaks=obs)
    alert = truth.groupby("h3_cell", sort=False)["count"].transform(lambda s: s >= 10)
    flags = truth.loc[alert.astype(bool), ["h3_cell", "week"]].assign(alert=True)
    via_flags = cellbench.evaluate_flags(flags, truth, name="r", outbreaks=obs)
    cols = ["sensitivity", "median_delay", "false_positive_rate", "ppv"]
    pd.testing.assert_frame_equal(direct[cols].reset_index(drop=True), via_flags[cols].reset_index(drop=True))
