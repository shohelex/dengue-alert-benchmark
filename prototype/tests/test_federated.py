import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest

from dengue_alerts import cellbench, federated as fed


def _sim(rng, n_sites=10, n_units=400, n_weeks=40, rate=2.0, surge_week=None, surge=3.0):
    share = np.r_[0.4, np.full(n_sites - 1, 0.6 / (n_sites - 1))]
    lam = np.broadcast_to(rate * share[:, None, None], (n_sites, n_units, n_weeks)).copy()
    if surge_week is not None:
        lam[:, :, surge_week] *= surge
    return rng.poisson(lam)


def test_windows_sum_the_right_weeks():
    x = np.arange(12)
    cur, base, valid = fed._windows(x, cur_weeks=2, base_weeks=3, guard=1)
    t = 10
    assert cur[t] == 9 + 10 and base[t] == 5 + 6 + 7 and valid[t]
    assert not valid[4] and valid[5]


def test_rate_ratio_pvalue_behaviour():
    assert fed.rate_ratio_pvalue(0, 0, 1, 8) == 1.0
    assert fed.rate_ratio_pvalue(2, 16, 1, 8) > 0.3
    assert fed.rate_ratio_pvalue(12, 16, 1, 8) < 1e-3


@pytest.mark.parametrize("mode", ["central", "federated_fisher", "federated_stouffer", "largest_site"])
def test_exact_modes_keep_the_false_alarm_rate(mode):
    rng = np.random.default_rng(0)
    p = fed.surveillance_pvalues(_sim(rng), modes=(mode,))[mode][:, 20:]
    assert (p < 0.01).mean() <= 0.015


@pytest.mark.parametrize("mode", ["secagg_dp", "local_dp"])
def test_dp_modes_keep_the_false_alarm_rate(mode):
    rng = np.random.default_rng(1)
    p = fed.surveillance_pvalues(_sim(rng, rate=6.0), epsilon=1.0, rng=rng, modes=(mode,))[mode][:, 20:]
    assert (p < 0.01).mean() <= 0.02


def test_power_ordering_matches_the_privacy_trade_off():
    rng = np.random.default_rng(2)
    counts = _sim(rng, rate=4.0, surge_week=30, surge=4.0)
    p = fed.surveillance_pvalues(counts, epsilon=0.5, rng=rng)
    power = {m: float((v[:, 30] < 0.01).mean()) for m, v in p.items()}
    assert power["central"] > 0.7
    assert power["federated_stouffer"] > max(0.5, power["largest_site"], power["federated_fisher"])
    assert power["local_dp"] < power["secagg_dp"] <= power["central"] + 0.05


def test_stouffer_uses_mid_p_so_empty_sites_do_not_veto():
    p = fed.rate_ratio_pvalue(np.array([0, 3]), np.array([2, 4]), 1, 8, mid=True)
    assert np.all(p < 1.0)
    assert fed.rate_ratio_pvalue(0, 2, 1, 8) == 1.0


def test_dp_mode_approaches_central_when_noise_vanishes():
    rng = np.random.default_rng(3)
    counts = _sim(rng, surge_week=30)
    p = fed.surveillance_pvalues(counts, epsilon=1e4, rng=rng, modes=("central", "secagg_dp"))
    agree = ((p["central"][:, 30] < 0.01) == (p["secagg_dp"][:, 30] < 0.01)).mean()
    assert agree > 0.85


def test_central_z_is_the_noiseless_limit_of_the_secure_aggregation_mode():
    rng = np.random.default_rng(7)
    counts = _sim(rng, surge_week=30)
    p = fed.surveillance_pvalues(counts, epsilon=1e6, rng=rng, modes=("central_z", "secagg_dp"))
    assert np.allclose(p["central_z"], p["secagg_dp"], atol=1e-3)


def test_dp_modes_need_rng():
    with pytest.raises(ValueError):
        fed.surveillance_pvalues(np.ones((2, 1, 12), int), modes=("secagg_dp",))


def test_site_unit_week_array_and_allocation():
    rep = pd.DataFrame({"facility_pseudonym": ["a", "a", "b", "b", "b"], "h3_cell": ["c1", "c1", "c1", "c2", "c2"],
                        "week": pd.to_datetime(["2025-01-05"] * 3 + ["2025-01-12"] * 2)})
    arr, sites, units, weeks = fed.site_unit_week_array(rep)
    assert sites == ["a", "b"] and units == ["c1", "c2"] and arr.sum() == 5 and arr[0, 0, 0] == 2
    extra = np.zeros((2, 2), int)
    extra[0, 1] = 30
    extra[1, 0] = 9
    alloc = fed.allocate_cases_to_sites(extra, arr, np.random.default_rng(4))
    assert alloc.sum() == 39 and alloc[:, 1, 0].sum() == 9 and alloc[0, 1, 0] == 0


def test_end_to_end_with_cellbench_scoring():
    rng = np.random.default_rng(5)
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(23.8, 90.4, 8), 2))
    weeks = pd.date_range("2024-01-07", periods=104, freq="7D")
    base = _sim(rng, n_sites=6, n_units=len(cells), n_weeks=len(weeks), rate=1.5)
    cw = pd.DataFrame([(c, w, int(base[:, i, j].sum())) for i, c in enumerate(cells) for j, w in enumerate(weeks)],
                      columns=["h3_cell", "week", "count"])
    truth, obs = cellbench.inject_cell_outbreaks(cw, n_outbreaks=4, sizes=(40,), rng=rng)
    extra = truth["outbreak_cases"].to_numpy().reshape(len(cells), len(weeks))
    counts = base + fed.allocate_cases_to_sites(extra, base, rng)
    flags = fed.flags_from_pvalues(fed.surveillance_pvalues(counts, epsilon=1.0, rng=rng), cells, weeks)
    res = {m: cellbench.evaluate_flags(f, truth, name=m, outbreaks=obs).iloc[0] for m, f in flags.items()}
    assert res["central"]["n_outbreaks"] == 4 and res["central"]["sensitivity"] >= 0.5
    assert res["central"]["sensitivity"] >= res["federated_stouffer"]["sensitivity"]
    assert all(r["false_alarms_per_cell_year"] < 2.0 for r in res.values())
