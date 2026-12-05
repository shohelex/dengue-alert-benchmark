import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from dengue_alerts import alerts, noufaily


def _seasonal(rng, n_seasons=6, base=8.0, amp=6.0):
    weeks = np.arange(52)
    mu = base + amp * np.sin(2 * np.pi * (weeks - 13) / 52)
    return [rng.poisson(mu) for _ in range(n_seasons)], mu


def test_injected_outbreak_is_flagged():
    rng = np.random.default_rng(3)
    seasons, _ = _seasonal(rng)
    history, current = seasons[:-1], seasons[-1].astype(float)
    current[30:33] += [25, 40, 25]
    series = np.concatenate(history + [current])
    res = noufaily.improved_farrington(series, 5 * 52 + 31)
    assert set(res) >= {"expected", "upper", "alarm"}
    assert res["alarm"] and res["upper"] < series[5 * 52 + 31]
    alarms = noufaily.noufaily_detector(current, history, pop=100_000)
    assert alarms.shape == current.shape
    assert alarms[30:33].any()


def test_clean_baseline_false_alarm_rate_below_5_percent():
    rng = np.random.default_rng(11)
    rates = []
    for _ in range(6):
        seasons, _ = _seasonal(rng)
        rates.append(noufaily.noufaily_detector(seasons[-1], seasons[:-1], pop=1).mean())
    assert np.mean(rates) < 0.05


def test_past_outbreaks_are_downweighted():
    rng = np.random.default_rng(5)
    seasons, mu = _seasonal(rng)
    seasons = [s.astype(float) for s in seasons]
    for s in seasons[1:4]:
        s[18:23] += [20, 45, 60, 45, 20]
    series = np.concatenate(seasons)
    t = 5 * 52 + 20
    rw = noufaily.improved_farrington(series, t, reweight=True)
    raw = noufaily.improved_farrington(series, t, reweight=False)
    assert rw["expected"] < raw["expected"]
    assert abs(rw["expected"] - mu[20]) < abs(raw["expected"] - mu[20])
    assert rw["weights"].min() < 0.5 < rw["weights"].max()


def test_trend_dropped_without_trend_and_kept_with_strong_trend():
    rng = np.random.default_rng(2)
    seasons, _ = _seasonal(rng)
    flat = noufaily.improved_farrington(np.concatenate(seasons), 5 * 52 + 10)
    growth = np.concatenate([rng.poisson(np.full(52, 5 * np.exp(0.3 * k))) for k in range(6)])
    up = noufaily.improved_farrington(growth, 5 * 52 + 40)
    assert flat["years"] == 5 and not flat["trend"]
    assert up["trend"]
    assert up["expected"] > 5 * np.exp(0.3 * 4.5)


def test_detector_signature_matches_alerts():
    rng = np.random.default_rng(0)
    seasons, _ = _seasonal(rng, n_seasons=2)
    y, flag = alerts.inject_outbreak(seasons[-1], 25, 80, rng)
    out = noufaily.noufaily_detector(y, seasons[:-1], 1)
    assert out.dtype == bool and out.size == y.size
    assert not noufaily.noufaily_detector(y, [], 1).any()


def test_edge_cases_do_not_crash():
    rng = np.random.default_rng(1)
    seasons, _ = _seasonal(rng, n_seasons=2)
    assert noufaily.improved_farrington(seasons[0], 30)["alarm"] is False
    assert noufaily.improved_farrington(np.array([]), 0)["alarm"] is False
    assert noufaily.improved_farrington(seasons[0], 500)["alarm"] is False
    zeros = np.zeros(104)
    assert not noufaily.improved_farrington(zeros, 80)["alarm"]
    gappy = np.concatenate(seasons).astype(float)
    gappy[10:20] = np.nan
    res = noufaily.improved_farrington(gappy, 90)
    assert np.isfinite(res["expected"]) and np.isfinite(res["upper"])
    out = noufaily.noufaily_detector(seasons[1], np.array(seasons[:1]), None)
    assert out.size == 52 and out.dtype == bool
    assert noufaily.noufaily_detector(np.array([]), seasons[:1], None).size == 0
    spike = np.concatenate(seasons).astype(float)
    t = 100
    base = noufaily.improved_farrington(spike, t)
    spike[t - 26] += 500
    assert noufaily.improved_farrington(spike, t)["expected"] == base["expected"]
