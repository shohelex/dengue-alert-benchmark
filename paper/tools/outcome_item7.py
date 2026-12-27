import sys
from pathlib import Path
import pandas as pd
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
F = repo / "prototype/outputs/final"
runs = {"archived": F / "A_main_eps1.5/denguesim", "regen": F / "posthoc_laptop/sim1_large",
        "ofi": F / "posthoc_laptop/sim1_large_ofi0.1453"}
for f in sorted(p.name for p in runs["archived"].glob("*.csv")):
    a, b = pd.read_csv(runs["archived"] / f), pd.read_csv(runs["regen"] / f)
    same = a.shape == b.shape and list(a.columns) == list(b.columns)
    if same:
        num = a.select_dtypes("number").columns
        same = a.drop(columns=num).equals(b.drop(columns=num)) and ((a[num] - b[num]).abs().max().max() if len(num) else 0) <= 1e-12 * max(1, a[num].abs().max().max() if len(num) else 1)
    print(f"regenerated vs archived {f}: {'identical' if same else 'DIFFERENT'} ({a.shape} vs {b.shape})")
def fmt(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}] {p['slower']}/{p['faster']} (n={p['cities']})"
RULES = ("fixed_count_7d", "fixed_count_14d")
print("\nRQ1, paired cross-fitted difference in penalised delay vs EARS C1, ceiling 1 (slower/faster cities)")
res = {}
for rule, name in mr.RQ1_RULES:
    for g in ("regen", "ofi"):
        a = mr.pooled_abs(runs[g] / "cross_fitted.csv", rule, "main")
        p = mr.pooled_pairs(runs[g] / "paired_cf_vs_reference.csv", rule) if rule != "ears_c1" else None
        res[(g, rule)] = (a, p)
        print(f"{name:22s} {g:6s} d={a['mean_delay_penalised']:.3f} sens={a['sensitivity']:.3f} fa={a['false_alarms_per_cell_year']:.3f} ppv={a['ppv']:.3f}"
              + (f" | {fmt(p)}" if p else ""))
print("\nRQ4, paired cross-fitted difference vs fed_central_z, ceiling 1")
for rule, name in mr.RQ4_MODES:
    for g in ("regen", "ofi"):
        a = mr.pooled_abs(runs[g] / "cross_fitted.csv", rule, "federated")
        p = mr.pooled_pairs(runs[g] / "paired_cf_vs_central_z.csv", rule)
        s = f"d={a['mean_delay_penalised']:.3f} sens={a['sensitivity']:.3f} fa={a['false_alarms_per_cell_year']:.3f}" if a else "--"
        print(f"{name:22s} {g:6s} {s}" + (f" | {fmt(p)}" if p else ""))
for g, folder in (("regen", "large"), ("ofi", "large_ofi0.1453")):
    c = pd.read_csv(F / f"posthoc_laptop/amoc/{folder}/ceilings.csv"); c = c[c["ceiling"] == 1.0]
    worst, n, bad = 0.0, 0, []
    for _, r in c.iterrows():
        if not isinstance(r.get("reference"), str): continue
        f = "paired_cf_vs_reference.csv" if r["family"] == "main" else "paired_cf_vs_central_z.csv"
        p = mr.pooled_pairs(runs[g] / f, r["rule"])
        if p is None: bad.append(r["rule"]); continue
        n += 1
        for k, kk in (("mean", "diff_mean"), ("lo", "diff_lo"), ("hi", "diff_hi")):
            worst = max(worst, abs(p[k] - r[kk]) / max(abs(p[k]), 1e-300))
        if (p["slower"], p["faster"], p["cities"]) != (r["cities_slower"], r["cities_faster"], r["pair_cities"]): bad.append((r["rule"], "counts"))
    print(f"cross-check {folder}: tabulate_amoc ceiling 1 vs make_results, {n} pairs, largest relative difference {worst:.2e}, problems {bad}")
q = {r: res[("regen", r)][1] for r in RULES}; p = {r: res[("ofi", r)][1] for r in RULES}
for r in RULES:
    print(f"{r}: regenerated large {q[r]['mean']:+.3f} [{q[r]['lo']:+.3f}, {q[r]['hi']:+.3f}] -> large_ofi0.1453 {p[r]['mean']:+.3f} [{p[r]['lo']:+.3f}, {p[r]['hi']:+.3f}]")
if all(p[r]["hi"] < 0 for r in RULES): reading = "SUPPORTED"
elif all(p[r]["mean"] < q[r]["mean"] for r in RULES): reading = "PARTLY SUPPORTED"
else: reading = "NOT SUPPORTED"
print("READING (item 7):", reading)
e0 = res[("regen", "ears_c1")][0]["mean_delay_penalised"]; e1 = res[("ofi", "ears_c1")][0]["mean_delay_penalised"]
for r in RULES:
    dr = res[("ofi", r)][0]["mean_delay_penalised"] - res[("regen", r)][0]["mean_delay_penalised"]; de = e0 - e1
    n_ok = p[r]["cities"] == 12 and q[r]["cities"] == 12
    print(f"split {r}: change {p[r]['mean'] - q[r]['mean']:+.3f} = rule {dr:+.3f} + EARS C1 {de:+.3f} (EARS C1 delay {e0:.3f} -> {e1:.3f})"
          + ("" if n_ok else "  [fewer than 12 cities: split not exact]"))
