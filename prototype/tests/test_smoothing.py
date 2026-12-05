import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest

from dengue_alerts import smoothing

CENTER = h3.latlng_to_cell(23.78, 90.40, 8)


def grid(k):
    return sorted(h3.grid_disk(CENTER, k))


def test_small_population_rate_is_shrunk_toward_neighbourhood_mean():
    rng = np.random.default_rng(0)
    cells = grid(4)
    pop = np.full(len(cells), 10_000.0)
    cnt = rng.poisson(10, len(cells)).astype(float)
    i = cells.index(CENTER)
    pop[i], cnt[i] = 20.0, 3.0
    df = pd.DataFrame({"h3_cell": cells, "count": cnt, "pop": pop})
    for local in (True, False):
        sm = smoothing.eb_smooth(df, local=local).set_index("h3_cell")
        raw, s, prior = sm.loc[CENTER, ["raw_rate", "smoothed_rate", "prior_mean"]]
        nb = [c for c in h3.grid_disk(CENTER, 1)]
        nb_mean = df.set_index("h3_cell").loc[nb, "count"].sum() / df.set_index("h3_cell").loc[nb, "pop"].sum()
        assert abs(s - nb_mean) < 0.05 * abs(raw - nb_mean)
        assert sm.loc[CENTER, "shrinkage"] > 0.9
        big = sm.drop(index=CENTER)
        assert sm.loc[CENTER, "shrinkage"] > big["shrinkage"].max()
        assert np.allclose(big["smoothed_rate"].mean(), big["raw_rate"].mean(), rtol=0.05)


def test_posterior_mean_matches_marshall_formula():
    rng = np.random.default_rng(1)
    cells = grid(3)
    pop = rng.integers(200, 20_000, len(cells)).astype(float)
    cnt = rng.poisson(pop * 2e-3 * rng.gamma(4, 0.25, len(cells))).astype(float)
    sm = smoothing.eb_smooth(pd.DataFrame({"h3_cell": cells, "count": cnt, "pop": pop}), local=False)
    m = cnt.sum() / pop.sum()
    a = sm["prior_var"].iloc[0]
    marshall = m + a / (a + m / pop) * (cnt / pop - m)
    assert np.allclose(sm["smoothed_rate"], marshall)
    assert np.allclose(sm["smoothed_rate"], sm["post_shape"] / sm["post_rate"])
    assert np.allclose(sm["smoothed_rate_per_10k"], sm["smoothed_rate"] * 1e4)


def test_planted_high_risk_patch_has_high_exceedance_probability():
    rng = np.random.default_rng(2)
    cells = grid(6)
    pop = rng.integers(3_000, 8_000, len(cells)).astype(float)
    patch = set(h3.grid_disk(CENTER, 1))
    rr = np.array([4.0 if c in patch else 1.0 for c in cells])
    cnt = rng.poisson(pop * 1e-3 * rr).astype(float)
    df = pd.DataFrame({"h3_cell": cells, "count": cnt, "pop": pop})
    for local in (True, False):
        sm = smoothing.eb_smooth(df, local=local, threshold=1.5)
        inside = sm["h3_cell"].isin(patch)
        outside = sm.loc[~inside, "exceedance_prob"]
        assert sm.loc[inside, "exceedance_prob"].min() > 0.8
        assert outside.median() < 0.1
        assert (outside > 0.5).mean() < 0.05
        assert (outside > 0.8).sum() == 0
        assert np.allclose(sm["exceedance_prob"], smoothing.exceedance_prob(sm, 1.5))
        assert (smoothing.exceedance_prob(sm, 3.0) <= sm["exceedance_prob"] + 1e-12).all()


def test_expected_counts_give_relative_risks_against_one():
    cells = grid(2)
    expected = np.full(len(cells), 5.0)
    cnt = np.full(len(cells), 5.0)
    cnt[0] = 30.0
    sm = smoothing.eb_smooth(pd.DataFrame({"h3_cell": cells, "count": cnt, "expected": expected}))
    assert (sm["reference_rate"] == 1.0).all()
    assert np.allclose(sm["relative_risk"], sm["smoothed_rate"])
    assert sm["relative_risk"].iloc[0] == sm["relative_risk"].max()
    assert "smoothed_rate_per_10k" not in sm


def test_homogeneous_rates_and_empty_cells_do_not_break():
    cells = grid(2)
    pop = np.full(len(cells), 1000.0)
    pop[1] = 0.0
    cnt = np.where(pop > 0, 5.0, 0.0)
    sm = smoothing.eb_smooth(pd.DataFrame({"h3_cell": cells, "count": cnt, "pop": pop}))
    assert np.isfinite(sm["smoothed_rate"]).all()
    assert np.allclose(sm["smoothed_rate"], 5e-3, rtol=1e-3)
    assert np.isnan(sm["raw_rate"].iloc[1])
    assert (sm["exceedance_prob"] < 0.01).all()


def test_empty_input_and_quiet_week():
    empty = smoothing.eb_smooth(pd.DataFrame({"h3_cell": [], "count": [], "pop": []}))
    assert len(empty) == 0 and {"smoothed_rate", "exceedance_prob", "post_shape"} <= set(empty)
    cells = grid(2)
    for col in ("pop", "expected"):
        for local in (True, False):
            df = pd.DataFrame({"h3_cell": cells, "count": 0.0, col: 1000.0 if col == "pop" else 2.0})
            sm = smoothing.eb_smooth(df, local=local)
            assert np.isfinite(sm["smoothed_rate"]).all() and (sm["smoothed_rate"] < 1e-9).all()
            assert np.allclose(sm["exceedance_prob"], 0.0)


def test_duplicate_cells_rejected_in_local_mode():
    cells = grid(1)
    df = pd.DataFrame({"h3_cell": cells + cells, "count": 1.0, "pop": 1000.0})
    with pytest.raises(ValueError):
        smoothing.eb_smooth(df, local=True)
    assert len(smoothing.eb_smooth(df, local=False)) == 2 * len(cells)


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        smoothing.eb_smooth(pd.DataFrame({"h3_cell": [CENTER], "count": [1]}))
