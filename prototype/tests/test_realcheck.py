import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import alerts, realcheck


def test_onset_needs_persistence_above_twice_the_baseline():
    y = np.r_[np.full(16, 4.0), [9, 3, 9, 9, 9, 30, 40]]
    assert realcheck.define_onset(y) == 18
    assert realcheck.define_onset(np.full(40, 4.0)) is None
    assert realcheck.define_onset(np.r_[np.zeros(16), [4, 4, 4, 4]]) is None


def test_evaluate_unit_season_window_and_false_alarms():
    a = np.zeros(52, bool)
    a[[3, 18, 21]] = True
    r = realcheck.evaluate_unit_season(a, onset=20)
    assert r["detected"] and r["lag"] == -2 and r["detected_by_onset"]
    assert r["pre_onset_alarms"] == 1 and r["pre_onset_weeks"] == 16
    r = realcheck.evaluate_unit_season(a, onset=None)
    assert not r["epidemic"] and r["pre_onset_alarms"] == 3 and r["pre_onset_weeks"] == 52


def test_weekly_estimate_scales_partial_weeks():
    w = pd.DataFrame({"admissions": [70, 30, 10], "observed_days": [7, 5, 2]})
    v = realcheck.weekly_estimate(w)["value"]
    assert v[0] == 70 and v[1] == pytest.approx(42.0) and np.isnan(v[2])


def test_season_arrays_align_on_sundays_and_drop_gappy_seasons():
    weeks = pd.date_range("2022-01-02", "2023-12-31", freq="7D")
    vals = np.arange(len(weeks), dtype=float)
    vals[60:70] = np.nan
    w = pd.DataFrame({"unit": "u", "week": weeks, "value": vals})
    s = realcheck.season_arrays(w)
    assert list(s["u"]) == [2022]
    assert s["u"][2022][0] == 0.0
    w.loc[62:63, "value"] = 1.0
    w.loc[[60, 61, 64, 65, 66, 67, 68, 69], "value"] = np.nan
    assert 2023 not in realcheck.season_arrays(w)["u"]


def test_run_respects_minimum_history_and_summarises():
    rng = np.random.default_rng(0)
    seasons = {"u": {y: np.r_[rng.poisson(3, 20), rng.poisson(40, 10), rng.poisson(3, 22)].astype(float)
                     for y in (2021, 2022, 2023)}}
    det = {"ears_c1": alerts.DETECTORS["ears_c1"], "historical_limits": alerts.DETECTORS["historical_limits"]}
    d = realcheck.run(seasons, det, min_history={"historical_limits": 2})
    assert set(d.loc[d["rule"] == "historical_limits", "season"]) == {2023}
    assert len(d[d["rule"] == "ears_c1"]) == 3
    s = realcheck.summarise(d).set_index("rule")
    assert s.loc["ears_c1", "detected_share"] == 1.0


def test_changepoint_onset_finds_the_start_of_growth_and_keeps_epidemic_status():
    rng = np.random.default_rng(0)
    base = rng.poisson(4, 52).astype(float)
    y = base.copy()
    y[24:40] = 4 * np.exp(0.3 * np.arange(16))
    on = realcheck.define_onset(y)
    cp = realcheck.define_onset(y, method="changepoint")
    assert on is not None and abs(cp - 24) <= 3 and cp <= on
    flat = rng.poisson(4, 52).astype(float)
    assert realcheck.define_onset(flat, method="changepoint") is None
    with pytest.raises(ValueError):
        realcheck.define_onset(y, method="other")
