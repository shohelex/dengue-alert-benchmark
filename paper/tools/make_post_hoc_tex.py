import sys
from pathlib import Path

import pandas as pd

MULT = [0.0, 0.5, 1.0, 2.0]
SIMS = (("simulator 1", "Simulator 1"), ("simulator 2", "Simulator 2"))
OWN = (("iedcr_500m_14d", "IEDCR rule, three cases"), ("nea_150m_14d", "Singapore rule, two cases"))
AUDITED = (("ears_c1", "EARS C1, $k=3$"), ("ears_c1_k5", "EARS C1, $k=5$"), ("rt_growth_q99", "Growth, $q=0.99$"),
           ("fixed_count_10", "Ten-report rule"), ("iedcr_500m_14d", "IEDCR rule, 3 cases"))
MATCHED = (("ears_c1", "EARS C1"), ("fixed_count_7d", "Count in 7 days"), ("iedcr_500m_14d", "IEDCR rule"),
           ("rt_growth", "Growth$^{*}$"))


def num(x, d=2, sign=False):
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    if float(s) == 0:
        s = ("+" if sign else "") + f"{0:.{d}f}"
    return s.replace("-", "$-$")


def ci(m, lo, hi, d=2):
    return f"{num(m, d, True)} [{num(lo, d, True)}, {num(hi, d, True)}]"


def own_count_rows(root):
    f = pd.read_csv(Path(root) / "A_main_eps1.5" / "fixed_counts.csv")
    out = []
    for gen, title in (("denguesim", "Simulator 1"), ("renewal", "Simulator 2")):
        out.append(f"\\multicolumn{{7}}{{@{{}}l@{{}}}}{{\\bf {title}}}\\\\")
        for rule, name in OWN:
            g = f[(f.generator == gen) & (f.rule == rule)]
            a = g[g.setting.str.contains("own count") & g.setting.str.contains("at the ceiling")]
            b = g[g.setting.str.contains("own false-alarm rate")]
            assert len(a) == 1 and len(b) == 1
            a, b = a.iloc[0], b.iloc[0]
            assert a.cities == 12 and b.cities == 12
            out.append(f"{name} & {num(a.mean_delay_penalised)} & {num(a.sensitivity)} & {num(a.ppv)} & "
                       f"{num(a.false_alarms_per_cell_year)} & -- & --\\\\")
            for r, label in ((a, "at the ceiling"), (b, "allowed the rule's rate")):
                out.append(f"\\quad against EARS C1 {label} & {num(r.reference_mean_delay_penalised)} & "
                           f"{num(r.reference_sensitivity)} & {num(r.reference_ppv)} & "
                           f"{num(r.reference_false_alarms_per_cell_year)} & {ci(r.diff_mean, r.diff_lo, r.diff_hi)} & "
                           f"{int(r.cities_slower)}/{int(r.cities_faster)}\\\\")
    return out


def gap(r):
    return ci(100 * r.gap, 100 * r.lo, 100 * r.hi, 1)


def fa(r):
    return f"{r.false_alarms_low:.2f} / {r.false_alarms_high:.2f}"


def tuned(r):
    lo, hi = r.threshold_min, r.threshold_max
    t = f"{lo:g}" if lo == hi else f"{lo:g}--{hi:g}"
    end = f" ({int(r.cities_at_grid_end)})" if r.cities_at_grid_end else ""
    return f"{t}; {r.achieved_rate_min:.2f}--{r.achieved_rate_max:.2f}{end}"


def reports(r):
    return f"{r.reports_per_true_case_low:.2f} / {r.reports_per_true_case_high:.2f}"


def sweep_rows(d, audit, rules, cell, sim, prefix=""):
    out = []
    for rule, name in rules:
        g = d[(d.audit == audit) & (d.simulator == sim) & (d.rule == rule)].set_index("gradient_multiplier")
        assert len(g) == 4, (audit, sim, rule)
        out.append(prefix + name + " & " + " & ".join(cell(g.loc[m]) for m in MULT) + "\\\\")
    return out


def head(text):
    return f"\\multicolumn{{5}}{{@{{}}l@{{}}}}{{{text}}}\\\\"


def table_f(root):
    d = pd.read_csv(Path(root) / "side_gradient" / "gradient_sweep.csv")
    out = []
    for sim, title in SIMS:
        out.append(head(f"\\bf {title}: gap in percentage points [95\\% CI]"))
        out += sweep_rows(d, "as audited", AUDITED, gap, sim)
        out.append(head(f"\\bf {title}: false alarms per cell-year, poorest / richest third"))
        out += sweep_rows(d, "as audited", AUDITED, fa, sim)
        out.append(head(f"\\bf {title}: reports per true case, poorest / richest third"))
        out += sweep_rows(d, "as audited", (("ears_c1", "Case reports"),), reports, sim)
    return out


