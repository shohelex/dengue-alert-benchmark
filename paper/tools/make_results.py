import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
GENS = (("denguesim", "Simulator 1"), ("renewal", "Simulator 2"))
RQ1_RULES = [("ears_c1", "EARS C1 (reference)"), ("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100{,}000"),
             ("fixed_count_7d", "Count in 7 days"), ("fixed_count_14d", "Count in 14 days"),
             ("iedcr_500m_14d", "IEDCR rule (500 m)"), ("nea_150m_14d", "NEA rule (150 m)"), ("rt_growth", "Rt growth")]
RQ4_MODES = [("fed_central", "Central exact test"), ("fed_federated_fisher", "Federated, Fisher"),
             ("fed_federated_stouffer", "Federated, Stouffer"), ("fed_largest_site", "Largest centre only"),
             ("fed_secagg_dp", "Secure aggregation + DP"), ("fed_local_dp", "Local DP")]
BUDGETS = (("B_budget_eps0.5", "1"), ("A_main_eps1.5", "3"), ("B_budget_eps5", "10"))
EQ_RULES = [("ears_c1", "EARS C1, default"), ("ears_c1_k5", "EARS C1, $k=5$"), ("rt_growth_q99", "Rt growth, $q=0.99$"),
            ("fixed_count_10", "Ten-report rule"), ("iedcr_500m_14d", "IEDCR rule")]


def f(x, d=2, sign=False):
    if x is None or not np.isfinite(x):
        return "--"
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", "$-$")


def pooled_pairs(path, rule):
    d = pd.read_csv(path)
    d = d[d["rule"] == rule]
    if d.empty:
        return None
    mean = d["diff_mean"].mean()
    mcse = np.sqrt((d["diff_mcse"] ** 2).sum()) / len(d)
    lo, hi = d["diff_mean"] - 1.96 * d["diff_mcse"], d["diff_mean"] + 1.96 * d["diff_mcse"]
    return {"mean": mean, "lo": mean - 1.96 * mcse, "hi": mean + 1.96 * mcse, "cities": len(d),
            "slower": int((lo > 0).sum()), "faster": int((hi < 0).sum())}


def pooled_abs(path, rule, family="main"):
    d = pd.read_csv(path)
    d = d[(d["family"] == family) & (d["rule"] == rule)].dropna(subset=["mean_delay_penalised_mean"])
    if d.empty:
        return None
    return {k: d[f"{k}_mean"].mean() for k in ("mean_delay_penalised", "sensitivity", "false_alarms_per_cell_year", "ppv")} | {
        "cities": len(d)}


def ci(p, d=2):
    return f"{f(p['mean'], d, True)} [{f(p['lo'], d, True)}, {f(p['hi'], d, True)}]"


def rq1_table(root):
    lines = [r"\begin{table*}[t]", r"\centering",
             r"\caption{Alert Rules at One False Alarm per Cell-Year: Thinned Injected Outbreaks, Seeds 1001--1100, Twelve Cities (RQ1)}",
             r"\label{tab:rq1}", r"\footnotesize", r"\resizebox{\textwidth}{!}{%",
             r"\begin{tabular}{@{}l" + "rrrlr" * 2 + "@{}}", r"\toprule",
             " & " + " & ".join(rf"\multicolumn{{5}}{{c}}{{{name}}}" for _, name in GENS) + r" \\",
             r"\cmidrule(lr){2-6}\cmidrule(l){7-11}",
             "Rule" + " & Delay & Sens. & PPV & $\\Delta$ delay vs EARS C1 [95\\% CI] & Slower/faster" * 2 + r" \\", r"\midrule"]
    for rule, name in RQ1_RULES:
        cells = []
        for gen, _ in GENS:
            a = pooled_abs(root / "A_main_eps1.5" / gen / "cross_fitted.csv", rule)
            p = None if rule == "ears_c1" else pooled_pairs(root / "A_main_eps1.5" / gen / "paired_cf_vs_reference.csv", rule)
            if a is None:
                cells += ["--"] * 5
                continue
            n = "" if a["cities"] == 12 else rf"$^{{{a['cities']}}}$"
            cells += [f(a["mean_delay_penalised"]) + n, f(a["sensitivity"]), f(a["ppv"]),
                      "--" if p is None else ci(p), "--" if p is None else f"{p['slower']}/{p['faster']}"]
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}",
              r"\\[1mm]\parbox{\textwidth}{\footnotesize Delay: penalised mean delay in weeks (a missed outbreak counts with its full length), "
              r"at thresholds chosen on half of the seeds and scored on the other half; means over cities. $\Delta$: paired difference "
              r"against EARS C1 on the same seeds; positive is slower. Slower/faster: cities whose own 95\% interval excludes zero. "
              r"A superscript gives the number of cities in which the rule reached the false-alarm target, if fewer than twelve.}",
              r"\end{table*}"]
    return "\n".join(lines)


