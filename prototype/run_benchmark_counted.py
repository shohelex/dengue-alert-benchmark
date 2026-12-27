import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_benchmark
from dengue_alerts import cellbench

CALLS = []
_original_score = cellbench._score
KEYS = ("false_alarms_per_cell_year", "ppv", "sensitivity", "mean_delay_penalised")


def _counting_score(alert, ob, starts, durations):
    s = _original_score(alert, ob, starts, durations)
    a = np.asarray(alert, bool)
    non = np.asarray(ob) < 0
    CALLS.append({**{k: s[k] for k in KEYS}, "alerts": int(a.sum()), "alerts_outside_outbreaks": int((a & non).sum()),
                  "cell_weeks": int(a.size), "cell_weeks_outside_outbreaks": int(non.sum()), "cells": int(a.shape[0])})
    return s


def _same(x, y):
    if pd.isna(x) and pd.isna(y):
        return True
    if pd.isna(x) or pd.isna(y):
        return False
    return bool(np.isclose(float(x), float(y), rtol=1e-12, atol=1e-12))


def match_rows(rows, calls, start=0):
    out, j = [], start
    for r in rows.itertuples(index=False):
        while j < len(calls) and not all(_same(getattr(r, k), calls[j][k]) for k in KEYS):
            j += 1
        if j == len(calls):
            raise SystemExit(f"no _score call matches the row {r.rule} at {r.threshold}")
        out.append({"rule": r.rule, "threshold": r.threshold, **calls[j]})
        j += 1
    return out, j


def main():
    cellbench._score = _counting_score
    run_benchmark.main()
    argv = sys.argv[1:]
    out_dir = Path(argv[1]).expanduser()
    city = argv[argv.index("--cities") + 1]
    if len(argv) > argv.index("--cities") + 2 and not argv[argv.index("--cities") + 2].startswith("--"):
        raise SystemExit("run one city per call")
    d = out_dir / city
    rows = []
    amoc_path = d / "amoc.csv"
    j = 0
    if amoc_path.exists():
        amoc = pd.read_csv(amoc_path)
        amoc = amoc[~amoc["rule"].astype(str).str.endswith("@default")]
        main_rows, j = match_rows(amoc, CALLS)
        rows += [{**r, "stream": "all"} for r in main_rows]
    fed = pd.read_csv(d / "federated_amoc.csv")
    fed_rows, _ = match_rows(fed, CALLS, j)
    rows += [{**r, "stream": "facility"} for r in fed_rows]
    res = pd.DataFrame(rows)
    fa = 52.0 * res["alerts_outside_outbreaks"] / res["cell_weeks_outside_outbreaks"]
    ppv = (res["alerts"] - res["alerts_outside_outbreaks"]) / res["alerts"].where(res["alerts"] > 0)
    assert np.allclose(fa, res["false_alarms_per_cell_year"], rtol=1e-9, atol=1e-12)
    assert np.allclose(ppv.fillna(-1), res["ppv"].fillna(-1), rtol=1e-9, atol=1e-12)
    res.to_csv(d / "alert_counts.csv", index=False)
    print(f"alert counts: {len(res)} rows matched ({len(CALLS)} scoring calls)", flush=True)


if __name__ == "__main__":
    main()
