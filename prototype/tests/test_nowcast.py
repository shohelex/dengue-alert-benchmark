import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import nowcast as nc

TRUE_P = np.array([0.15, 0.30, 0.20, 0.15, 0.10, 0.05, 0.03, 0.02])
START = pd.Timestamp("2024-01-01")


def simulate(n_weeks=70, seed=0, noise=0.0, crowd_rate=0.5):
    rng = np.random.default_rng(seed)
    t = np.arange(n_weeks)
    lam = 40 + 260 * np.exp(-((t - 40) / 9.0) ** 2)
    lam = lam * np.exp(noise * rng.standard_normal(n_weeks))
    totals = rng.poisson(lam)
    week = np.repeat(t, totals)
    ev = START + pd.to_timedelta(week * 7 + rng.integers(0, 7, week.size), unit="D")
    delay = rng.choice(TRUE_P.size, size=week.size, p=TRUE_P)
    rp = ev + pd.to_timedelta(delay * 7, unit="D")
    ll = pd.DataFrame({"onset_date": ev, "report_date": rp})
    weeks = START + pd.to_timedelta(t * 7, unit="D")
    truth = pd.Series(totals, index=weeks)
    crowd = pd.Series(rng.poisson(crowd_rate * totals), index=weeks)
    return ll, truth, crowd


def week_end(i):
    return START + pd.Timedelta(days=7 * i + 6)


def test_delay_distribution_recovers_known_delays():
    ll, _, _ = simulate(seed=1)
    dd = nc.delay_distribution(ll, max_delay=8, now=week_end(69))
    assert list(dd.columns) == ["delay", "n", "reverse_hazard", "prob", "cum_prob"]
    assert np.isclose(dd["prob"].sum(), 1.0)
    assert np.allclose(dd["prob"].to_numpy()[:8], TRUE_P, atol=0.02)
    assert dd["prob"].iloc[8] < 0.01


def test_nowcast_shape_and_ordering():
    ll, truth, _ = simulate(seed=2)
    out = nc.nowcast(ll, week_end(45), max_delay=8, n_boot=100)
    assert list(out.columns[:5]) == ["week", "observed", "nowcast", "lo90", "hi90"]
    assert len(out) == 9
    assert out["week"].iloc[-1] == START + pd.Timedelta(days=7 * 45)
    assert (out["lo90"] <= out["nowcast"]).all() and (out["nowcast"] <= out["hi90"]).all()
    assert (out["observed"] <= out["lo90"] + 1e-9).all()
    assert out["nowcast"].iloc[0] == out["observed"].iloc[0] == truth.iloc[45 - 8]
    again = nc.nowcast(ll, week_end(45), max_delay=8, n_boot=100)
    pd.testing.assert_frame_equal(out, again)


def test_reports_after_now_are_ignored():
    ll, _, _ = simulate(seed=3)
    now = week_end(40)
    out = nc.nowcast(ll, now, n_boot=50)
    vis = ll[ll["report_date"] <= now]
    last_week = vis["onset_date"].dt.to_period("W-SUN").dt.start_time == out["week"].iloc[-1]
    assert out["observed"].iloc[-1] == last_week.sum()


def test_nowcast_intervals_cover_true_totals():
    ll, truth, _ = simulate(seed=4)
    hits, n, err_now, err_obs = 0, 0, [], []
    for i in range(25, 66, 4):
        out = nc.nowcast(ll, week_end(i), max_delay=8, n_boot=200, seed=i).iloc[1:]
        y = truth.reindex(out["week"]).to_numpy()
        hits += ((y >= out["lo90"]) & (y <= out["hi90"])).sum()
        n += len(out)
        err_now.append(np.abs(out["nowcast"] - y).mean())
        err_obs.append(np.abs(out["observed"] - y).mean())
    assert hits / n >= 0.8
    assert np.mean(err_now) < 0.3 * np.mean(err_obs)