def rq4_table(root):
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Cost of Privacy: Delay Against the Same Test Without Noise, Facility Stream (RQ4)}",
             r"\label{tab:rq4}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\resizebox{\columnwidth}{!}{%", r"\begin{tabular}{@{}llrr@{}}", r"\toprule",
             r"Mode & Budget & Simulator 1 & Simulator 2 \\", r"\midrule"]
    for rule, name in RQ4_MODES:
        budgets = BUDGETS if rule in ("fed_secagg_dp", "fed_local_dp") else BUDGETS[1:2]
        for i, (fam, budget) in enumerate(budgets):
            cells = []
            for gen, _ in GENS:
                p = pooled_pairs(root / fam / gen / "paired_cf_vs_central_z.csv", rule)
                cells.append(ci(p) + f" ({p['slower']}/{p['faster']})")
            label = name if i == 0 else ""
            lines.append(f"{label} & {budget if rule in ('fed_secagg_dp', 'fed_local_dp') else '--'} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}",
              r"\\[1mm]\parbox{\columnwidth}{\footnotesize Paired difference in penalised mean delay (weeks) against the normal "
              r"test without noise, both at cross-fitted thresholds, means over twelve cities with 95\% intervals; in brackets, "
              r"cities slower/faster. Budget: $m\varepsilon_c$ per person per season, with $m=2$ reports. Modes without "
              r"noise do not depend on the budget.}", r"\end{table}"]
    return "\n".join(lines)


def eq_table(root):
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Share of Natural Cell Epidemics Detected, Poorest and Richest Third of Cells (RQ3)}",
             r"\label{tab:rq3}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\resizebox{\columnwidth}{!}{%", r"\begin{tabular}{@{}lrrlrrl@{}}", r"\toprule",
             r" & \multicolumn{3}{c}{Simulator 1} & \multicolumn{3}{c}{Simulator 2} \\",
             r"\cmidrule(lr){2-4}\cmidrule(l){5-7}",
             r"Rule & Low & High & Gap [95\% CI] & Low & High & Gap [95\% CI] \\", r"\midrule"]
    for rule, name in EQ_RULES:
        cells = []
        for gen in ("large", "renewal"):
            g = pd.read_csv(root / "side" / f"equity_{gen}_threshold" / "gap_low_minus_high.csv").set_index("rule").loc[rule]
            gap, se = 100 * g["gap_low_minus_high"], 100 * g["gap_se_cell_year"]
            cells += [f(100 * g["detected_low"], 0), f(100 * g["detected_high"], 0),
                      f"{f(gap, 1, True)} [{f(gap - 1.96 * se, 1, True)}, {f(gap + 1.96 * se, 1, True)}]"]
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}",
              r"\\[1mm]\parbox{\columnwidth}{\footnotesize Percent of natural epidemics (true onsets per cell-year, fixed onset "
              r"rule) detected from four weeks before to eight weeks after onset. Gap: low minus high, in percentage points; "
              r"intervals from standard errors clustered two-way by cell and year.}", r"\end{table}"]
    return "\n".join(lines)


def attack_table(root):
    h = pd.read_csv(root / "side" / "attacks" / "home_inference.csv")
    t = h.groupby(["mean_displacement_m", "reports", "noise"])["home_cell_hit"].mean()
    m = pd.read_csv(root / "side" / "attacks" / "membership.csv")
    lines = [r"\begin{table}[t]", r"\centering", r"\caption{Attacks on the privacy layer}", r"\label{tab:s-attacks}",
             r"\footnotesize", r"\setlength{\tabcolsep}{4pt}", r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
             r"\multicolumn{5}{@{}l}{\emph{Home inference: share of people whose home cell is found}} \\",
             r"Mean displacement & 1 report & 7, independent & 7, stable & Map only \\", r"\midrule"]
    base = h["population_map_only_hit"].mean()
    for disp in (100.0, 200.0, 400.0, 1000.0):
        lines.append(f"{int(disp)} m & {f(t[(disp, 1, 'independent')])} & {f(t[(disp, 7, 'independent')])} & "
                     f"{f(t[(disp, 7, 'stable')])} & {f(base)} \\\\")
    lines += [r"\midrule", r"\multicolumn{5}{@{}l}{\emph{Membership inference on the weekly release ($k=5$): AUC}} \\",
              r"Season budget & 1 & 2 & 3 & 10 \\", r"\midrule"]
    mk = m[m["k"] == 5].set_index("season_budget_m2")
    lines.append("All cells & " + " & ".join(f(mk.loc[b, "attack_auc"]) for b in (1.0, 2.0, 3.0, 10.0)) + r" \\")
    lines.append("Published-size cells & " + " & ".join(f(mk.loc[b, "attack_auc_published_size_cells"]) for b in (1.0, 2.0, 3.0, 10.0)) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}",
              r"\\[1mm]\parbox{\columnwidth}{\footnotesize Home cell: H3 resolution 8 (about 0.74 km$^2$); attacker with the "
              r"population grid and the mechanism, 2,000 people per city, twelve cities. Map only: guessing the most populated "
              r"candidate. Membership: attacker who knows every other contribution; 0.5 is a coin flip.}", r"\end{table}"]
    return "\n".join(lines)


