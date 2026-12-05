import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import replay


def test_weekly_counts_add_a_city_row_and_drop_out_of_range():
    c = replay.weekly_counts([0, 6, 7, 700], [0, 1, 1, 0], 2, 4)
    assert c.shape == (3, 4)
    assert c[0, 0] == 1 and c[1, 0] == 1 and c[1, 1] == 1
    assert c[2].tolist() == [2, 1, 0, 0]


def test_season_starts_on_a_sunday_in_september():
    s = replay.season_starts([2015])
    day = replay.DAY0 + pd.Timedelta(weeks=s[2015])
    assert day == pd.Timestamp("2015-09-06") and day.day_of_week == 6


def test_prepare_cases_filters_bad_dates_and_marks_valid_hospital_days():
    df = pd.DataFrame({"lat": [-8.05, -8.1, -8.05, np.nan, -8.0, -8.12, -7.99],
                       "lon": [-34.9, -34.95, -34.88, -34.9, -34.9, -34.93, -34.91],
                       "date_symptom_onset": pd.to_datetime(["2020-01-10"] * 7),
                       "date_notification": pd.to_datetime(["2020-01-15", "2019-01-01", "2020-01-12", "2020-01-15",
                                                            "2020-01-13", "2020-01-14", "2020-01-16"]),
                       "date_hospitalization": ["2020-01-13", "", "2020-01-05", "", "", "", ""],
                       "hospitalized": [1, 1, 1, 1, 2, 2, 2], "case_status": ["confirmed"] * 7})
    c = replay.prepare_cases(df, n_zones=2)
    assert len(c) == 5
    assert c["hospital_day"].notna().sum() == 1
    assert c["onset_day"].iloc[0] == (pd.Timestamp("2020-01-10") - replay.DAY0).days


def test_vectorised_ears_matches_the_alerts_module():
    rng = np.random.default_rng(3)
    y = rng.poisson(4, 120).astype(float)
    assert np.allclose(replay.ears_c1_stat(y[None, :])[0], replay.alerts._ears(y, 0, 3.0))


def test_matched_k_is_the_smallest_meeting_the_target():
    assert replay.matched_k({2.0: 3.0, 3.0: 1.2, 4.0: 0.8, 5.0: 0.1}) == 4.0
    assert replay.matched_k({2.0: 3.0, 3.0: 2.0}) == 3.0


def _series(shift=0):
    y = np.r_[np.full(30 + shift, 5.0) + np.arange(30 + shift) % 3, np.full(22 - shift, 60.0)]
    return y


def test_a_stream_that_rises_earlier_gets_an_earlier_lag():
    onset = {(0, 2020): 30}
    early, late = {(0, 2020): replay.alerts._ears(_series(0), 0, 3.0)}, {(0, 2020): replay.alerts._ears(_series(2), 0, 3.0)}
    le, _ = replay.score_stream(early, onset)
    ll, _ = replay.score_stream(late, onset)
    t = replay.lead_table(le[3.0], ll[3.0])
    assert t["lead"].iloc[0] == 2.0


def test_missed_epidemic_takes_the_late_penalty_and_false_alarms_count_before_the_window():
    z = np.zeros(52)
    z[5] = 9.0
    lags, fa = replay.score_stream({(0, 2020): z}, {(0, 2020): 30}, ks=(3.0,))
    assert lags[3.0][(0, 2020)] == replay.LATE + 1
    assert fa[3.0] == pytest.approx(52.0 / 26)


def test_community_days_thin_and_delay():
    cases = pd.DataFrame({"onset_day": np.zeros(20000, int), "notified_day": np.full(20000, 9), "zone": 0})
    rng = np.random.default_rng(0)
    d, _ = replay.community_days(cases, 0.1, (1, 3), rng)
    assert abs(len(d) / 20000 - 0.1) < 0.01 and set(np.unique(d)) == {1, 2, 3}
    d2, _ = replay.community_days(cases, 1.0, None, rng)
    assert set(d2) == {9}


def test_bootstrap_keeps_seasons_together():
    t = pd.DataFrame({"unit": [0, 1, 0, 1], "season": [1, 1, 2, 2], "lead": [2.0, 2.0, 2.0, 2.0]})
    m, lo, hi = replay.bootstrap_mean(t, np.random.default_rng(0), 200)
    assert m == lo == hi == 2.0
