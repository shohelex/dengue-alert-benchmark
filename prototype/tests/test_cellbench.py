import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd

from dengue_alerts import cellbench

CENTRE = h3.latlng_to_cell(23.78, 90.40, 8)
N_CELLS, N_WEEKS = 50, 104


def _grid():
    return list(h3.grid_disk(CENTRE, 4))[:N_CELLS]


def _cell_weeks(rng, lam=0.4):
    cells = _grid()
    weeks = pd.date_range("2022-01-02", periods=N_WEEKS, freq="7D")
    season = 1 + np.sin(2 * np.pi * np.arange(N_WEEKS) / 52)
    y = rng.poisson(lam * season, size=(N_CELLS, N_WEEKS))
    idx = pd.MultiIndex.from_product([cells, weeks], names=["h3_cell", "week"])
    return pd.DataFrame({"count": y.ravel()}, index=idx).reset_index()


def test_build_cell_weeks_zero_fills_and_filters_status():
    lat, lon = h3.cell_to_latlng(CENTRE)
    t = pd.to_datetime(["2023-07-03 09:00", "2023-07-04 10:00", "2023-07-20 11:00", "2023-07-05 12:00"])
    rep = pd.DataFrame({"lat": lat, "lon": lon, "submitted_at": t,
                        "case_status": ["confirmed", "suspected", "confirmed", "negative"]})
    other = list(h3.grid_disk(CENTRE, 1))[1]
    cw = cellbench.build_cell_weeks(rep, cells=[other])
    assert set(cw["h3_cell"]) == {CENTRE, other}
    assert cw["week"].nunique() == 3
    assert len(cw) == 6 and cw["count"].sum() == 3
    c = cw[cw["h3_cell"] == CENTRE].set_index("week")["count"]
    assert c[pd.Timestamp("2023-07-02")] == 2 and c[pd.Timestamp("2023-07-09")] == 0


def test_rolling_window_flags_14d_catches_spread_cluster():
    lat, lon = h3.cell_to_latlng(CENTRE)
    t = pd.date_range("2023-07-01", periods=10, freq="D") + pd.Timedelta(hours=10)
    rep = pd.DataFrame({"lat": lat, "lon": lon, "submitted_at": t, "case_status": "suspected"})
    assert not cellbench.rolling_window_flags(rep, 7)["alert"].any()
    assert cellbench.rolling_window_flags(rep, 14)["alert"].any()


def test_14d_score_uses_previous_week():
    s = cellbench.window_14d_score(np.array([4, 6, 1]), [np.array([0, 5])], 1)
    assert s.tolist() == [9, 10, 7]


def test_missing_time_or_location_rows_are_dropped_and_empty_input_works():
    lat, lon = h3.cell_to_latlng(CENTRE)
    rep = pd.DataFrame({"lat": [lat, lat, np.nan], "lon": [lon, lon, lon],
                        "submitted_at": pd.to_datetime([None, "2023-07-03", "2023-07-10"]),
                        "case_status": "confirmed"})
    cw = cellbench.build_cell_weeks(rep)
    assert cw["count"].tolist() == [1]
    assert cellbench.rolling_window_flags(rep, 7)["alert"].sum() == 0
    empty = rep.iloc[:0]
    assert cellbench.build_cell_weeks(empty).empty
    assert cellbench.rolling_window_flags(empty, 14).empty
    cw = cellbench.build_cell_weeks(empty, cells=[CENTRE], start="2023-07-02", end="2023-07-16")
    assert len(cw) == 3 and cw["count"].sum() == 0


def test_ears_c3_score_keeps_length_on_short_series():
    for n in (0, 1, 2, 12):
        assert cellbench.ears_c3_score(np.arange(n, dtype=float), [], 1).shape == (n,)


def test_inject_rejects_series_too_short_for_start_range():
    rng = np.random.default_rng(0)
    cw = _cell_weeks(rng)
    short = cw[cw["week"] < cw["week"].min() + pd.Timedelta(weeks=4)]
    try:
        cellbench.inject_cell_outbreaks(short, 1, (10,), rng)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_inject_cell_outbreaks_spreads_over_ring_without_overlap():
    rng = np.random.default_rng(3)
    cw = _cell_weeks(rng)
    out, obs = cellbench.inject_cell_outbreaks(cw, 8, (20, 40), rng)
    assert len(obs) == 8
    assert out["outbreak_cases"].sum() == obs["size"].sum()
    assert (out["count"] == out["baseline_count"] + out["outbreak_cases"]).all()
    cells = set(_grid())
    for _, o in obs.iterrows():
        fp = out[out["outbreak_id"] == o["outbreak_id"]]
        ring = {c for c in h3.grid_disk(o["centre"], 1) if c in cells}
        assert set(fp["h3_cell"]) == ring
        assert fp["week"].min() == o["start_week"]
        assert o["start_index"] >= N_WEEKS - 52
    assert out.groupby(["h3_cell", "week"]).size().max() == 1


def test_evaluate_scores_large_outbreaks_and_amoc_is_monotone():
    rng = np.random.default_rng(5)
    cw = _cell_weeks(rng, lam=0.0)
    out, obs = cellbench.inject_cell_outbreaks(cw, 5, (200,), rng, centre_share=0.8)
    pops = {c: 20_000 for c in _grid()}
    dets = {k: cellbench.CELL_DETECTORS[k] for k in ("fixed_count_7d_10", "fixed_count_14d_10", "ears_c1")}
    summary, amoc = cellbench.evaluate(dets, out, pops, cellbench.THRESHOLD_SWEEPS, outbreaks=obs)
    s = summary[summary["size"] == "all"].set_index("detector")
    assert s.loc["fixed_count_7d_10", "sensitivity"] == 1.0
    assert s.loc["fixed_count_7d_10", "false_positive_rate"] == 0.0
    assert s.loc["fixed_count_7d_10", "ppv"] == 1.0
    assert s.loc["fixed_count_14d_10", "median_delay"] <= s.loc["fixed_count_7d_10", "median_delay"]
    fc = amoc[amoc["rule"] == "fixed_count_7d"].sort_values("threshold")
    assert np.all(np.diff(fc["false_alarms_per_cell_year"]) <= 1e-12)
    assert np.all(np.diff(fc["mean_delay_penalised"]) >= -1e-12)
    assert set(amoc["rule"]) == set(cellbench.THRESHOLD_SWEEPS)


def test_benchmark_runs_all_detectors_on_small_grid():
    rng = np.random.default_rng(7)
    cw = _cell_weeks(rng)
    pops = {c: float(rng.integers(5_000, 40_000)) for c in _grid()}
    out, obs, summary, amoc = cellbench.benchmark(cw, pops, rng, n_outbreaks=6, sizes=(15, 60))
    assert set(summary["detector"]) == set(cellbench.CELL_DETECTORS)
    assert set(summary["size"]) == {"all", 15, 60}
    allr = summary[summary["size"] == "all"]
    assert allr["sensitivity"].between(0, 1).all()
    assert allr["false_positive_rate"].between(0, 1).all()
    assert (allr["ppv"].dropna().between(0, 1)).all()
    big = summary[(summary["size"] == 60) & (summary["detector"] == "fixed_count_14d_10")]
    assert big["sensitivity"].iloc[0] >= 0.5
    assert {"false_alarms_per_cell_year", "mean_delay"} <= set(amoc.columns)
