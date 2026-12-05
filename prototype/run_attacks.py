import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import h3
import numpy as np
import pandas as pd

from dengue_alerts import attacks, privacy_accounting as pa
from dengue_alerts.data import read_table

EPS_GEO = (0.002, 0.005, 0.01, 0.02, 0.05)
N_REPORTS = (1, 3, 7)
EPS_COUNT = (0.1, 0.5, 1.0, 1.5, 3.0, 5.0)
K = (1, 5, 10)
CASE_TYPES = ("patient_self", "patient_staff_assisted", "citizen_self_case", "citizen_household_case")


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--cities", nargs="+", default=["dhaka_north", "dhaka_south", "chattogram"])
    ap.add_argument("--people", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=4001)
    ap.add_argument("--status", default="pilot on one generator run")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    rep = read_table(a.run_dir, "reports", ["report_id", "city", "reporter_type", "case_status", "submitted_at", "lat", "lon"])
    rep = rep[rep["case_status"].isin(("confirmed", "suspected")) & rep["reporter_type"].isin(CASE_TYPES)]
    truth = read_table(a.run_dir, "ground_truth", ["report_id", "person_id", "true_home_lat", "true_home_lon", "is_fake"])
    j = rep.merge(truth, on="report_id")
    cells = pd.read_csv(Path(a.run_dir) / "cells.csv")

    rows = []
    for city in a.cities:
        places = attacks.candidate_places(cells[cells["city"] == city])
        people = j[(j["city"] == city) & j["true_home_lat"].notna()].drop_duplicates("person_id")
        people = people.sample(min(a.people, len(people)), random_state=a.seed)
        lat, lon = people["true_home_lat"].to_numpy(), people["true_home_lon"].to_numpy()
        base = attacks.prior_only_hit(lat, lon, places)
        for eps in EPS_GEO:
            for n in N_REPORTS:
                for stable in (False, True):
                    if stable and n == 1:
                        continue
                    r = attacks.home_inference(lat, lon, places, eps, n, rng, stable_noise=stable)
                    rows.append({"city": city, "epsilon_per_m": eps, "mean_displacement_m": 2 / eps, "reports": n,
                                 "noise": "stable" if stable else "independent", "people": len(lat),
                                 "population_map_only_hit": base, **r})
        log(f"{city}: home inference done")
    pd.DataFrame(rows).to_csv(out / "home_inference.csv", index=False)

    wk = rep[rep["city"].isin(a.cities) & (rep["submitted_at"].dt.year == 2025)].copy()
    wk["cell"] = [h3.latlng_to_cell(x, y, 8) for x, y in zip(wk["lat"], wk["lon"])]
    counts = wk.groupby(["cell", wk["submitted_at"].dt.isocalendar().week]).size().to_numpy()
    mem = []
    for e in EPS_COUNT:
        for k in K:
            s_e, s_d = pa.season_budget(e, 2, k)
            big = counts[counts >= k]
            mem.append({"epsilon_per_count": e, "k": k, "season_budget_m2": s_e, "season_delta_m2": s_d,
                        "attack_auc": attacks.membership_auc(counts, e, k, rng),
                        "attack_auc_published_size_cells": attacks.membership_auc(big, e, k, rng),
                        "share_cells_published_size": float((counts >= k).mean())})
    pd.DataFrame(mem).to_csv(out / "membership.csv", index=False)
    log(f"membership done on {len(counts):,} non-zero cell-weeks")

    real = j[j["person_id"].astype(str) != ""].copy()
    n = real.groupby(["person_id", real["submitted_at"].dt.year]).size()
    cap = [{"cap_per_season": m, "reports_dropped_share": float((n - n.clip(upper=m)).sum() / n.sum())} for m in (1, 2, 3)]
    pd.DataFrame(cap).to_csv(out / "cap_cost.csv", index=False)

    commit = os.environ.get("DENGUE_ALERTS_GIT_COMMIT") or subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parent).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({
        "status": a.status, "run_dir": str(a.run_dir), "seed": a.seed, "people_per_city": a.people,
        "note": "homes are simulated, population grids and cell counts come from the generator's run",
        "git_commit": commit, "created": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=2), encoding="utf-8")
    log(f"wrote {out}")


if __name__ == "__main__":
    main()
