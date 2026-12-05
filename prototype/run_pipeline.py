import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import h3
import numpy as np
import pandas as pd

from dengue_alerts import alerts, forecast, heatmap, privacy, triage, trust
from dengue_alerts.data import load_run, load_weather, monthly_weather


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main(run_dir, out_dir, quick=False):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    d = load_run(run_dir)
    rep, truth, cells, official = d["reports"], d["truth"], d["cells"], d["official"]
    log(f"loaded {len(rep):,} reports, {len(cells):,} cells")
    summary = {"run_dir": str(run_dir), "reports": int(len(rep))}

    log("privacy layer")
    year = int(rep["submitted_at"].dt.year.max())
    season = rep[rep["submitted_at"].dt.year == year]
    sample = season.sample(min(len(season), 200_000), random_state=0)
    priv_rows = []
    start, end = pd.Timestamp(f"{year}-08-01"), pd.Timestamp(f"{year}-10-01")
    base = heatmap.cell_counts(sample, cells, start, end)
    hot_true = heatmap.hotspots(base, "rate_per_10k")
    for eps in (0.002, 0.005, 0.01, 0.02, 0.05):
        prot = privacy.protect_reports(sample, "demo-key", eps, rng)
        cc = heatmap.cell_counts(prot, cells, start, end)
        risk = privacy.reidentification_risk(sample["lat"], sample["lon"], prot["lat_private"], prot["lon_private"])
        for k, eps_c in ((1, None), (5, 1.0), (10, 0.5)):
            layer = heatmap.public_layer(cc, k, eps_c, rng) if eps_c else cc.assign(rate_public_per_10k=cc["rate_per_10k"])
            hot = heatmap.hotspots(layer, "rate_public_per_10k")
            priv_rows.append({"epsilon_geo_per_m": eps, "mean_displacement_m": privacy.expected_displacement_m(eps),
                              "k": k, "epsilon_counts": eps_c, "hotspot_jaccard": heatmap.jaccard(hot, hot_true),
                              "share_within_50m": risk,
                              "cells_published": int(layer["rate_public_per_10k"].notna().sum())})
    priv = pd.DataFrame(priv_rows)
    priv.to_csv(out / "privacy_utility.csv", index=False)
    summary["privacy_utility"] = priv.to_dict(orient="records")

    log("heatmaps")
    raw = heatmap.cell_counts(rep, cells, start, end)
    sm = heatmap.smoothed_rate(raw)
    pub = heatmap.public_layer(raw, 5, 1.0, rng)
    for city in sorted(raw["city"].unique())[:4 if quick else None]:
        c = sm[sm["city"] == city]
        heatmap.folium_map(c, "count", f"{city}: raw report count, Aug-Sep {year}", out / f"heatmap_raw_{city}.html")
        heatmap.folium_map(c, "smoothed_rate_per_10k", f"{city}: smoothed rate per 10,000, Aug-Sep {year}",
                           out / f"heatmap_rate_{city}.html")
        heatmap.folium_map(pub[pub["city"] == city], "rate_public_per_10k",
                           f"{city}: public layer (k=5, epsilon=1), Aug-Sep {year}", out / f"heatmap_public_{city}.html")
    lat = d["latent"]
    lat_sel = lat[(pd.to_datetime(lat["week_start"]) >= start) & (pd.to_datetime(lat["week_start"]) < end)]
    true_rate = (lat_sel.groupby("h3_cell")["true_new_symptomatic_onsets"].sum()
                 / lat_sel.groupby("h3_cell")["population"].first() * 1e4).rename("true_rate").reset_index()
    comp = sm.merge(true_rate, on="h3_cell", how="inner")
    hot_truth = heatmap.hotspots(comp, "true_rate")
    summary["heatmap_hotspot_jaccard_vs_truth"] = {
        "raw_count": heatmap.jaccard(heatmap.hotspots(comp, "count"), hot_truth),
        "rate_per_10k": heatmap.jaccard(heatmap.hotspots(comp, "rate_per_10k"), hot_truth),
        "smoothed_rate": heatmap.jaccard(heatmap.hotspots(comp, "smoothed_rate_per_10k"), hot_truth)}

    log("alerts")
    ws = alerts.weekly_series(rep, "city")
    series_by_unit = {}
    for city, g in ws.groupby("city"):
        g = g.set_index("week")["count"]
        seasons = [g[g.index.year == y].to_numpy() for y in sorted(set(g.index.year))]
        series_by_unit[city] = [s for s in seasons if len(s) >= 40]
    pops = cells.groupby("city")["pop"].sum().to_dict()
    det, det_sum = alerts.benchmark(series_by_unit, pops, rng, n_replicates=5 if quick else 20)
    det_sum.to_csv(out / "alert_benchmark.csv", index=False)
    summary["alert_benchmark"] = det_sum.to_dict(orient="records")

    log("forecasting")
    mc = forecast.monthly_counts(official)
    wm = monthly_weather(load_weather(sorted(mc["city"].unique())))
    last = mc["month"].max()
    first = mc["month"].min()
    years_avail = (last.year - first.year) + 1
    if years_avail >= 4:
        bt_end = pd.Timestamp(f"{last.year - 2}-12-01")
        bt_start = max(first, bt_end - pd.DateOffset(months=59))
        bt = forecast.run_forecasts(mc, wm, pops, bt_start, bt_end, horizons=24)
        bt.to_csv(out / "forecast_backtest.csv", index=False)
        sc = forecast.score(bt, mc)
        sc.to_csv(out / "forecast_backtest_scores.csv", index=False)
        summary["forecast_backtest"] = {"train": [str(bt_start.date()), str(bt_end.date())],
                                        "scores": sc.to_dict(orient="records")}
        fc_start = max(first, last - pd.DateOffset(months=59))
        fc = forecast.run_forecasts(mc, wm, pops, fc_start, last, horizons=24)
        fc.to_csv(out / "forecast_to_dec2027.csv", index=False)
        dec27 = fc[(fc["target_month"] == pd.Timestamp("2027-12-01")) & (fc["model"] == "ensemble")]
        summary["forecast_december_2027"] = dec27[["city", "q05", "q50", "q95"]].round(0).to_dict(orient="records")
        plot_forecast(mc, fc, out / "forecast_to_dec2027.png")
    else:
        summary["forecast_backtest"] = "skipped: fewer than 4 years of data"

    log("trust scoring")
    yr = rep[rep["submitted_at"].dt.year == year].copy()
    yr["h3_cell"] = [h3.latlng_to_cell(a, b, 8) for a, b in zip(yr["lat"], yr["lon"])]
    flags = trust.trust_flags(yr)
    tr = truth.set_index("report_id").loc[yr["report_id"]].reset_index()
    summary["trust"] = trust.evaluate(flags, tr)

    log("triage model")
    test_year = int(rep["submitted_at"].dt.year.max())
    tri, lr, gb = triage.train_and_evaluate(rep, truth, test_year=test_year)
    summary["triage"] = tri
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    log(f"done; outputs in {out}")
    return summary


def plot_forecast(mc, fc, path):
    ens = fc[fc["model"] == "ensemble"]
    cities = sorted(ens["city"].unique())
    n = len(cities)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(14, 3.0 * rows), squeeze=False)
    for ax, city in zip(axes.ravel(), cities):
        h = mc[mc["city"] == city]
        f = ens[ens["city"] == city]
        ax.plot(h["month"], h["y"], color="k", lw=1)
        ax.fill_between(f["target_month"], f["q05"], f["q95"], color="#c0392b", alpha=0.2, label="90% interval")
        ax.fill_between(f["target_month"], f["q25"], f["q75"], color="#c0392b", alpha=0.35, label="50% interval")
        ax.plot(f["target_month"], f["q50"], color="#c0392b", lw=1.5, label="median")
        ax.set_title(city, fontsize=9)
        ax.tick_params(labelsize=7)
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Monthly reported admissions: history and ensemble forecast to December 2027", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], quick="--quick" in sys.argv)
