import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import folium
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from folium.plugins import HeatMap

from denguesim.config import RAW_DIR, load_all
from denguesim.geo import load_boundaries

TYPE_COLORS = {"patient_staff_assisted": "#1f77b4", "patient_self": "#17becf",
               "citizen_self_case": "#ff7f0e", "citizen_household_case": "#d62728",
               "citizen_breeding_site": "#2ca02c"}


def read_table(run_dir, name, columns=None):
    single = run_dir / f"{name}.parquet"
    if single.exists():
        return pd.read_parquet(single, columns=columns)
    return pd.concat([pd.read_parquet(f, columns=columns) for f in sorted((run_dir / name).glob("*.parquet"))],
                     ignore_index=True)


SYMPTOM_COLS = ["CEFALEIA", "MIALGIA", "ARTRALGIA", "DOR_RETRO", "EXANTEMA", "NAUSEA", "VOMITO", "ANOREXIA",
                "DIARREIA", "SANGRAMENTO", "DOR_ABDOM", "LETARGIA", "DOR_COSTAS", "CONJUNTVIT", "PETEQUIA_N",
                "TOSSE", "CORIZA"]
REPORT_COLS = ["report_id", "submitted_at", "stream", "reporter_type", "city", "lat", "lon", "onset_date",
               "case_status", "test_result", "age_group", "sex", "admitted"] + SYMPTOM_COLS


