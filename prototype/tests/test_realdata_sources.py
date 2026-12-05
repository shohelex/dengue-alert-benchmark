import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import cbs, realdata

EPIST = realdata.DENGUE_DIR / "epist_shield_district_daily.csv.gz"
RECIFE = realdata.DENGUE_DIR / "recife_dengue_2013_2025.csv.gz"


@pytest.fixture(scope="module")
def daily():
    if not EPIST.exists():
        pytest.skip("run data/scripts/dengue_epist_shield.py first")
    return realdata.epist_district_daily()


@pytest.fixture(scope="module")
def recife():
    if not RECIFE.exists():
        pytest.skip("run data/scripts/dengue_recife.py first")
    return realdata.recife_notifications()


def test_epist_panel_shape_and_reconstructed_totals(daily):
    assert daily["unit"].nunique() == 65 and daily["date"].nunique() == 2507
    by_year = daily.groupby(daily["date"].dt.year)["new_admissions"].sum()
    assert by_year[2023] == 321146 and by_year[2022] == 62084
    assert daily.loc[daily["status"] != "observed", "new_admissions"].isna().all()


def test_epist_weeks_with_gaps_are_not_complete(daily):
    w = realdata.epist_weekly(daily, units=["DhakaCity"])
    assert w["complete"].any() and not w["complete"].all()
    assert (w.loc[w["complete"], "observed_days"] == 7).all()
    late = daily[(daily["date"] >= "2024-07-01") & (daily["date"] < "2025-01-01")]
    assert late["status"].eq("censored").mean() > 0.6
    nov = w[(w["week"] >= "2024-11-03") & (w["week"] < "2024-11-24")]
    assert len(nov) == 3 and not nov["complete"].any()


def test_recife_classes_and_positions(recife):
    assert len(recife) == 110640
    counts = recife["case_status"].value_counts()
    assert counts["confirmed"] == 60472 + 406 + 40 + 2008 + 24 + 1 and counts["discarded"] == 41518
    assert recife["lab_confirmed"].sum() <= 10650
    pos = recife.dropna(subset=["lat", "lon"])
    assert len(pos) / len(recife) > 0.95
    assert pos["lat"].between(-8.16, -7.92).all() and pos["lon"].between(-35.03, -34.85).all()


def test_point_rules_run_on_real_recife_notifications(recife):
    season = recife[(recife["submitted_at"] >= "2024-01-01") & (recife["submitted_at"] < "2024-07-01")]
    season = season.dropna(subset=["lat", "lon"])
    iedcr = cbs.cbs_alerts(season)
    nea = cbs.cbs_alerts(season, radius_m=150.0, min_cases=2)
    assert len(iedcr) > 0 and len(nea) > 0
    _, clusters = cbs.cbs_clusters(iedcr)
    assert 0 < len(clusters) <= len(iedcr)
    assert np.isin(iedcr["row"], season.index).all()