def table_g(root):
    d = pd.read_csv(Path(root) / "side_gradient" / "gradient_sweep.csv")
    out = []
    for sim, title in SIMS:
        out.append(head(f"\\bf {title}: gap in percentage points [95\\% CI]"))
        out += sweep_rows(d, "one false-alarm rate", MATCHED, gap, sim)
        out.append(head(f"\\bf {title}: false alarms per cell-year, poorest / richest third"))
        out += sweep_rows(d, "one false-alarm rate", MATCHED, fa, sim)
        out.append(head(f"\\bf {title}: threshold; false alarms per cell-year achieved (range over cities)"))
        out += sweep_rows(d, "one false-alarm rate", MATCHED, tuned, sim)
    return out


def table_h(root):
    d = pd.read_csv(Path(root) / "side_gradient" / "gradient_sweep_changepoint.csv")
    out = []
    for sim, title in SIMS:
        out.append(head(f"\\bf {title}: thresholds of the planned audit"))
        out += sweep_rows(d, "as audited", AUDITED, gap, sim)
        out.append(head(f"\\bf {title}: one false-alarm rate"))
        out += sweep_rows(d, "one false-alarm rate", MATCHED, gap, sim)
    return out


def epidemic_sizes(root):
    out = {}
    for sim, folder in (("simulator 1", "equity_large_gradient_x0_threshold"), ("simulator 2", "equity_renewal_gradient_x0_threshold")):
        x = pd.read_csv(Path(root) / "side_gradient" / folder / "detail.csv.gz")
        x = x[(x.rule == "ears_c1") & (x.epidemic == True)]
        out[sim] = x.groupby("ses")["true_onsets"].median().to_dict()
    return out


RQ1_CMP = (("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100,000"), ("fixed_count_7d", "Count in 7 days"),
           ("fixed_count_14d", "Count in 14 days"), ("iedcr_500m_14d", "IEDCR rule (500 m)"), ("nea_150m_14d", "Singapore rule (150 m)"),
           ("rt_growth", "Growth ($R_t$)"))
RQ4_CMP = (("fed_central", "Central exact test"), ("fed_federated_fisher", "Federated, Fisher"),
           ("fed_federated_stouffer", "Federated, Stouffer"), ("fed_largest_site", "Largest centre only"),
           ("fed_secagg_dp", "Secure aggregation with DP, budget 3"), ("fed_local_dp", "Local DP, budget 3"))
SHARE_RUNS = (
    ("Simulator 1", (("0.30 (planned)", "A_main_eps1.5/denguesim", (36.9, 5.4, 93.8)),
                     ("0.145", "posthoc_laptop/sim1_large_ofi0.1453", (54.2, 10.3, 96.8)))),
    ("Simulator 2", (("0.06 (planned)", "A_main_eps1.5/renewal", (54.8, 18.3, 86.4)),
                     ("0.085", "posthoc_laptop/dengue_share_ofi0.0854", (46.1, 13.8, 81.8)),
                     ("0.124", "posthoc_laptop/dengue_share", (37.1, 10.0, 75.5)),
                     ("0.170", "posthoc_laptop/dengue_share_ofi0.1697", (30.1, 7.6, 69.1)))),
    ("Simulator 2, new generator seed 7002", (("0.06", "posthoc_laptop/rep_renewal_s7002", (54.3, 18.1, 86.3)),
                                              ("0.124", "posthoc_laptop/rep_renewal_s7002_ofi0.1239", (36.5, 9.6, 75.3)))),
    ("Simulator 2, new generator seed 7003", (("0.06", "posthoc_laptop/rep_renewal_s7003", (50.4, 15.8, 84.1)),
                                              ("0.124", "posthoc_laptop/rep_renewal_s7003_ofi0.1239", (32.9, 8.4, 72.0)))),
)


def pooled_pair(d, rule, csv="paired_cf_vs_reference.csv", drop=()):
    p = pd.read_csv(Path(d) / csv)
    p = p[(p.rule == rule) & ~p.city.isin(drop)]
    if p.empty:
        return None
    mu, se = p.diff_mean.mean(), (p.diff_mcse ** 2).sum() ** 0.5 / len(p)
    return {"mean": mu, "lo": mu - 1.96 * se, "hi": mu + 1.96 * se, "mcse": se, "cities": len(p)}


def pooled_value(d, rule, col, family="main"):
    c = pd.read_csv(Path(d) / "cross_fitted.csv")
    c = c[(c.family == family) & (c.rule == rule)].dropna(subset=["mean_delay_penalised_mean"])
    return c[col].mean()


def sign_class(p):
    return "+" if p["lo"] > 0 else ("-" if p["hi"] < 0 else "0")


