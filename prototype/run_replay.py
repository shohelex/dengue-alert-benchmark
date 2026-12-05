import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from dengue_alerts import realdata, replay

PARTICIPATION = (0.01, 0.02, 0.05, 0.10, 0.25, 0.50, 1.00)
SCENARIOS = {"prompt_1_3d": (1, 3), "slow_3_7d": (3, 7), "as_notified": None}
SEASONS = list(range(2013, 2025))


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def level_keys(onset, level, n_zones):
    return {k for k in onset if (k[0] == n_zones) == (level == "city")}


def stream_at_level(z, onset, keys):
    return replay.score_stream({k: z[k] for k in keys}, {k: onset[k] for k in keys})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--replicates", type=int, default=200)
    ap.add_argument("--zones", type=int, default=6)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--target-fa", type=float, default=1.0)
    ap.add_argument("--status", default="replay of real notifications; simulated participation; not a field trial")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)

    cases = replay.prepare_cases(realdata.recife_notifications(), a.zones)
    n_weeks = int(cases["notified_day"].max() // 7 + 60)
    nz = a.zones
    starts = replay.season_starts(SEASONS)
    truth = replay.weekly_counts(cases.loc[cases["dengue"], "onset_day"], cases.loc[cases["dengue"], "zone"], nz, n_weeks)
    onset = replay.onsets(truth, starts)
    hosp = cases[cases["hospital_day"].notna()]
    comparators = {"hospital": replay.weekly_counts(hosp["hospital_day"].astype(int), hosp["zone"], nz, n_weeks),
                   "notified": replay.weekly_counts(cases["notified_day"], cases["zone"], nz, n_weeks)}
    log(f"{len(cases):,} notifications, {len(hosp):,} hospitalised with dates, "
        f"{sum(v is not None for k, v in onset.items() if k[0] == nz)} city epidemics, "
        f"{sum(v is not None for k, v in onset.items() if k[0] < nz)} zone epidemics")

    comp = {}
    comp_rows = []
    for name, counts in comparators.items():
        z = replay.z_scores(counts, starts)
        for level in ("city", "zones"):
            keys = level_keys(onset, level, nz)
            lags, fa = stream_at_level(z, onset, keys)
            k = replay.matched_k(fa, a.target_fa)
            comp[(name, level)] = lags[k]
            vals = np.array(list(lags[k].values()))
            comp_rows.append({"comparator": name, "level": level, "k": k, "false_alarms_per_unit_year": fa[k],
                              "epidemics": vals.size, "mean_lag_weeks": vals.mean(),
                              "detected_share": float((vals <= replay.LATE).mean())})
    pd.DataFrame(comp_rows).to_csv(out / "comparators.csv", index=False)

    rows, detail = [], []
    for scen, delay in SCENARIOS.items():
        for p in PARTICIPATION:
            acc = {lv: {"lags": {}, "fa": {}} for lv in ("city", "zones")}
            for _ in range(a.replicates):
                days, zones = replay.community_days(cases, p, delay, rng)
                z = replay.z_scores(replay.weekly_counts(days, zones, nz, n_weeks), starts)
                for level in ("city", "zones"):
                    lags, fa = stream_at_level(z, onset, level_keys(onset, level, nz))
                    for k in replay.KS:
                        acc[level]["fa"][k] = acc[level]["fa"].get(k, 0.0) + fa[k] / a.replicates
                        d = acc[level]["lags"].setdefault(k, {})
                        for key, v in lags[k].items():
                            d[key] = d.get(key, 0.0) + v / a.replicates
            for level in ("city", "zones"):
                k = replay.matched_k(acc[level]["fa"], a.target_fa)
                comm = acc[level]["lags"][k]
                detected = float(np.mean([v <= replay.LATE for v in comm.values()]))
                for cname in comparators:
                    t = replay.lead_table(comm, comp[(cname, level)])
                    m, lo, hi = replay.bootstrap_mean(t, rng)
                    rows.append({"scenario": scen, "participation": p, "level": level, "comparator": cname, "k": k,
                                 "false_alarms_per_unit_year": acc[level]["fa"][k], "mean_detected_lag_share": detected,
                                 "epidemics": len(t), "lead_weeks": m, "ci_low": lo, "ci_high": hi,
                                 "earlier_share": float((t["lead"] > 0).mean())})
                    detail.append(t.assign(scenario=scen, participation=p, level=level, comparator=cname))
            log(f"{scen} p={p:g} done")
    table = pd.DataFrame(rows)
    table.to_csv(out / "lead_by_participation.csv", index=False)
    pd.concat(detail, ignore_index=True).to_csv(out / "lead_detail.csv", index=False)

    tip = []
    for (scen, level, cname), g in table.groupby(["scenario", "level", "comparator"]):
        hit = g[g["ci_low"] > 1e-9].sort_values("participation")
        tip.append({"scenario": scen, "level": level, "comparator": cname,
                    "minimum_participation_with_ci_above_zero": hit["participation"].iloc[0] if len(hit) else np.nan})
    pd.DataFrame(tip).to_csv(out / "minimum_participation.csv", index=False)
    commit = os.environ.get("DENGUE_ALERTS_GIT_COMMIT") or subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parent).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({
        "status": a.status,
        "source": "Recife SINAN, Zenodo 19412786", "replicates": a.replicates, "seed": a.seed,
        "zones": "k-means on positions, not official districts", "seasons": "September-August, 2013/14 to 2024/25",
        "onset": "realcheck.define_onset on dengue-class cases by symptom onset (baseline 16 weeks, min 5)",
        "matched_target": f"{a.target_fa} false alarm per unit-year", "git_commit": commit,
        "created": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=2), encoding="utf-8")
    log(f"wrote {out}")


if __name__ == "__main__":
    main()
