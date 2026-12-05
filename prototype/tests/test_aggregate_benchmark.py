import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

import aggregate_benchmark as ab


def _amoc(seed, rule, rows):
    return pd.DataFrame([{"rule": rule, "threshold": t, "false_alarms_per_cell_year": fa,
                          "mean_delay_penalised": d, "mean_delay": d, "sensitivity": 1.0, "ppv": 0.5,
                          "seed": seed, "city": "c", "family": "main"} for t, fa, d in rows])


def test_cross_fitting_chooses_on_one_half_and_scores_the_other():
    even = [(1, 3.0, 0.5), (2, 0.8, 1.0), (3, 0.2, 2.0)]
    odd = [(1, 3.0, 0.5), (2, 1.6, 1.2), (3, 0.3, 2.2)]
    amoc = pd.concat([_amoc(s, "r", even if s % 2 == 0 else odd) for s in range(4)])
    cf = ab.cross_fitted(amoc, target=1.0).iloc[0]
    assert cf["thresholds_chosen"] == "2;3"
    assert cf["mean_delay_penalised_mean"] == pytest.approx((1.2 + 1.2 + 2.0 + 2.0) / 4)
    assert cf["false_alarms_per_cell_year_mean"] == pytest.approx((1.6 * 2 + 0.2 * 2) / 4)


def test_in_sample_mcse_and_paired_differences():
    matched = pd.DataFrame({"family": "main", "city": "c", "seed": np.repeat(range(5), 2),
                            "rule": ["ears_c1", "x"] * 5, "threshold": 1.0,
                            "mean_delay_penalised": [1, 2, 1.5, 2.4, 1.2, 2.3, 0.9, 1.8, 1.4, 2.6],
                            "sensitivity": 1.0, "false_alarms_per_cell_year": 0.5, "ppv": 0.4})
    ins = ab.in_sample(matched).set_index("rule")
    x = np.array([2, 2.4, 2.3, 1.8, 2.6])
    assert ins.loc["x", "mean_delay_penalised_mcse"] == pytest.approx(x.std(ddof=1) / np.sqrt(5))
    pv = ab.paired_vs_reference(matched).iloc[0]
    d = x - np.array([1, 1.5, 1.2, 0.9, 1.4])
    assert pv["diff_mean"] == pytest.approx(d.mean()) and pv["diff_mcse"] == pytest.approx(d.std(ddof=1) / np.sqrt(5))
    need = ab.seeds_needed(ab.in_sample(matched), 0.1).set_index("rule")
    assert need.loc["x", "seeds_needed"] == np.ceil((x.std(ddof=1) / 0.1) ** 2)


def test_transfer_chooses_on_the_training_run_and_scores_the_test_run():
    train = pd.concat([_amoc(s, "r", [(1, 2.0, 0.5), (2, 0.9, 1.0), (3, 0.1, 3.0)]) for s in range(3)])
    test = pd.concat([_amoc(s, "r", [(1, 4.0, 0.7), (2, 1.8, 1.4), (3, 0.3, 3.3)]) for s in range(3)])
    t = ab.transferred(train, test).iloc[0]
    assert t["thresholds_chosen"] == "2" and t["seeds_scored"] == 3
    assert t["false_alarms_per_cell_year_mean"] == pytest.approx(1.8)


def test_rule_that_never_meets_the_target_is_reported_as_missing():
    amoc = pd.concat([_amoc(s, "loud", [(1, 5.0, 0.1), (2, 3.0, 0.2)]) for s in range(4)])
    cf = ab.cross_fitted(amoc, target=1.0).iloc[0]
    assert cf["seeds_scored"] == 0 and np.isnan(cf["mean_delay_penalised_mean"])


def test_paired_against_another_reference_skips_other_families():
    matched = pd.DataFrame({"family": "federated", "city": "c", "seed": np.repeat(range(3), 2),
                            "rule": ["fed_central_z", "fed_secagg_dp"] * 3, "threshold": 0.01,
                            "mean_delay_penalised": [1, 2, 1, 3, 1, 4], "sensitivity": 1.0,
                            "false_alarms_per_cell_year": 0.5, "ppv": 0.4})
    pv = ab.paired_vs_reference(matched, reference={"federated": "fed_central_z"}).iloc[0]
    assert pv["rule"] == "fed_secagg_dp" and pv["diff_mean"] == pytest.approx(2.0)
    assert ab.paired_vs_reference(matched, reference={"main": "ears_c1"}).empty


def test_paired_cross_fitted_scores_both_rules_on_held_out_seeds():
    even = [(1, 3.0, 0.5), (2, 0.8, 1.0), (3, 0.2, 2.0)]
    odd = [(1, 3.0, 0.5), (2, 1.6, 1.2), (3, 0.3, 2.2)]
    x = pd.concat([_amoc(s, "x", even if s % 2 == 0 else odd) for s in range(4)])
    ref = pd.concat([_amoc(s, "ears_c1", [(1, 0.5, 1.0)]) for s in range(4)])
    pv = ab.paired_cross_fitted(pd.concat([x, ref])).iloc[0]
    assert pv["rule"] == "x" and pv["diff_n"] == 4
    assert pv["diff_mean"] == pytest.approx((0.2 + 0.2 + 1.0 + 1.0) / 4)