def share_rows(root, groups=None):
    out = []
    for title, runs in SHARE_RUNS:
        if groups is not None and title not in groups:
            continue
        out.append(f"\\multicolumn{{5}}{{@{{}}l@{{}}}}{{\\bf {title}}}\\\\")
        for rate, folder, (s_all, s_cit, s_fac) in runs:
            d = Path(root) / folder
            cells = [ci(p["mean"], p["lo"], p["hi"]) for p in (pooled_pair(d, r) for r in ("fixed_count_7d", "fixed_count_14d"))]
            e = (pooled_value(d, "ears_c1", "mean_delay_penalised_mean"), pooled_value(d, "ears_c1", "false_alarms_per_cell_year_mean"))
            out.append(f"{rate} & {s_all:.1f} ({s_cit:.1f}; {s_fac:.1f}) & {cells[0]} & {cells[1]} & {num(e[0])}; {num(e[1])}\\\\")
    return out


CEILINGS = (0.25, 0.5, 1.0, 2.0)


def ceiling_tables(root):
    P = Path(root) / "posthoc_laptop" / "amoc"
    return {1: pd.read_csv(P / "large" / "ceilings.csv"), 2: pd.read_csv(P / "renewal" / "ceilings.csv")}


def ceiling_cell(C, s, rule, ceil):
    x = C[s][(C[s].rule == rule) & (C[s].ceiling == ceil)]
    assert len(x) == 1, (s, rule, ceil)
    return x.iloc[0]


def ceiling_verdict(C, rule, ceil):
    k = []
    for s in (1, 2):
        x = ceiling_cell(C, s, rule, ceil)
        k.append("--" if pd.isna(x.diff_mean) else ("+" if x.diff_lo > 0 else "-" if x.diff_hi < 0 else "0"))
    return "S" if k == ["+", "+"] else "F" if k == ["-", "-"] else "D" if sorted(k) == ["+", "-"] else "N"


def ceiling_rows(root):
    C = ceiling_tables(root)

    def diff(x):
        if pd.isna(x.diff_mean):
            return "--"
        t = num(x.diff_mean, 2, True)
        if x.diff_lo <= 0 <= x.diff_hi:
            t += "$^{*}$"
        if x.pair_cities < 12:
            t += f"$^{{{int(x.pair_cities)}}}$"
        return t

    def fa(x):
        if pd.isna(x.false_alarms_per_cell_year):
            return "--"
        return num(x.false_alarms_per_cell_year) + (f"$^{{{int(x.cities)}}}$" if x.cities < 12 else "")

    out = []
    blocks = (("RQ1: difference from EARS C1", RQ1_CMP, diff, True),
              ("RQ1: false alarms per cell-year reached", (("ears_c1", "EARS C1"),) + RQ1_CMP, fa, False),
              ("RQ4: difference from the normal test without noise", RQ4_CMP, diff, True))
    for title, cmps, cell, verdict in blocks:
        out.append(f"\\multicolumn{{6}}{{@{{}}l@{{}}}}{{\\bf {title}}}\\\\")
        for rule, name in cmps:
            cells = [" / ".join(cell(ceiling_cell(C, s, rule, c)) for s in (1, 2)) for c in CEILINGS]
            v = " ".join(ceiling_verdict(C, rule, c) for c in CEILINGS) if verdict else ""
            out.append(f"{name} & " + " & ".join(cells) + f" & {v}\\\\")
    return out


def ceiling_max_halfwidth(root):
    C = ceiling_tables(root)
    return max(float(((c.diff_hi - c.diff_lo) / 2).max()) for c in C.values())


REP = {"Simulator 1": [Path("A_main_eps1.5/denguesim"), Path("posthoc_laptop/rep_large_s20261021"), Path("posthoc_laptop/rep_large_s20261022")],
       "Simulator 2": [Path("A_main_eps1.5/renewal"), Path("posthoc_laptop/rep_renewal_s7002"), Path("posthoc_laptop/rep_renewal_s7003")]}


def replication(root, drop=()):
    res = []
    for cmps, csv in ((RQ1_CMP, "paired_cf_vs_reference.csv"), (RQ4_CMP, "paired_cf_vs_central_z.csv")):
        for rule, name in cmps:
            row = {"rule": rule, "name": name}
            for sim, ds in REP.items():
                ps = [pooled_pair(Path(root) / d, rule, csv, drop if sim == "Simulator 1" else ()) for d in ds]
                row[sim] = ps
                row[sim + " replicated"] = all(sign_class(p) == sign_class(ps[0]) for p in ps[1:])
                m = [p["mean"] for p in ps]
                row[sim + " sd"] = pd.Series(m).std(ddof=1)
            res.append(row)
    return res