def test_informative_crowd_signal_reduces_error():
    ll, truth, crowd = simulate(n_weeks=80, seed=5, noise=0.35, crowd_rate=1.0)
    e_plain, e_crowd, hits, n = [], [], 0, 0
    for i in range(35, 78, 2):
        plain = nc.nowcast(ll, week_end(i), n_boot=100, seed=i)
        withc = nc.nowcast(ll, week_end(i), crowd=crowd, n_boot=100, seed=i)
        y = truth.reindex(plain["week"]).to_numpy()
        e_plain.append(abs(plain["nowcast"].iloc[-1] - y[-1]))
        e_crowd.append(abs(withc["nowcast"].iloc[-1] - y[-1]))
        lo, hi = withc["lo90"].to_numpy()[-3:], withc["hi90"].to_numpy()[-3:]
        hits += ((y[-3:] >= lo) & (y[-3:] <= hi)).sum()
        n += 3
    assert np.mean(e_crowd) < 0.75 * np.mean(e_plain)
    assert hits / n >= 0.75


@pytest.mark.filterwarnings("ignore:crowd signal ignored")
def test_uninformative_crowd_does_little_harm():
    ll, truth, _ = simulate(n_weeks=80, seed=6, noise=0.2)
    junk = pd.Series(np.random.default_rng(9).poisson(50, 80), index=truth.index)
    e_plain, e_junk = [], []
    for i in range(35, 78, 4):
        plain = nc.nowcast(ll, week_end(i), n_boot=100, seed=i)
        withj = nc.nowcast(ll, week_end(i), crowd=junk, n_boot=100, seed=i)
        y = truth.reindex(plain["week"]).to_numpy()
        e_plain.append(np.abs(plain["nowcast"] - y).mean())
        e_junk.append(np.abs(withj["nowcast"] - y).mean())
    assert np.mean(e_junk) < 1.25 * np.mean(e_plain)


def test_crowd_accepts_frame_and_daily_dates():
    ll, truth, crowd = simulate(seed=7)
    frame = pd.DataFrame({"date": crowd.index + pd.Timedelta(days=2), "suspected": crowd.to_numpy()})
    a = nc.nowcast(ll, week_end(50), crowd=crowd, n_boot=50)
    b = nc.nowcast(ll, week_end(50), crowd=frame, n_boot=50)
    pd.testing.assert_frame_equal(a, b)


def test_missing_crowd_week_is_not_read_as_zero():
    ll, truth, crowd = simulate(n_weeks=80, seed=5, noise=0.35, crowd_rate=1.0)
    now = week_end(60)
    cr = crowd.copy()
    cr.iloc[60] = np.nan
    assert np.isnan(nc._weekly_crowd(cr, "W-SUN").iloc[60])
    plain = nc.nowcast(ll, now, n_boot=100, seed=1)["nowcast"].iloc[-1]
    withc = nc.nowcast(ll, now, crowd=cr, n_boot=100, seed=1)["nowcast"].iloc[-1]
    assert abs(withc - plain) <= 0.1 * plain + 2


def test_constant_crowd_is_ignored():
    ll, truth, _ = simulate(seed=8)
    const = pd.Series(10.0, index=truth.index)
    with pytest.warns(UserWarning, match="crowd signal ignored"):
        withc = nc.nowcast(ll, week_end(50), crowd=const, n_boot=50)
    pd.testing.assert_frame_equal(withc, nc.nowcast(ll, week_end(50), n_boot=50))


def test_edge_inputs():
    empty = pd.DataFrame({"onset_date": pd.to_datetime([]), "report_date": pd.to_datetime([])})
    out = nc.nowcast(empty, "2024-03-03", n_boot=10)
    assert len(out) == 1 and out["nowcast"].iloc[0] == 0
    with pytest.raises(ValueError):
        nc.delay_distribution(empty, 4)
    ll = pd.DataFrame({"onset_date": pd.to_datetime(["2024-01-02", None, "2024-01-10", "2024-03-20"]),
                       "report_date": pd.to_datetime(["2024-01-20", "2024-01-05", None, "2024-01-25"])})
    out = nc.nowcast(ll, "2024-02-04", n_boot=10)
    assert out["observed"].sum() == 1
    out = nc.nowcast(ll.iloc[[3]], "2024-02-04", n_boot=10)
    assert len(out) == 1 and out["observed"].iloc[0] == 0
