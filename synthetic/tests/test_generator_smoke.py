import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

SYNTH = Path(__file__).resolve().parents[1]
OBSERVED_FORBIDDEN = {"true_condition", "true_severity", "is_fake", "sybil_campaign", "true_infection_lat",
                      "person_id", "true_home_lat"}


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("synth")
    env = dict(os.environ, DENGUESIM_OUT_DIR=str(out))
    subprocess.run([sys.executable, "-I", str(SYNTH / "run.py"), str(SYNTH / "configs" / "smoke.yaml")],
                   check=True, env=env, capture_output=True)
    return out / "smoke"


def test_tables_exist(run_dir):
    for name in ("reports", "ground_truth", "diary", "official_daily", "latent_cell_week"):
        assert (run_dir / f"{name}.parquet").exists(), name
    assert (run_dir / "run_manifest.json").exists()


def test_reports_and_truth_align(run_dir):
    rep = pd.read_parquet(run_dir / "reports.parquet")
    truth = pd.read_parquet(run_dir / "ground_truth.parquet")
    assert len(rep) > 100
    assert rep["report_id"].is_unique
    assert set(rep["report_id"]) == set(truth["report_id"])
    assert not (OBSERVED_FORBIDDEN & set(rep.columns))


def test_values_are_plausible(run_dir):
    rep = pd.read_parquet(run_dir / "reports.parquet")
    assert rep["lat"].between(20.5, 26.7).all() and rep["lon"].between(88.0, 92.7).all()
    assert set(rep["case_status"].dropna()) <= {"suspected", "confirmed", "discarded"} | {None}
    assert (rep["account_created_at"] <= rep["submitted_at"]).all()
    off = pd.read_parquet(run_dir / "official_daily.parquet")
    assert off["admissions_reported"].sum() > 0


def test_equity_fields_are_written(run_dir):
    latent = pd.read_parquet(run_dir / "latent_cell_week.parquet")
    assert "ses_index" in latent and latent["ses_index"].notna().all()
    rep = pd.read_parquet(run_dir / "reports.parquet")
    truth = pd.read_parquet(run_dir / "ground_truth.parquet")
    patients = rep[["report_id", "sex", "reporter_type"]].merge(truth[["report_id", "has_smartphone"]])
    patients = patients[patients["reporter_type"].str.startswith("patient")]
    assert patients["has_smartphone"].astype(bool).groupby(patients["sex"]).mean().loc["F"] < \
        patients["has_smartphone"].astype(bool).groupby(patients["sex"]).mean().loc["M"]
    assert patients.loc[patients["reporter_type"] == "patient_self", "has_smartphone"].astype(bool).all()


def test_diary_links_to_reports(run_dir):
    rep = pd.read_parquet(run_dir / "reports.parquet")
    diary = pd.read_parquet(run_dir / "diary.parquet")
    assert set(diary["report_id"]) <= set(rep["report_id"])
    assert diary["diary_day"].between(1, 7).all()
