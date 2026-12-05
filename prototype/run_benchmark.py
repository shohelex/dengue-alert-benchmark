import argparse
import json
import os
import subprocess
import sys
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import h3
import numpy as np
import pandas as pd

from dengue_alerts import cbs, cellbench, equity, federated, growth, realcheck
from dengue_alerts.data import read_table

STATUSES = ("confirmed", "suspected")
CASE_TYPES = ("patient_self", "patient_staff_assisted", "citizen_self_case", "citizen_household_case")
ALPHAS = (0.5, 0.35, 0.25, 0.2, 0.15, 0.1, 0.07, 0.05, 0.035, 0.025, 0.02, 0.015, 0.01, 7e-3, 5e-3, 3.5e-3, 2.5e-3,
          2e-3, 1.5e-3, 1e-3, 5e-4, 2e-4, 1e-4, 1e-5, 1e-6)


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def git_commit():
    if os.environ.get("DENGUE_ALERTS_GIT_COMMIT"):
        return os.environ["DENGUE_ALERTS_GIT_COMMIT"]
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=Path(__file__).resolve().parent).stdout.strip()
    except OSError:
        return ""


def with_cells(df, res=8):
    df = df.copy()
    df["h3_cell"] = [h3.latlng_to_cell(a, b, res) for a, b in zip(df["lat"], df["lon"])]
    return df


def point_rule_rows(name, base_pts, truth, rng_pts, radius_m, window_days, thresholds, default):
    pts = pd.concat([base_pts, rng_pts], ignore_index=True)
    every = cbs.cbs_alerts(pts, radius_m, window_days, min_cases=1)
    amoc, default_flags = [], None
    for m in thresholds:
        flags = cbs.cell_week_flags(every[every["n_cases"] >= m])
        amoc.append(cellbench.flags_amoc_point(flags, truth, name, m))
        if m == default:
            default_flags = flags
    return amoc, default_flags


MIN_NATURAL_EPIDEMICS = 10


def natural_epidemic_sizes(latent_city):
    y, b = equity.week_bins(latent_city["week_start"])
    truth = equity.cell_year_matrix(latent_city["h3_cell"].to_numpy(), y, b, latent_city["true_new_symptomatic_onsets"])
    sizes = []
    for by_year in truth.values():
        for arr in by_year.values():
            on = realcheck.define_onset(arr, baseline_weeks=16, min_count=5)
            if on is not None:
                sizes.append(float(arr[on:on + 8].sum()))
    return sizes


def natural_outbreak_sizes(latent_city, pooled=None):
    sizes, source = natural_epidemic_sizes(latent_city), "city"
    if len(sizes) < MIN_NATURAL_EPIDEMICS:
        if pooled is None:
            raise ValueError(f"only {len(sizes)} natural epidemics and no pooled sizes")
        sizes, source = pooled, f"pooled over cities (city has {len(sizes)} epidemics)"
    return tuple(int(round(2 * q)) for q in np.percentile(sizes, [25, 50, 75])), source


