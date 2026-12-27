import pathlib
import sys

import numpy as np
import pandas as pd
from scipy import stats

root = pathlib.Path(sys.argv[1]) / "A_main_eps1.5"
RULES = [("ears_c1", "EARS C1 (reference)"), ("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100,000"),
         ("fixed_count_7d", "Count in 7 days"), ("fixed_count_14d", "Count in 14 days"),
         ("iedcr_500m_14d", "IEDCR rule (500 m)"), ("nea_150m_14d", "Singapore rule (150 m)"),
         ("rt_growth", "Growth (Rt)")]
FA = "false_alarms_per_cell_year_mean"
DELAY = "mean_delay_penalised_mean"

print("Table 5 (and the FA column of Table 4): thresholds chosen and false alarms per cell-year achieved")
for gen, name in (("denguesim", "Simulator 1"), ("renewal", "Simulator 2")):
    d = pd.read_csv(root / gen / "cross_fitted.csv")
    d = d[d["family"] == "main"]
    ref = d[d["rule"] == "ears_c1"].set_index("city")
    print(name)
    for rule, label in RULES:
        g = d[d["rule"] == rule].dropna(subset=[DELAY])
        cities = sorted(g["city"])
        missing = sorted(set(d["city"]) - set(cities))
        th = [float(v) for x in g["thresholds_chosen"] for v in str(x).split(";")]
        line = (f"  {label:24s} threshold {min(th):g}-{max(th):g}; false alarms {g[FA].mean():.2f} "
                f"({g[FA].min():.2f}-{g[FA].max():.2f}), {len(cities)} cities")
        if rule == "iedcr_500m_14d":
            line += f"; cities at 3 cases: {sum(str(x) == '3;3' for x in g['thresholds_chosen'])}"
        if missing:
            r = ref.loc[cities]
            line += f"; not reached in {', '.join(missing)}; EARS C1 over the same cities: FA {r[FA].mean():.2f}, delay {r[DELAY].mean():.2f}"
        print(line)

print()
print("Table 8: paired difference in delay against EARS C1, cities as the unit (95% t interval)")
for gen, name in (("denguesim", "Simulator 1"), ("renewal", "Simulator 2")):
    p = pd.read_csv(root / gen / "paired_cf_vs_reference.csv")
    p = p[(p["family"] == "main") & (p["reference"] == "ears_c1")]
    print(name)
    for rule, label in RULES[1:]:
        x = p.loc[p["rule"] == rule, "diff_mean"].dropna().to_numpy()
        n = len(x)
        m = x.mean()
        h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
        print(f"  {label:24s} {m:+.2f} [{m - h:+.2f}, {m + h:+.2f}], {n} cities")

print()
print("Table 10: real-data checks (epidemics, detected %, warned by onset %, alerts per unit-year before onset)")
for f, name in (("bangladesh_districts_summary.csv", "Bangladesh districts"), ("recife_neighbourhoods_summary.csv", "Recife neighbourhoods")):
    d = pd.read_csv(root.parent / "realcheck_threshold" / f)
    print(name)
    for _, r in d.iterrows():
        print(f"  {r['rule']:30s} {int(r['epidemics']):4d} {100 * r['detected_share']:4.0f} {100 * r['warned_by_onset_share']:4.0f} "
              f"{r['pre_onset_false_alarms_per_unit_year']:5.1f}")

print()
print("Replay (RQ2): zones; lead in weeks [95% interval], false alarms per zone-year of the community stream")
lead = pd.read_csv(root.parent / "side" / "replay" / "lead_by_participation.csv")
z = lead[lead["level"] == "zones"]
for scen in ("prompt_1_3d", "as_notified", "slow_3_7d"):
    for comp in ("hospital", "notified"):
        g = z[(z["scenario"] == scen) & (z["comparator"] == comp)]
        print(f"  {scen:12s} against {comp:8s} " + "; ".join(
            f"{100 * r['participation']:g}%: {r['lead_weeks']:+.1f} [{r['ci_low']:+.1f}, {r['ci_high']:+.1f}] FA {r['false_alarms_per_unit_year']:.2f}"
            for _, r in g.iterrows()))
city = lead[lead["level"] == "city"]
print("  city level: intervals above zero:", int((city["ci_low"] > 0).sum()), "of", len(city))
comp = pd.read_csv(root.parent / "side" / "replay" / "comparators.csv")
for _, r in comp.iterrows():
    print(f"  comparator {r['comparator']:8s} {r['level']:5s} false alarms {r['false_alarms_per_unit_year']:.2f}, "
          f"detected {100 * r['detected_share']:.0f}% of {int(r['epidemics'])} epidemics")