def replay_figure(root, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = pd.read_csv(root / "side" / "replay" / "lead_by_participation.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6), sharey=True)
    styles = {"prompt_1_3d": ("Onset + 1-3 days", "-", "o"), "as_notified": ("Real notification day", "--", "s")}
    for ax, comp, title in zip(axes, ("hospital", "notified"), ("Against the hospital stream", "Against routine notifications")):
        for scen, (lab, ls, mk) in styles.items():
            for level, col in (("zones", "#1f5f8b"), ("city", "#c0504d")):
                d = r[(r.scenario == scen) & (r.level == level) & (r.comparator == comp)].sort_values("participation")
                ax.plot(100 * d.participation, d.lead_weeks, ls=ls, marker=mk, ms=3, color=col, lw=1.2,
                        label=f"{'Six zones' if level == 'zones' else 'City'}, {lab}")
                ax.fill_between(100 * d.participation, d.ci_low, d.ci_high, color=col, alpha=0.08 if ls == "--" else 0.15, lw=0)
        ax.axhline(0, color="k", lw=0.6)
        ax.set_xscale("log"); ax.set_xticks([1, 5, 10, 50, 100]); ax.set_xticklabels(["1", "5", "10", "50", "100"])
        ax.set_xlabel("Participation (%)"); ax.set_title(title, fontsize=9)
    axes[0].set_ylabel("Lead (weeks)")
    axes[1].legend(fontsize=6.5, loc="lower right", frameon=False)
    fig.tight_layout()
    fig.savefig(out_png, dpi=200)


def macros(root):
    tt = pd.read_json(root / "transfer_thresholds.json", typ="series")
    rows = {"TransferK": f"{tt['ears_c1_k']:g}", "TransferQ": f"{tt['rt_q']:g}"}
    m = pd.read_csv(root / "side" / "replay" / "minimum_participation.csv")
    v = m[(m.scenario == "prompt_1_3d") & (m.level == "zones") & (m.comparator == "hospital")]
    rows["MinPartZones"] = f"{100 * float(v['minimum_participation_with_ci_above_zero'].iloc[0]):g}"
    d = pd.read_csv(root / "realcheck_threshold" / "bangladesh_districts_detail.csv")
    for rule, tag in (("ears_c1_k5_synthetic_tuned", "Ears"), ("rt_growth_q99_synthetic_tuned", "Rt")):
        g = d[d["rule"] == rule]
        ep = g[g["epidemic"].astype(bool)]
        for out, sl in ((True, "Out"), (False, "In")):
            e = ep[(ep["season"] == 2025) == out]
            a = g[(g["season"] == 2025) == out]
            rows[f"Real{tag}Det{sl}"] = f"{100 * e['detected'].astype(float).mean():.0f}"
            rows[f"Real{tag}Warn{sl}"] = f"{100 * e['detected_by_onset'].astype(float).mean():.0f}"
            rows[f"Real{tag}FA{sl}"] = f"{52 * a['pre_onset_alarms'].sum() / a['pre_onset_weeks'].sum():.1f}"
        rows[f"Real{tag}EpiOut"] = str(int((ep["season"] == 2025).sum()))
    rec = pd.read_csv(root / "realcheck_threshold" / "recife_neighbourhoods_summary.csv").set_index("rule")
    for rule, tag in (("ears_c1_k5_synthetic_tuned", "Ears"), ("rt_growth_q99_synthetic_tuned", "Rt"),
                      ("iedcr_500m_14d", "Iedcr")):
        rows[f"Recife{tag}Det"] = f"{100 * rec.loc[rule, 'detected_share']:.0f}"
        rows[f"Recife{tag}FA"] = f"{rec.loc[rule, 'pre_onset_false_alarms_per_unit_year']:.1f}"
    rows["RecifeEpi"] = str(int(rec.loc["ears_c1", "epidemics"]))
    return "\n".join(rf"\newcommand{{\{k}}}{{{v}}}" for k, v in rows.items())


def main(root):
    root = Path(root)
    out = REPO / "paper" / "results.tex"
    head = "% Generated by paper/tools/make_results.py from prototype/outputs/final; do not edit by hand."
    parts = [head, macros(root), "", rq1_table(root), "", rq4_table(root), "", eq_table(root)]
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    supp = attack_table(root).replace(r"\begin{table}[t]", r"\begin{table}[!htbp]").replace(r"\columnwidth", r"0.8\textwidth")
    (REPO / "paper" / "results_supp.tex").write_text(head + "\n" + supp + "\n", encoding="utf-8")
    replay_figure(root, REPO / "paper" / "figures" / "fig_replay.png")
    print(f"wrote {out}, results_supp.tex and figures/fig_replay.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else REPO / "prototype" / "outputs" / "final")
