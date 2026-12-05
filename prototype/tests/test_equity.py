import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import equity


def test_week_bins_match_the_latent_table():
    y, b = equity.week_bins(["2023-01-01", "2023-01-07", "2023-01-08", "2023-12-31"])
    assert y.tolist() == [2023] * 4 and b.tolist() == [0, 0, 1, 52]


def test_matrix_sums_and_drops_the_short_bin():
    m = equity.cell_year_matrix(["a", "a", "a"], [2023, 2023, 2023], [3, 3, 52], [2.0, 5.0, 9.0])
    assert m["a"][2023][3] == 7.0 and m["a"][2023].sum() == 7.0


def test_tertiles_split_evenly():
    t = equity.ses_tertiles({f"c{i}": float(i) for i in range(9)})
    assert t.value_counts().to_dict() == {"low": 3, "middle": 3, "high": 3}
    assert t["c0"] == "low" and t["c8"] == "high"


def _truth():
    return np.r_[np.full(20, 1.0), np.full(10, 30.0), np.full(22, 1.0)]


def test_audit_finds_the_gap_when_poor_cells_report_less():
    truth = {"poor": {2023: _truth()}, "rich": {2023: _truth()}}
    reports = {"poor": {2023: _truth() * 0.05}, "rich": {2023: _truth()}}
    tert = {"poor": "low", "rich": "high"}
    det = {"ten": lambda y, h, pop: y >= 10}
    d = equity.audit(truth, reports, tert, det)
    assert d["onset_week"].tolist() == [20, 20]
    table, gaps = equity.summarise(d)
    g = gaps.iloc[0]
    assert g["detected_low"] == 0.0 and g["detected_high"] == 1.0 and g["gap_low_minus_high"] == -1.0
    t = table.set_index("ses")
    assert t.loc["low", "reports_per_true_case"] == pytest.approx(0.05)


def test_rules_with_point_flags_and_cells_without_reports():
    truth = {"c": {2023: _truth()}}
    arr = np.zeros(52, bool)
    arr[18] = True
    d = equity.audit(truth, {}, {"c": "low"}, {}, flags={"p": {"c": {2023: arr}}, "q": {}})
    r = d.set_index("rule")
    assert r.loc["p", "lag"] == -2 and r.loc["p", "detected_by_onset"]
    assert not r.loc["q", "detected"]
    assert d["reports"].sum() == 0


def test_clustered_gap_se_widens_when_the_gap_swings_by_year():
    rows = []
    for i, year in enumerate(range(2019, 2027)):
        swing = i % 2 == 0
        for c in range(20):
            low = c < 10
            rows.append({"cell": f"c{c}", "year": year, "ses": "low" if low else "high", "detected": low == swing})
    ep = pd.DataFrame(rows)
    se = equity.clustered_gap_se(ep)
    indep = np.sqrt(0.25 / 80 + 0.25 / 80)
    assert se["year_clusters"] == 8
    assert se["gap_se_year"] > 3 * indep
    assert se["gap_se_cell"] == pytest.approx(0.0, abs=1e-12)
    assert se["gap_se_cell_year"] == pytest.approx(np.sqrt(0.125 - 160 * (0.5 / 80) ** 2))


def test_summarise_reports_clustered_errors():
    detail = pd.DataFrame({"rule": "r", "cell": np.repeat([f"c{i}" for i in range(6)], 2),
                           "year": [2020, 2021] * 6, "ses": np.repeat(["low", "low", "middle", "middle", "high", "high"], 2),
                           "epidemic": True, "detected": [1, 0, 1, 1, 0, 1, 1, 0, 0, 0, 1, 0], "detected_by_onset": False,
                           "lag": 1.0, "pre_onset_alarms": 0, "pre_onset_weeks": 10, "reports": 5.0, "true_onsets": 9.0})
    _, gaps = equity.summarise(detail)
    g = gaps.iloc[0]
    assert g["gap_low_minus_high"] == pytest.approx(0.75 - 0.25)
    assert {"gap_se_cell", "gap_se_year", "gap_se_cell_year"} <= set(gaps.columns)
