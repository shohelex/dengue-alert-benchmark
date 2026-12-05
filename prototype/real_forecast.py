import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from dengue_alerts import forecast, realdata
from dengue_alerts.data import REPO_DIR, load_weather, monthly_weather

BANGLADESH_POPULATION = 169_800_000


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inputs():
    series, snapshot = realdata.national_monthly()
    census = pd.read_csv(REPO_DIR / "data" / "raw" / "population" / "city_corporation_census_2022.csv")
    census_map = {c.lower().replace(" ", "_"): p for c, p in zip(census["city"], census["population"])}
    wm = monthly_weather(load_weather())
    nw = realdata.national_weather_monthly(wm, census_map)
    return series, snapshot, nw


def run(series, nw, train_start, origin, horizons, models):
    fc = forecast.run_forecasts(series, nw, {"bangladesh": BANGLADESH_POPULATION}, pd.Timestamp(train_start),
                                pd.Timestamp(origin), horizons=horizons, models=models)
    return fc


def plot(series, runs, path, title):
    fig, axes = plt.subplots(len(runs), 1, figsize=(11, 3.2 * len(runs)), squeeze=False)
    for ax, (name, fc, model) in zip(axes[:, 0], runs):
        h = series[series["month"] >= "2019-01-01"]
        ax.plot(h["month"], h["y"], color="k", lw=1.1, label="reported (DGHS/OpenDengue)")
        f = fc[fc["model"] == model].sort_values("target_month")
        ax.fill_between(f["target_month"], f["q05"], f["q95"], color="#c0392b", alpha=0.18, label="90% interval")
        ax.fill_between(f["target_month"], f["q25"], f["q75"], color="#c0392b", alpha=0.35, label="50% interval")
        ax.plot(f["target_month"], f["q50"], color="#c0392b", lw=1.6, label=f"median ({model})")
        ax.set_title(name, fontsize=10)
        ax.set_ylabel("Admissions per month")
        ax.legend(fontsize=7, loc="upper left")
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(out_dir, freeze_dir=None, with_chronos=True):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    series, snapshot, nw = inputs()
    last = series["month"].max()
    log(f"series {series['month'].min():%Y-%m} to {last:%Y-%m} ({len(series)} months); dashboard updated {snapshot:%d %b %Y}")
    models = forecast.MODELS + (["chronos"] if with_chronos else [])
    plans = {
        "backtest_2024_2025": ("2019-01-01", "2023-12-01", 24),
        "backtest_2025_2026": ("2020-10-01", "2025-09-01", 12),
        "prospective": ((last - pd.DateOffset(months=59)).strftime("%Y-%m-01"), last.strftime("%Y-%m-01"),
                        (2027 - last.year) * 12 + (12 - last.month)),
        "prospective_full": ("2012-01-01", last.strftime("%Y-%m-01"), (2027 - last.year) * 12 + (12 - last.month)),
    }
    summary = {"series": {"first": f"{series['month'].min():%Y-%m}", "last": f"{last:%Y-%m}",
                          "dashboard_updated": f"{snapshot:%Y-%m-%d}"}, "runs": {}}
    results = {}
    for name, (start, origin, horizons) in plans.items():
        log(f"{name}: train {start[:7]}..{origin[:7]}, {horizons} months ahead")
        fc = run(series, nw, start, origin, horizons, models)
        fc.to_csv(out / f"forecast_{name}.csv", index=False)
        results[name] = fc
        entry = {"train": [start[:7], origin[:7]], "horizons": horizons}
        if name.startswith("backtest"):
            sc = forecast.score(fc, series)
            sc.to_csv(out / f"scores_{name}.csv", index=False)
            entry["scores"] = sc.round(3).to_dict(orient="records")
        else:
            dec = fc[fc["target_month"] == pd.Timestamp("2027-12-01")]
            entry["december_2027"] = dec[["model", "q05", "q25", "q50", "q75", "q95"]].round(0).to_dict(orient="records")
            peak = (fc[fc["target_month"].dt.year == 2027].groupby("model")
                    .apply(lambda g: g.loc[g["q50"].idxmax(), ["target_month", "q50"]], include_groups=False))
            entry["peak_month_2027_median"] = {m: {"month": f"{r['target_month']:%Y-%m}", "q50": round(float(r["q50"]))}
                                               for m, r in peak.iterrows()}
            entry["total_2027_median_sum"] = (fc[fc["target_month"].dt.year == 2027].groupby("model")["q50"].sum()
                                              .round(0).to_dict())
        summary["runs"][name] = entry
    best = "ensemble_with_chronos" if "ensemble_with_chronos" in set(results["prospective"]["model"]) else "ensemble"
    plot(series, [("Backtest: trained 2019-2023, forecast 2024-2025", results["backtest_2024_2025"], best),
                  ("Backtest: trained to September 2025, forecast to September 2026", results["backtest_2025_2026"], best),
                  (f"Prospective: trained on the five years to {last:%B %Y}, forecast to December 2027",
                   results["prospective"], best)],
         out / "real_forecasts.png", "Bangladesh, monthly reported dengue admissions")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    log(f"wrote {out}")
    if freeze_dir:
        freeze(results["prospective"], results["prospective_full"], series, snapshot, plans, models, Path(freeze_dir))
    return summary


def freeze(fc, fc_full, series, snapshot, plans, models, fdir):
    fdir.mkdir(parents=True, exist_ok=True)
    fc.to_csv(fdir / "forecast.csv", index=False)
    fc_full.to_csv(fdir / "forecast_full_history.csv", index=False)
    series.to_csv(fdir / "training_series.csv", index=False)
    try:
        commit = subprocess.run(["git", "-C", str(REPO_DIR), "rev-parse", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
    except Exception:
        commit = "unknown"
    raw = REPO_DIR / "data" / "raw"
    config = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_commit": commit,
        "dashboard_snapshot_updated": f"{snapshot:%Y-%m-%d}",
        "origin": plans["prospective"][1][:7],
        "train_window": [plans["prospective"][0][:7], plans["prospective"][1][:7]],
        "horizons_months": plans["prospective"][2],
        "models": models + ["ensemble", "ensemble_with_chronos"],
        "quantiles": forecast.QUANTILES,
        "inputs_sha256": {p: sha256(raw / p) for p in ("dengue/opendengue_bangladesh.csv",
                                                        "dengue/dghs_dashboard_series.csv",
                                                        "weather/nasa_power_daily_cities.csv")},
    }
    (fdir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    sums = "\n".join(f"{sha256(fdir / f)}  {f}" for f in
                     ("forecast.csv", "forecast_full_history.csv", "training_series.csv", "config.json"))
    (fdir / "SHA256SUMS").write_text(sums + "\n", encoding="utf-8")
    log(f"froze prospective forecast in {fdir}")


if __name__ == "__main__":
    args = sys.argv[1:]
    freeze_dir = args[args.index("--freeze") + 1] if "--freeze" in args else None
    main(args[0], freeze_dir=freeze_dir, with_chronos="--no-chronos" not in args)
