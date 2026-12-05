import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from dengue_alerts import alerts, cbs, cellbench, growth, realcheck, realdata

HISTORY_NEEDED = {"nb_percentile_90": 1, "historical_limits": 1, "farrington_like": 2,
                  "noufaily_improved_farrington": 2, "hmm_nb": 1}


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


EARS_K, RT_Q = 5.0, 0.99
ONSET = {"baseline_weeks": 16, "min_count": 5}


def detectors():
    d = dict(alerts.DETECTORS)
    k, q = EARS_K, RT_Q
    d["ears_c1_k5_synthetic_tuned"] = lambda y, h, pop: alerts._ears(y, 0, k) > k
    d["rt_growth_q99_synthetic_tuned"] = lambda y, h, pop: growth.rt_detector(y, h, pop, q=q)
    return d


def bangladesh(out):
    daily = realdata.epist_district_daily()
    w = realcheck.weekly_estimate(realdata.epist_weekly(daily))
    seasons = realcheck.season_arrays(w, start_month=1)
    pop = pd.read_csv(realdata.DENGUE_DIR / "epist_shield_v2.0.0" / "district_population.csv")
    pops = dict(zip(pop["District"], pop["Population"]))
    detail = realcheck.run(seasons, detectors(), pops, eval_seasons={2022, 2023, 2025},
                           min_history=HISTORY_NEEDED, onset_kw=ONSET)
    detail.to_csv(out / "bangladesh_districts_detail.csv", index=False)
    summary = realcheck.summarise(detail)
    summary.to_csv(out / "bangladesh_districts_summary.csv", index=False)
    log(f"Bangladesh: {detail[['unit', 'season']].drop_duplicates().shape[0]} unit-seasons")
    return summary, detail


def _flags_to_seasons(flag_weeks, units, start_month, all_weeks):
    grid = pd.MultiIndex.from_product([units, all_weeks], names=["unit", "week"])
    hit = flag_weeks.drop_duplicates().assign(value=1.0).set_index(["unit", "week"])["value"]
    frame = hit.reindex(grid, fill_value=0.0).reset_index()
    s = realcheck.season_arrays(frame, start_month=start_month, max_missing=0)
    return {u: {k: v > 0.5 for k, v in by.items()} for u, by in s.items()}


def recife(out, min_notifications=200):
    r = realdata.recife_notifications().dropna(subset=["submitted_at"])
    r["week"] = cellbench._week_start(r["submitted_at"]).to_numpy()
    keep = r["neighborhood"].value_counts()
    units = sorted(keep[keep >= min_notifications].index)
    r = r[r["neighborhood"].isin(units)]
    all_weeks = pd.date_range(r["week"].min(), r["week"].max(), freq="7D")
    counts = r.groupby(["neighborhood", "week"]).size()
    grid = pd.MultiIndex.from_product([units, all_weeks], names=["unit", "week"])
    nb = counts.rename_axis(["unit", "week"]).reindex(grid, fill_value=0).rename("value").reset_index()
    city = r.groupby("week").size().reindex(all_weeks, fill_value=0).rename("value").reset_index()
    city = city.rename(columns={"index": "week"}).assign(unit="recife_city")
    weekly = pd.concat([nb, city[["unit", "week", "value"]]], ignore_index=True)
    weekly["value"] = weekly["value"].astype(float)
    seasons = realcheck.season_arrays(weekly, start_month=9, max_missing=0)
    pts = r.dropna(subset=["lat", "lon"])
    flags = {}
    for name, radius, m in (("iedcr_500m_14d", 500.0, 3), ("nea_150m_14d", 150.0, 2)):
        a = cbs.cbs_alerts(pts, radius_m=radius, window_days=14, min_cases=m)
        aw = pd.DataFrame({"unit": pts.loc[a["row"], "neighborhood"].to_numpy(),
                           "week": cellbench._week_start(a["time"]).to_numpy()})
        both = pd.concat([aw, aw.assign(unit="recife_city")], ignore_index=True)
        flags[name] = _flags_to_seasons(both, units + ["recife_city"], 9, all_weeks)
    detail = realcheck.run(seasons, {k: v for k, v in detectors().items() if k != "rate_5_per_100k"},
                           eval_seasons=set(range(2013, 2025)), min_history=HISTORY_NEEDED,
                           onset_kw=ONSET, flags=flags)
    detail.to_csv(out / "recife_detail.csv", index=False)
    summary = realcheck.summarise(detail[detail["unit"] != "recife_city"])
    summary.to_csv(out / "recife_neighbourhoods_summary.csv", index=False)
    city_detail = detail[detail["unit"] == "recife_city"]
    city_detail.to_csv(out / "recife_city_detail.csv", index=False)
    log(f"Recife: {len(units)} neighbourhoods, {detail[['unit', 'season']].drop_duplicates().shape[0]} unit-seasons")
    return summary, detail


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bangladesh(out)
    recife(out)
    commit = os.environ.get("DENGUE_ALERTS_GIT_COMMIT") or subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parent).stdout.strip()
    meta = {"status": "plausibility check on real series without outbreak labels",
            "onset_rule": "first week after a 16-week baseline from which 3 consecutive weeks are >= 2x the baseline "
                          "median and >= 5 cases",
            "window": "alarm counts as detection from 4 weeks before to 8 weeks after onset",
            "sources": ["EpiST-Shield v2.0.0 (doi:10.5281/zenodo.23572711)", "Recife SINAN (Zenodo 19412786)"],
            "tuned_thresholds": {"ears_c1_k": EARS_K, "rt_q": RT_Q, "note": "column names keep the pilot labels"},
            "onset_method": ONSET.get("method", "threshold"),
            "git_commit": commit, "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    log(f"wrote {out}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir", nargs="?", default="prototype/outputs/realcheck")
    ap.add_argument("--ears-k", type=float, default=5.0)
    ap.add_argument("--rt-q", type=float, default=0.99)
    ap.add_argument("--onset", choices=["threshold", "changepoint"], default="threshold")
    a = ap.parse_args()
    EARS_K, RT_Q = a.ears_k, a.rt_q
    ONSET["method"] = a.onset
    main(a.out_dir)
