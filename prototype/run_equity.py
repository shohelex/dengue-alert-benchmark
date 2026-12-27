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

from dengue_alerts import alerts, cbs, cellbench, equity, growth
from dengue_alerts.data import read_table

CASE_TYPES = ("patient_self", "patient_staff_assisted", "citizen_self_case", "citizen_household_case")
DETECTORS = {
    "ears_c1": alerts.DETECTORS["ears_c1"],
    "ears_c1_k5": lambda y, h, pop: alerts._ears(y, 0, 5.0) > 5.0,
    "rt_growth_q99": lambda y, h, pop: growth.rt_detector(y, h, pop, q=0.99),
    "fixed_count_10": alerts.DETECTORS["fixed_count_10"],
}


RT_GRID = np.r_[np.arange(0.50, 0.951, 0.05), 0.975, 0.99, 0.995, 0.999, 0.9995, 0.9999]
MATCH_SCORERS = {
    "ears_c1": (cellbench.ears_c1_score, np.arange(0.5, 20.01, 0.25), True),
    "rt_growth": (growth.rt_score, RT_GRID, False),
    "fixed_count_7d": (cellbench.window_7d_score, np.arange(1, 51), False),
}
IEDCR_GRID = np.arange(2, 51)


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def run_city(city, rep, latent, onset_kw=None, match=None):
    lat = latent[latent["city"] == city]
    r = rep[rep["city"] == city].dropna(subset=["lat", "lon", "submitted_at"]).copy()
    r["h3_cell"] = [h3.latlng_to_cell(a, b, 8) for a, b in zip(r["lat"], r["lon"])]
    cells = set(lat["h3_cell"])
    r = r[r["h3_cell"].isin(cells)]
    tertile = equity.ses_tertiles(lat.drop_duplicates("h3_cell").set_index("h3_cell")["ses_index"])
    ly, lb = equity.week_bins(lat["week_start"])
    truth = equity.cell_year_matrix(lat["h3_cell"].to_numpy(), ly, lb, lat["true_new_symptomatic_onsets"])
    ry, rb = equity.week_bins(r["submitted_at"])
    reports = equity.cell_year_matrix(r["h3_cell"].to_numpy(), ry, rb)
    pairs = cbs.cbs_alerts(r, radius_m=500.0, window_days=14, min_cases=int(IEDCR_GRID[0]) if match else 3)
    a = pairs[pairs["n_cases"] >= 3]
    a_cells = np.array([h3.latlng_to_cell(x, y, 8) for x, y in zip(a["lat"], a["lon"])], dtype=object)
    ay, ab = equity.week_bins(a["time"])
    hit = equity.cell_year_matrix(a_cells, ay, ab)
    flags = {"iedcr_500m_14d": {c: {y: v > 0 for y, v in by.items()} for c, by in hit.items()}}
    detail = equity.audit(truth, reports, tertile, DETECTORS, flags, onset_kw=onset_kw).assign(city=city)
    log(f"{city}: {len(cells)} cells, {detail.drop_duplicates(['cell', 'year'])['epidemic'].sum()} cell-year epidemics")
    if not match:
        return detail, None, None
    p_cells = np.array([h3.latlng_to_cell(x, y, 8) for x, y in zip(pairs["lat"], pairs["lon"])], dtype=object)
    py, pb = equity.week_bins(pairs["time"])
    size = equity.cell_year_max(p_cells, py, pb, pairs["n_cases"])
    m_detail, chosen = equity.audit_matched(truth, reports, tertile, MATCH_SCORERS, target=match, onset_kw=onset_kw,
                                            point_scores={"iedcr_500m_14d": (size, IEDCR_GRID, False)})
    log(f"{city}: matched thresholds " + ", ".join(
        f"{c.rule}={c.threshold:g} ({c.pre_onset_false_alarms_per_cell_year:.2f})" for c in chosen.itertuples()))
    return detail, m_detail.assign(city=city), chosen.assign(city=city)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--cities", nargs="+", default=["dhaka_north", "dhaka_south", "gazipur", "narayanganj", "chattogram", "cumilla", "khulna", "rajshahi", "sylhet", "barishal", "rangpur", "mymensingh"])
    ap.add_argument("--onset", choices=["threshold", "changepoint"], default="threshold")
    ap.add_argument("--status", default="pilot: endogenous outbreaks from one generator run")
    ap.add_argument("--match-false-alarms", type=float, default=None, metavar="R",
                    help="also audit the rules at R false alarms before onset per cell-year, tuned in each city")
    a = ap.parse_args()
    onset_kw = {"baseline_weeks": 16, "min_count": 5, "method": a.onset}
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rep = read_table(a.run_dir, "reports", ["city", "reporter_type", "case_status", "submitted_at", "lat", "lon"])
    rep = rep[rep["case_status"].isin(("confirmed", "suspected")) & rep["reporter_type"].isin(CASE_TYPES)]
    latent = read_table(a.run_dir, "latent_cell_week", ["city", "h3_cell", "week_start", "ses_index",
                                                        "true_new_symptomatic_onsets"])
    results = [run_city(c, rep, latent, onset_kw, a.match_false_alarms) for c in a.cities]
    detail = pd.concat([r[0] for r in results], ignore_index=True)
    detail.to_csv(out / "detail.csv.gz", index=False)
    table, gaps = equity.summarise(detail)
    table.to_csv(out / "by_ses_tertile.csv", index=False)
    gaps.to_csv(out / "gap_low_minus_high.csv", index=False)
    if a.match_false_alarms:
        (out / "matched").mkdir(exist_ok=True)
        m_detail = pd.concat([r[1] for r in results], ignore_index=True)
        m_detail.to_csv(out / "matched" / "detail.csv.gz", index=False)
        m_table, m_gaps = equity.summarise(m_detail)
        m_table.to_csv(out / "matched" / "by_ses_tertile.csv", index=False)
        m_gaps.to_csv(out / "matched" / "gap_low_minus_high.csv", index=False)
        pd.concat([r[2] for r in results], ignore_index=True).to_csv(out / "matched" / "thresholds.csv", index=False)
    commit = os.environ.get("DENGUE_ALERTS_GIT_COMMIT") or subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parent).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({
        "status": a.status, "run_dir": str(a.run_dir), "cities": a.cities,
        "onset_rule": f"realcheck.define_onset, method {a.onset}, on true symptomatic onsets per cell-year (baseline 16 weeks, min 5)",
        "gap_errors": "gap_se independent; gap_se_cell, gap_se_year, gap_se_cell_year clustered (equity.clustered_gap_se)",
        **({"matched": f"post hoc: rules at the grid threshold closest to {a.match_false_alarms:g} false alarms before onset "
                       "per cell-year, chosen in each city (see the module docstring for the grids)"}
           if a.match_false_alarms else {}),
        "git_commit": commit, "created": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=2), encoding="utf-8")
    log(f"wrote {out}")


if __name__ == "__main__":
    main()
