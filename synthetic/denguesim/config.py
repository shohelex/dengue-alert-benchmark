import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SYNTH_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = SYNTH_DIR.parent
RAW_DIR = Path(os.environ.get("DENGUESIM_RAW_DIR", REPO_DIR / "data" / "raw"))
OUT_ROOT = Path(os.environ.get("DENGUESIM_OUT_DIR", REPO_DIR / "data" / "synthetic"))


def _load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Params:

    def __init__(self, tree):
        self.tree = tree

    def __call__(self, dotted):
        node = self.tree
        for part in dotted.split("."):
            node = node[part]
        return node["value"] if isinstance(node, dict) and "value" in node else node

    def override(self, dotted, value):
        node = self.tree
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                raise KeyError(f"param_overrides: unknown parameter {dotted!r}")
            node = node[part]
        if not isinstance(node, dict) or "value" not in node:
            raise KeyError(f"param_overrides: {dotted!r} is not a parameter entry")
        node["source"] = f"overridden in the run configuration (table value {node['value']!r}); {node.get('source', '')}"
        node["value"] = value

    def flat_table(self):
        rows = []
        for section, entries in self.tree.items():
            for key, entry in entries.items():
                rows.append({
                    "section": section,
                    "parameter": key,
                    "value": entry.get("value"),
                    "source": entry.get("source", ""),
                    "note": entry.get("note", ""),
                })
        return rows


@dataclass
class RunConfig:
    run_name: str
    seed: int
    years: list
    cities: list
    calibration_iterations: int
    output_csv: bool
    param_overrides: dict = field(default_factory=dict)


def load_all(run_config_path):
    params = Params(_load(SYNTH_DIR / "params" / "parameters.yaml"))
    cities = _load(SYNTH_DIR / "configs" / "cities.yaml")
    run = RunConfig(**_load(run_config_path))
    for dotted, value in run.param_overrides.items():
        params.override(dotted, value)
    return params, cities, run
