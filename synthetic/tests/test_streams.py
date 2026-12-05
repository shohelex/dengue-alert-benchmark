import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest

from denguesim.streams import smartphone_probability


def test_mean_matches_the_share_and_gradients_point_the_right_way():
    rng = np.random.default_rng(0)
    ses = rng.standard_normal(20000)
    female = rng.random(20000) < 0.4
    p = smartphone_probability(ses, female, 0.5, 0.5, np.log(0.32))
    assert p.mean() == pytest.approx(0.5, abs=1e-6)
    assert p[female].mean() < p[~female].mean()
    assert p[ses > 1].mean() > p[ses < -1].mean()


def test_odds_ratio_for_women_is_reproduced():
    female = np.r_[np.zeros(5000, bool), np.ones(5000, bool)]
    p = smartphone_probability(np.zeros(10000), female, 0.5, 0.0, np.log(0.32))
    odds = p / (1 - p)
    assert odds[female][0] / odds[~female][0] == pytest.approx(0.32)


def test_zero_coefficients_reproduce_the_old_constant_share():
    p = smartphone_probability(np.linspace(-2, 2, 50), np.ones(50, bool), 0.37, 0.0, 0.0)
    assert np.all(p == 0.37)
