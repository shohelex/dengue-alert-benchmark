import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import yaml

from denguesim.config import load_all

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def test_runs_without_overrides_keep_the_table():
    params, _, run = load_all(CONFIGS / "large.yaml")
    assert run.param_overrides == {}
    assert params("reporting.citizen_effort_ses_coefficient") == 0.6
    assert params("reporting.smartphone_ses_log_odds_ratio") == 0.5


@pytest.mark.parametrize("label, factor", [("x0", 0.0), ("x0.5", 0.5), ("x2", 2.0)])
def test_gradient_runs_scale_both_gradients_and_nothing_else(label, factor):
    base, _, base_run = load_all(CONFIGS / "large.yaml")
    params, _, run = load_all(CONFIGS / f"large_gradient_{label}.yaml")
    assert run.run_name == f"large_gradient_{label}"
    assert (run.seed, run.years, run.cities, run.calibration_iterations) == \
        (base_run.seed, base_run.years, base_run.cities, base_run.calibration_iterations)
    assert params("reporting.citizen_effort_ses_coefficient") == pytest.approx(0.6 * factor)
    assert params("reporting.smartphone_ses_log_odds_ratio") == pytest.approx(0.5 * factor)
    changed = {(a["section"], a["parameter"]) for a, b in zip(base.flat_table(), params.flat_table()) if a["value"] != b["value"]}
    expected = {("reporting", "citizen_effort_ses_coefficient"), ("reporting", "smartphone_ses_log_odds_ratio")}
    assert changed == (expected if factor != 1 else set())
    row = [r for r in params.flat_table() if r["parameter"] == "citizen_effort_ses_coefficient"][0]
    assert "overridden" in row["source"] and "0.6" in row["source"]


def test_unknown_override_is_refused(tmp_path):
    cfg = yaml.safe_load((CONFIGS / "smoke.yaml").read_text(encoding="utf-8"))
    cfg["param_overrides"] = {"reporting.no_such_parameter": 1.0}
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(KeyError):
        load_all(path)
