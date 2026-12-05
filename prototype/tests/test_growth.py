import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest

from dengue_alerts import alerts, growth


def test_weekly_serial_interval():
    w = growth.weekly_serial_interval()
    assert w.sum() == pytest.approx(1.0)
    assert 2.0 < (np.arange(1, w.size + 1) * w).sum() < 2.8


def test_rt_probability_tracks_growth_and_decline():
    t = np.arange(20)
    flat, _ = growth.rt_prob_above_one(np.full(20, 50.0))
    grow, _ = growth.rt_prob_above_one(10 * 1.3 ** t)
    fall, _ = growth.rt_prob_above_one(500 * 0.75 ** t)
    assert 0.2 < flat[10:].mean() < 0.8
    assert grow[8:].min() > 0.99
    assert fall[4:13].max() < 0.01


def test_rt_detector_needs_enough_cases():
    y = np.array([0, 0, 1, 0, 2, 1, 3, 2, 4, 3] + [0] * 10, float)
    assert not growth.rt_detector(y, [], 1, min_cases=10).any()


def test_rt_detector_flags_an_injected_outbreak_early():
    rng = np.random.default_rng(0)
    base = rng.poisson(5, 52)
    y, flag = alerts.inject_outbreak(base, 20, 300, rng)
    hist = [rng.poisson(5, 52) for _ in range(3)]
    res = alerts.evaluate(growth.rt_detector(y, hist, 1), flag)
    assert res["detected"] and res["delay_weeks"] <= 2


def _simulate_hmm(rng, n, mu=(2.0, 25.0), size=3.0, p_up=0.04, p_down=0.15):
    s = np.zeros(n, int)
    for t in range(1, n):
        s[t] = rng.random() < (p_up if s[t - 1] == 0 else 1 - p_down)
    m = np.asarray(mu)[s]
    y = rng.negative_binomial(size, size / (size + m))
    return y, s


def test_hmm_fit_recovers_the_states():
    rng = np.random.default_rng(1)
    y, s = _simulate_hmm(rng, 600)
    p = growth.fit_hmm(y, zero_inflated=False)
    assert p["mu"][0] == pytest.approx(2.0, rel=0.35) and p["mu"][1] == pytest.approx(25.0, rel=0.3)


def test_hmm_detector_is_prospective_and_finds_epidemic_weeks():
    rng = np.random.default_rng(2)
    y, s = _simulate_hmm(rng, 260)
    hist, cur, s_cur = [y[i:i + 52] for i in range(0, 208, 52)], y[208:], s[208:]
    prob = growth.hmm_epidemic_prob(cur, hist)
    if s_cur.any():
        assert prob[s_cur == 1].mean() > 0.7
    assert prob[s_cur == 0].mean() < 0.3
    later = cur.copy()
    later[-1] += 500
    assert np.allclose(growth.hmm_epidemic_prob(later, hist)[:-1], prob[:-1])


def test_hmm_is_silent_without_history():
    assert not growth.hmm_detector(np.ones(52), [], 1).any()


def test_detectors_are_registered():
    for name in ("rt_growth", "hmm_nb"):
        assert name in alerts.DETECTORS
    y = np.r_[np.full(30, 3.0), np.full(22, 40.0)]
    hist = [np.full(52, 3.0) + (np.arange(52) % 5) for _ in range(3)]
    for name in ("rt_growth", "hmm_nb"):
        out = alerts.DETECTORS[name](y, hist, 1000)
        assert out.dtype == bool and out.shape == y.shape
        assert out[30:33].any() and not out[:28].any()
    assert not alerts.DETECTORS["rt_growth"](y, hist, 1000)[40:].any()
    assert alerts.DETECTORS["hmm_nb"](y, hist, 1000)[40:].all()


def test_hmm_stays_identifiable_without_past_epidemics():
    hist = np.concatenate([np.full(52, 3.0) + (np.arange(52) % 5) for _ in range(3)])
    p = growth.fit_hmm(hist)
    assert p["mu"][1] >= 2.0 * p["mu"][0] - 1e-9
