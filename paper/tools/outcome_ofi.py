import sys
from pathlib import Path
import numpy as np, pandas as pd
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
runs = {"sim1": repo / "prototype/outputs/final/A_main_eps1.5/denguesim",
        "sim2": repo / "prototype/outputs/final/A_main_eps1.5/renewal",
        "sim2_ofi": repo / "prototype/outputs/final/posthoc_laptop/dengue_share"}
def fmt(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}] {p['slower']}/{p['faster']} (n={p['cities']})"
print("RQ1, paired cross-fitted difference in penalised delay vs EARS C1, ceiling 1 (slower/faster cities)")
res = {}
for rule, name in mr.RQ1_RULES:
    row = [f"{name:22s}"]
    for g, d in runs.items():
        a = mr.pooled_abs(d / "cross_fitted.csv", rule, "main")
        p = mr.pooled_pairs(d / "paired_cf_vs_reference.csv", rule) if rule != "ears_c1" else None
        res[(g, rule)] = (a, p)
        s = f"d={a['mean_delay_penalised']:.2f} se={a['sensitivity']:.3f} fa={a['false_alarms_per_cell_year']:.2f} ppv={a['ppv']:.3f}"
        row.append(f"{g}: {s}" + (f" | {fmt(p)}" if p else ""))
    print("\n   ".join(row))
print("\nRQ4, paired cross-fitted difference vs the normal test without noise (fed_central_z), ceiling 1")
for rule, name in mr.RQ4_MODES:
    row = [f"{name:22s}"]
    for g, d in runs.items():
        a = mr.pooled_abs(d / "cross_fitted.csv", rule, "federated")
        p = mr.pooled_pairs(d / "paired_cf_vs_central_z.csv", rule)
        s = f"d={a['mean_delay_penalised']:.2f} se={a['sensitivity']:.3f} fa={a['false_alarms_per_cell_year']:.2f}" if a else "--"
        row.append(f"{g}: {s}" + (f" | {fmt(p)}" if p else ""))
    print("\n   ".join(row))
a = mr.pooled_abs(runs["sim2_ofi"] / "cross_fitted.csv", "fed_central_z", "federated")
print("fed_central_z sim2_ofi:", {k: round(v, 3) for k, v in a.items()} if a else None)
c = pd.read_csv(repo / "prototype/outputs/final/posthoc_laptop/amoc/renewal_ofi0.1239/ceilings.csv")
c = c[c["ceiling"] == 1.0]
worst, n, bad = 0.0, 0, []
for _, r in c.iterrows():
    if not isinstance(r.get("reference"), str): continue
    f = "paired_cf_vs_reference.csv" if r["family"] == "main" else "paired_cf_vs_central_z.csv"
    p = mr.pooled_pairs(runs["sim2_ofi"] / f, r["rule"])
    if p is None: bad.append(r["rule"]); continue
    n += 1
    for k, kk in (("mean", "diff_mean"), ("lo", "diff_lo"), ("hi", "diff_hi")):
        worst = max(worst, abs(p[k] - r[kk]) / max(abs(p[k]), 1e-300))
    if (p["slower"], p["faster"], p["cities"]) != (r["cities_slower"], r["cities_faster"], r["pair_cities"]): bad.append((r["rule"], "counts"))
print(f"\ncross-check, tabulate_amoc ceiling 1 vs make_results pooling on the new run: {n} pairs, largest relative difference {worst:.2e}, problems {bad}")
p7, p14 = res[("sim2_ofi", "fixed_count_7d")][1], res[("sim2_ofi", "fixed_count_14d")][1]
q7, q14 = res[("sim2", "fixed_count_7d")][1], res[("sim2", "fixed_count_14d")][1]
if p7["lo"] > 0 and p14["lo"] > 0: reading = "SUPPORTED"
elif p7["mean"] > q7["mean"] and p14["mean"] > q14["mean"]: reading = "PARTLY SUPPORTED"
else: reading = "NOT SUPPORTED"
print(f"count 7d: final {q7['mean']:+.3f} -> new {p7['mean']:+.3f} [{p7['lo']:+.3f}, {p7['hi']:+.3f}]")
print(f"count 14d: final {q14['mean']:+.3f} -> new {p14['mean']:+.3f} [{p14['lo']:+.3f}, {p14['hi']:+.3f}]")
print("READING:", reading)