def main(run_dir):
    run_dir = Path(run_dir)
    out = run_dir / "validation"
    out.mkdir(exist_ok=True)
    params, _, _ = load_all(Path(__file__).resolve().parent / "configs" / "small.yaml")
    rep = read_table(run_dir, "reports", REPORT_COLS)
    truth = read_table(run_dir, "ground_truth", ["report_id", "true_condition", "is_fake", "sybil_campaign"])
    diary = read_table(run_dir, "diary", ["report_id", "diary_day", "illness_day", "fever"])
    official = read_table(run_dir, "official_daily")
    manifest = json.loads((run_dir / "run_manifest.json").read_text())
    x = rep.merge(truth, on="report_id", how="left")
    n_reports = len(rep)
    del rep
    x["week"] = x["submitted_at"].dt.to_period("W").dt.start_time
    lines = [f"# Validation of run `{manifest['run_name']}`", ""]
    lines += [f"- Reports: {n_reports:,}; diary rows: {len(diary):,}; official daily rows: {len(official):,}",
              f"- Years: {manifest['years']}; cities: {', '.join(manifest['cities'])}",
              f"- National series: {manifest['national_series_source']}", ""]

    cal = pd.DataFrame(manifest["calibration"])
    cal["ratio"] = (cal["simulated_reported"] / cal["target_reported"]).round(3)
    lines += ["## Calibration of reported admissions", "", cal.to_markdown(index=False), ""]

    official["date"] = pd.to_datetime(official["date"])
    wk = official.groupby([pd.Grouper(key="date", freq="W-SAT"), "city"])["admissions_reported"].sum().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    wk.plot(ax=ax, lw=1.4)
    ax.set_ylabel("Reported admissions per week")
    ax.set_title("Synthetic DGHS-style admissions by city")
    fig.tight_layout()
    fig.savefig(out / "fig_epicurve.png", dpi=130)
    plt.close(fig)
    peak = wk.idxmax().dt.strftime("%Y-%m-%d").to_dict()
    lines += ["## Epidemic curves", "", "Peak week by city: " + ", ".join(f"{k} {v}" for k, v in peak.items()), ""]

    by = x.groupby(["week", "reporter_type"]).size().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    by.plot.area(ax=ax, stacked=True, color=[TYPE_COLORS.get(c, "#999") for c in by.columns], lw=0)
    ax.set_ylabel("Reports per week")
    ax.set_title("Reports by reporter type")
    fig.tight_layout()
    fig.savefig(out / "fig_reports_weekly.png", dpi=130)
    plt.close(fig)
    comp = x.groupby(["reporter_type", "true_condition"]).size().unstack(fill_value=0)
    lines += ["## Composition (reporter type by true condition)", "", comp.to_markdown(), ""]

    fac = x[x["stream"] == "facility"]
    if len(fac):
        pos = fac.groupby("week")["test_result"].apply(lambda s: (s == "positive").mean())
        fig, ax = plt.subplots(figsize=(11, 3.5))
        pos.plot(ax=ax)
        ax.set_ylabel("Test positivity")
        ax.set_ylim(0, 1)
        fig.tight_layout()
        fig.savefig(out / "fig_positivity.png", dpi=130)
        plt.close(fig)
        conf = fac[fac["test_result"] == "positive"]
        lines += ["## Facility testing", "",
                  f"- Overall positivity: {(fac['test_result'] == 'positive').mean():.3f}",
                  f"- Share of positives that are true dengue: {(conf['true_condition'] == 'dengue').mean():.3f}",
                  f"- Sensitivity of the test record among true dengue: "
                  f"{(fac[fac['true_condition'] == 'dengue']['test_result'] == 'positive').mean():.3f}",
                  f"- Admitted among confirmed: {conf['admitted'].mean():.3f}", ""]

    prev = params("clinical.symptom_prevalence")
    staff = x[x["reporter_type"] == "patient_staff_assisted"]
    rows = []
    for s, v in prev.items():
        if s not in x:
            continue
        rows.append({"symptom": s,
                     "target_dengue": v["dengue"], "sim_dengue": staff.loc[staff.true_condition == "dengue", s].mean(),
                     "target_ofi": v["ofi"], "sim_ofi": staff.loc[staff.true_condition.str.startswith("ofi"), s].mean()})
    sp = pd.DataFrame(rows).round(3)
    fig, ax = plt.subplots(figsize=(11, 4))
    xs = np.arange(len(sp))
    ax.bar(xs - 0.2, sp["sim_dengue"], 0.4, label="synthetic dengue", color="#c0392b")
    ax.bar(xs + 0.2, sp["sim_ofi"], 0.4, label="synthetic other febrile illness", color="#7f8c8d")
    ax.scatter(xs - 0.2, sp["target_dengue"], color="k", marker="_", s=200, label="target (Low et al. 2011)")
    ax.scatter(xs + 0.2, sp["target_ofi"], color="k", marker="_", s=200)
    ax.set_xticks(xs, sp["symptom"], rotation=60)
    ax.set_ylabel("Prevalence at first contact")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "fig_symptoms.png", dpi=130)
    plt.close(fig)
    lines += ["## Symptom prevalence (staff-entered records) against targets", "", sp.to_markdown(index=False),
              "", "Synthetic values differ from the targets by design where age mix, the rash timing multiplier "
              "and the OFI subtype mix apply.", ""]

    confd = x[(x["case_status"] == "confirmed")]
    ag = confd["age_group"].value_counts(normalize=True).reindex(["0-4", "5-14", "15-29", "30-44", "45-59", "60+"])
    lines += ["## Confirmed cases by age group and sex", "", ag.round(3).to_frame("share").to_markdown(),
              "", f"- Male share among confirmed: {(confd['sex'] == 'M').mean():.3f}", ""]

    if len(diary):
        d = diary.merge(truth[["report_id", "true_condition"]], on="report_id")
        d["group"] = np.where(d["true_condition"] == "dengue", "dengue", "other febrile illness")
        traj = d[d["illness_day"] <= 12].groupby(["illness_day", "group"])["fever"].mean().unstack()
        fig, ax = plt.subplots(figsize=(7, 4))
        traj.plot(ax=ax, marker="o")
        ax.set_ylabel("Share reporting fever")
        ax.set_xlabel("Day of illness")
        fig.tight_layout()
        fig.savefig(out / "fig_diary.png", dpi=130)
        plt.close(fig)
        resp = diary.groupby("diary_day").size() / max(diary["report_id"].nunique(), 1)
        lines += ["## 7-day diary", "", f"- Diaries: {diary['report_id'].nunique():,}; rows: {len(diary):,}",
                  "- Share of diaries answering each follow-up day: "
                  + ", ".join(f"d{k} {v:.2f}" for k, v in resp.items()), ""]

    case = x[x["onset_date"].notna() & (x["onset_date"] != "")]
    delay = (case["submitted_at"].dt.normalize() - pd.to_datetime(case["onset_date"])).dt.days
    dsum = delay.groupby(case["reporter_type"]).describe()[["mean", "25%", "50%", "75%"]].round(1)
    lines += ["## Onset-to-report delay (days)", "", dsum.to_markdown(), ""]

    fk = x[x["is_fake"] == True]
    lines += ["## Fake reports", "",
              f"- Fake share among citizen case reports: {fk.shape[0] / max((x['reporter_type'].str.startswith('citizen') & (x['reporter_type'] != 'citizen_breeding_site')).sum(), 1):.3f}",
              f"- Sybil campaigns: {fk['sybil_campaign'].replace('', np.nan).nunique()} "
              f"({(fk['sybil_campaign'] != '').sum():,} reports)", ""]

    bounds = load_boundaries()
    for city, g in x.groupby("city"):
        fig, ax = plt.subplots(figsize=(7, 7))
        if city in bounds:
            geom = bounds[city]
            polys = getattr(geom, "geoms", [geom])
            for p in polys:
                xx, yy = p.exterior.xy
                ax.plot(xx, yy, color="k", lw=0.8)
        smp = g.sample(min(len(g), 15000), random_state=1)
        for t, gg in smp.groupby("reporter_type"):
            ax.scatter(gg["lon"], gg["lat"], s=2, alpha=0.5, color=TYPE_COLORS.get(t, "#999"), label=t)
        ax.set_aspect(1 / np.cos(np.radians(g["lat"].mean())))
        ax.legend(markerscale=5, fontsize=7, loc="lower left")
        ax.set_title(f"{city}: sample of reports")
        fig.tight_layout()
        fig.savefig(out / f"fig_map_{city}.png", dpi=130)
        plt.close(fig)
    conf_pts = x[(x["case_status"] == "confirmed")]
    center = [conf_pts["lat"].median(), conf_pts["lon"].median()] if len(conf_pts) else [23.78, 90.40]
    m = folium.Map(location=center, zoom_start=11, tiles="OpenStreetMap", control_scale=True)
    smp = conf_pts.sample(min(len(conf_pts), 20000), random_state=2)
    HeatMap(smp[["lat", "lon"]].to_numpy().tolist(), radius=9, blur=12, name="Confirmed cases").add_to(m)
    sus = x[x["case_status"] == "suspected"]
    smp2 = sus.sample(min(len(sus), 20000), random_state=3)
    HeatMap(smp2[["lat", "lon"]].to_numpy().tolist(), radius=9, blur=12, name="Citizen suspected reports",
            show=False).add_to(m)
    syb = x[x["sybil_campaign"].fillna("") != ""]
    fg = folium.FeatureGroup(name="Sybil campaigns (ground truth)", show=False)
    for _, r in syb.groupby("sybil_campaign")[["lat", "lon"]].mean().iterrows():
        folium.CircleMarker([r["lat"], r["lon"]], radius=8, color="purple", fill=True).add_to(fg)
    fg.add_to(m)
    folium.LayerControl().add_to(m)
    m.save(str(out / "map_osm.html"))
    lines += ["## Maps", "", "- `map_osm.html`: interactive OpenStreetMap heatmaps (confirmed, suspected, Sybil).",
              "- `fig_map_<city>.png`: static scatter of a sample of reports by reporter type.", ""]
    (out / "validation_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