def run_city(rep, cells, city, rng, n_outbreaks, sizes, epsilon, latent=None, misspec="none", only_federated=False,
             cells_per_outbreak=None, pooled_sizes=None):
    cc = cells[cells["city"] == city]
    pops = dict(zip(cc["h3"], cc["pop"]))
    if cells_per_outbreak:
        n_outbreaks = int(min(n_outbreaks, max(1, len(cc) // cells_per_outbreak)))
    r = with_cells(rep[(rep["city"] == city)])
    log(f"{city}: {len(r):,} case reports, {len(cc)} cells")
    true_by_cell = latent.groupby("h3_cell")["true_new_symptomatic_onsets"].sum() if latent is not None else None
    size_source = "fixed"
    if latent is not None:
        sizes, size_source = natural_outbreak_sizes(latent, pooled_sizes)
        log(f"{city}: true-case outbreak sizes {sizes} ({size_source})")

    amoc_cols = ["rule", "threshold", "false_alarms_per_cell_year", "mean_delay", "mean_delay_penalised", "sensitivity", "ppv"]
    summary = pd.DataFrame(columns=["detector", "size", "n_outbreaks", "sensitivity", "median_delay", "mean_delay",
                                    "false_positive_rate", "false_alarms_per_cell_year", "ppv"])
    amoc, obs = pd.DataFrame(columns=amoc_cols), []
    if not only_federated:
        cw = cellbench.build_cell_weeks(r, cells=list(cc["h3"]))
        truth, obs = cellbench.inject_cell_outbreaks(cw, n_outbreaks, sizes, rng)
        if latent is not None:
            dengue = r[r["true_condition"].eq("dengue")]
            truth = cellbench.thin_outbreaks(truth, cellbench.shrunken_yield(dengue.groupby("h3_cell").size(), true_by_cell), rng)
        truth, p_week, delayed = cellbench.distort_truth(truth, misspec, rng)
        dets = {k: v for k, v in cellbench.CELL_DETECTORS.items() if k != "hmm_nb"}
        sweeps = dict(cellbench.THRESHOLD_SWEEPS)
        sweeps["rt_growth"] = (growth.rt_score, np.array([0.5, 0.7, 0.8, 0.9, 0.95, 0.99, 0.999, 0.9999]))
        summary, amoc = cellbench.evaluate(dets, truth, pops, sweeps, outbreaks=obs)
        log(f"{city}: cell detectors done")

        weeks = np.sort(truth["week"].unique())
        season_start = pd.Timestamp(weeks[-52]) - pd.Timedelta(days=14)
        base_pts = r.loc[r["submitted_at"] >= season_start, ["lat", "lon", "submitted_at", "case_status"]]
        if misspec != "none":
            base_pts = cellbench.distort_points(base_pts, p_week, delayed, rng)
        inj_pts = cbs.points_from_cell_weeks(truth, rng)
        rows = []
        sweep = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50]
        for name, radius, ths, default in (("iedcr_500m_14d", 500.0, sweep, 3),
                                           ("nea_150m_14d", 150.0, sweep, 2)):
            a, flags = point_rule_rows(name, base_pts, truth, inj_pts, radius, 14, ths, default)
            rows += a
            summary = pd.concat([summary, cellbench.evaluate_flags(flags, truth, name=name, outbreaks=obs)])
        amoc = pd.concat([amoc, pd.DataFrame(rows)], ignore_index=True)
        log(f"{city}: point rules done")

    rf = r[r["stream"] == "facility"].copy()
    rf["week"] = cellbench._week_start(rf["submitted_at"]).to_numpy()
    cwf = cellbench.build_cell_weeks(rf, cells=list(cc["h3"]))
    truthf, obsf = cellbench.inject_cell_outbreaks(cwf, n_outbreaks, sizes, rng)
    if latent is not None:
        fac_dengue = rf[rf["true_condition"].eq("dengue")]
        truthf = cellbench.thin_outbreaks(truthf, cellbench.shrunken_yield(fac_dengue.groupby("h3_cell").size(), true_by_cell), rng)
    units = sorted(truthf["h3_cell"].unique())
    fweeks = np.sort(truthf["week"].unique())
    counts, sites, _, _ = federated.site_unit_week_array(rf, site_col="facility_id", units=units, weeks=fweeks)
    extra = truthf["outbreak_cases"].to_numpy().reshape(len(units), len(fweeks))
    extra_sites = federated.allocate_cases_to_sites(extra, counts, rng)
    if misspec != "none":
        p_f, delayed_f = cellbench.reporting_profile((counts + extra_sites).sum(axis=(0, 1)), misspec)
        counts = cellbench.distort_counts(counts, p_f, delayed_f, rng)
        extra_sites = cellbench.distort_counts(extra_sites, p_f, delayed_f, rng)
        truthf = truthf.assign(outbreak_cases=extra_sites.sum(axis=0).ravel())
    counts = counts + extra_sites
    pv = federated.surveillance_pvalues(counts, epsilon=epsilon, rng=rng)
    fed_rows = []
    for alpha in ALPHAS:
        for mode, f in federated.flags_from_pvalues(pv, units, fweeks, alpha=alpha).items():
            fed_rows.append(cellbench.flags_amoc_point(f, truthf, f"fed_{mode}", alpha))
    fed_amoc = pd.DataFrame(fed_rows)
    log(f"{city}: federated done ({len(sites)} centres)")

    allrow = summary[summary["size"] == "all"]
    default_pts = pd.DataFrame({"rule": allrow["detector"].astype(str) + "@default", "threshold": np.nan,
                                "false_alarms_per_cell_year": allrow["false_alarms_per_cell_year"],
                                "mean_delay": allrow["mean_delay"], "mean_delay_penalised": np.nan,
                                "sensitivity": allrow["sensitivity"], "ppv": allrow["ppv"]})
    matched = cellbench.at_matched_false_alarms(amoc, 1.0) if len(amoc) else pd.DataFrame(columns=["rule"])
    matched_fed = cellbench.at_matched_false_alarms(fed_amoc, 1.0)
    meta = {"city": city, "cells": int(len(cc)), "case_reports": int(len(r)), "facility_reports": int(len(rf)),
            "centres": int(len(sites)), "outbreak_sizes": [int(s) for s in sizes], "outbreaks_injected": n_outbreaks, "outbreak_size_source": size_source, "outbreaks_all_streams": int(len(obs)),
            "outbreaks_facility_stream": int(len(obsf))}
    return summary, pd.concat([amoc, default_pts], ignore_index=True), matched, fed_amoc, matched_fed, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--cities", nargs="+", default=["dhaka_north"])
    ap.add_argument("--outbreaks", type=int, default=40, help="outbreaks per city and stream (at most)")
    ap.add_argument("--cells-per-outbreak", type=int, default=None,
                    help="inject min(--outbreaks, cells // this) outbreaks per city (final runs: 5)")
    ap.add_argument("--sizes", type=int, nargs="+", default=[10, 25, 50])
    ap.add_argument("--epsilon", type=float, default=1.0, help="per-count epsilon of the DP federated modes")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--thin", action="store_true",
                    help="outbreak sizes in true cases from natural epidemics, thinned by each cell's reporting yield")
    ap.add_argument("--misspec", choices=cellbench.MISSPEC, default="none", help="misspecified-reporting scenario")
    ap.add_argument("--only-federated", action="store_true", help="skip cell detectors and point rules")
    ap.add_argument("--status", default="pilot: not the paper's results", help="recorded in the manifest")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = None
    rep = read_table(a.run_dir, "reports", ["report_id", "city", "stream", "reporter_type", "facility_id",
                                            "case_status", "submitted_at", "lat", "lon"])
    rep = rep[rep["case_status"].isin(STATUSES) & rep["reporter_type"].isin(CASE_TYPES)]
    latent = None
    if a.thin:
        rep = rep.merge(read_table(a.run_dir, "ground_truth", ["report_id", "true_condition"]), on="report_id", how="left")
        latent = read_table(a.run_dir, "latent_cell_week", ["city", "h3_cell", "week_start", "true_new_symptomatic_onsets"])
    cells = pd.read_csv(Path(a.run_dir) / "cells.csv")
    metas = []
    pooled = None
    if latent is not None:
        pooled = [s for _, g in latent.groupby("city") for s in natural_epidemic_sizes(g)]
    for city in a.cities:
        lat_city = latent[latent["city"] == city] if latent is not None else None
        rng = np.random.default_rng([a.seed, zlib.crc32(city.encode())])
        summary, amoc, matched, fed_amoc, matched_fed, meta = run_city(rep, cells, city, rng, a.outbreaks,
                                                                       tuple(a.sizes), a.epsilon, lat_city,
                                                                       a.misspec, a.only_federated,
                                                                       a.cells_per_outbreak, pooled)
        d = out / city
        d.mkdir(exist_ok=True)
        summary.to_csv(d / "defaults.csv", index=False)
        amoc.to_csv(d / "amoc.csv", index=False)
        matched.to_csv(d / "matched_1fa_per_52_cell_weeks.csv", index=False)
        fed_amoc.to_csv(d / "federated_amoc.csv", index=False)
        matched_fed.to_csv(d / "federated_matched_1fa_per_52_cell_weeks.csv", index=False)
        metas.append(meta)
    manifest = {"status": a.status, "run_dir": a.run_dir, "random_streams": "numpy default_rng([seed, crc32(city)])",
                "seed": a.seed, "outbreaks_per_city": a.outbreaks, "cells_per_outbreak": a.cells_per_outbreak, "thinned_by_reporting_yield": a.thin,
                "sizes": "from natural epidemics, per city" if a.thin else a.sizes, "epsilon_dp": a.epsilon,
                "misspec": a.misspec, "only_federated": a.only_federated,
                "matched_target": "1 false alarm per 52 cell-weeks", "git_commit": git_commit(),
                "created": time.strftime("%Y-%m-%d %H:%M:%S"), "cities": metas}
    name = "manifest.json" if len(a.cities) > 1 else f"manifest_{a.cities[0]}.json"
    (out / name).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"wrote {out}")


if __name__ == "__main__":
    main()