def replication_rows(root):
    out = []
    for i, r in enumerate(replication(root)):
        if i == 0:
            out.append("\\multicolumn{8}{@{}l@{}}{\\bf RQ1: difference from EARS C1}\\\\")
        if i == len(RQ1_CMP):
            out.append("\\multicolumn{8}{@{}l@{}}{\\bf RQ4: difference from the normal test without noise}\\\\")
        cells = []
        for sim in ("Simulator 1", "Simulator 2"):
            for p in r[sim]:
                sup = ([r"*"] if p["lo"] <= 0 <= p["hi"] else []) + ([str(p["cities"])] if p["cities"] < 12 else [])
                cells.append(num(p["mean"], 2, True) + (f"$^{{{','.join(sup)}}}$" if sup else ""))
        rep = " / ".join("yes" if r[s + " replicated"] else "no" for s in ("Simulator 1", "Simulator 2"))
        out.append(f"{r['name']} & " + " & ".join(cells) + f" & {rep}\\\\")
    return out


COMMON = (("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100,000"), ("fixed_count_7d", "Count in 7 days"),
          ("fixed_count_14d", "Count in 14 days"), ("iedcr_500m_14d", "IEDCR rule (500 m)"),
          ("nea_150m_14d", "Singapore rule (150 m)"), ("rt_growth", "Growth ($R_t$)"))
FAMILY = (("large", "large_s20261021", "large_s20261022"), ("renewal", "renewal_s7002", "renewal_s7003"))


def few(n):
    return "" if n == 12 else f"$^{{{int(n)}}}$"


def common_row(d, setting, rule, dataset):
    x = d[(d.setting == setting) & (d.rule == rule) & (d.dataset == dataset)]
    assert len(x) == 1, (setting, rule, dataset, len(x))
    return x.iloc[0]


def equal_rows(root):
    d = pd.read_csv(Path(root) / "common_rate" / "common_rate.csv")
    out = []
    for setting, rules in (("rate 1", COMMON), ("own count", OWN)):
        for rule, name in rules:
            cells = [name]
            for planned, *new in FAMILY:
                p, q = common_row(d, setting, rule, planned), [common_row(d, setting, rule, s) for s in new]
                cells += [ci(p["diff"], p.lo, p.hi) + few(p.cities), f"{int(p.slower)}/{int(p.faster)}",
                          ", ".join(num(x["diff"], 2, True) + few(x.cities) for x in q)]
            out.append(" & ".join(cells) + "\\\\")
    return out


def chance_rows(root):
    d = pd.read_csv(Path(root) / "common_rate" / "random_alarms.csv")
    out = []
    for setting, rules in (("tuned", (("ears_c1", "EARS C1"),) + COMMON), ("own count", OWN)):
        for rule, name in rules:
            cells = [name]
            for sim in (1, 2):
                x = d[(d.setting == setting) & (d.rule == rule) & (d.simulator == sim)]
                assert len(x) == 1
                x = x.iloc[0]
                cells += [num(x.sensitivity) + few(x.cities), num(x.sensitivity_random), num(x.delay), num(x.delay_random), str(int(x.cities_later))]
            out.append(" & ".join(cells) + "\\\\")
    return out


DESIGN = [(s, c, p) for s in (1, 2) for c in ("cells", "residents", "epidemics") for p in ("spread", "within_200m")]


def design_rows(root):
    d = pd.read_csv(Path(root) / "common_rate" / "outbreak_design.csv")
    d = d[d.baseline == "full"].set_index(["comparison", "rule", "simulator", "centre", "placement"])
    out = []
    for comparison, rules in (("ceiling 1", COMMON[:-1]), ("rate 1", COMMON[:-1]), ("own count", OWN)):
        for rule, name in rules:
            cells = [name]
            for key in DESIGN:
                x = d.loc[(comparison, rule, *key)]
                assert x.cities == 12 or (comparison == "ceiling 1" and rule in ("ears_c3", "rate_per_100k") and x.cities >= 10)
                cells.append(num(x["diff"], 2, True) + ("$^{*}$" if x.lo <= 0 <= x.hi else ""))
            out.append(" & ".join(cells) + "\\\\")
    return out


if __name__ == "__main__":
    root = sys.argv[1]
    for title, rows in (("Table 6", own_count_rows(root)), ("Table 15", table_f(root)),
                        ("Table 16", table_g(root)), ("Table 17", table_h(root))):
        print(f"%%% {title}")
        print("\n".join(rows))
        print()
    print("%%% median true cases per epidemic cell-year without the gradient:", epidemic_sizes(root))
    for title, f in (("Table 7", share_rows), ("Table 9", ceiling_rows), ("Table 10", equal_rows),
                     ("Table 11", chance_rows), ("Table 12", design_rows), ("Table 20", replication_rows)):
        try:
            rows = f(root)
        except FileNotFoundError as e:
            rows = [f"%%% not available: {e}"]
        print(f"%%% {title}")
        print("\n".join(rows))
        print()
