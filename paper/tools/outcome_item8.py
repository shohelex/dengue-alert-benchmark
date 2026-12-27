import sys, statistics
from pathlib import Path
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
F = repo / "prototype/outputs/final"; P = F / "posthoc_laptop"
SIMS = {"simulator 1": [("planned (20261020)", F / "A_main_eps1.5/denguesim"), ("seed 20261021", P / "rep_large_s20261021"), ("seed 20261022", P / "rep_large_s20261022")],
        "simulator 2": [("planned (7001)", F / "A_main_eps1.5/renewal"), ("seed 7002", P / "rep_renewal_s7002"), ("seed 7003", P / "rep_renewal_s7003")]}
COMPS = [(r, n, "paired_cf_vs_reference.csv") for r, n in mr.RQ1_RULES if r != "ears_c1"] + [(r, n, "paired_cf_vs_central_z.csv") for r, n in mr.RQ4_MODES]
def sign(p): return "+" if p["lo"] > 0 else ("-" if p["hi"] < 0 else "0")
def fmt(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}]"
print("(a) pooled paired difference at the ceiling of 1, per dataset; replicated = every new dataset has the planned sign class (+, -, or 0 = interval includes zero)")
rep_sim, verdict_rows = {}, []
for r, name, f in COMPS:
    line = [f"{name:24s}"]; ok_all = {}
    for sim, ds in SIMS.items():
        ps = [mr.pooled_pairs(d / f, r) for _, d in ds]
        planned = sign(ps[0]); ok = all(sign(p) == planned for p in ps[1:])
        ok_all[sim] = (planned, ok)
        sd = statistics.stdev([p["mean"] for p in ps]); mcse = statistics.mean([(p["hi"] - p["lo"]) / 3.92 for p in ps])
        line.append(f"{sim}: " + " | ".join(fmt(p) for p in ps) + f"  planned {planned}, replicated {'yes' if ok else 'NO'}; SD over datasets {sd:.3f} vs MCSE {mcse:.3f}")
    s1, s2 = ok_all["simulator 1"][0], ok_all["simulator 2"][0]
    verdict = ("superior" if s1 == s2 == "-" else "inferior" if s1 == s2 == "+" else "undetermined (opposite signs)" if {s1, s2} == {"+", "-"} else "not shown different")
    rep = ok_all["simulator 1"][1] and ok_all["simulator 2"][1]
    verdict_rows.append((name, verdict, rep))
    print("\n  ".join(line))
print("\nVerdicts of the plan's two-simulator rule (against EARS C1 for RQ1, against fed_central_z for RQ4) and whether both simulators' results replicate:")
for name, v, rep in verdict_rows: print(f"  {name:24s} {v:32s} replicated: {'yes' if rep else 'NO'}")
print(f"  replicated: {sum(r for _, _, r in verdict_rows)} of {len(verdict_rows)}")
print("\n(b) count rules: difference against EARS C1 at the planned share and at 0.1239 per person-year")
pairs_b = {"7001": (F / "A_main_eps1.5/renewal", P / "dengue_share"), "7002": (P / "rep_renewal_s7002", P / "rep_renewal_s7002_ofi0.1239"),
           "7003": (P / "rep_renewal_s7003", P / "rep_renewal_s7003_ofi0.1239")}
cell = {}
for seed, (d0, d1) in pairs_b.items():
    for r in ("fixed_count_7d", "fixed_count_14d"):
        p0, p1 = mr.pooled_pairs(d0 / "paired_cf_vs_reference.csv", r), mr.pooled_pairs(d1 / "paired_cf_vs_reference.csv", r)
        e0 = mr.pooled_abs(d0 / "cross_fitted.csv", "ears_c1", "main"); e1 = mr.pooled_abs(d1 / "cross_fitted.csv", "ears_c1", "main")
        a0 = mr.pooled_abs(d0 / "cross_fitted.csv", r, "main"); a1 = mr.pooled_abs(d1 / "cross_fitted.csv", r, "main")
        holds = p1["mean"] > p0["mean"] and p1["lo"] > p0["hi"]
        if seed != "7001": cell[(seed, r)] = holds
        print(f"  seed {seed} {r}: {fmt(p0)} -> {fmt(p1)}; change {p1['mean'] - p0['mean']:+.2f} = rule {a1['mean_delay_penalised'] - a0['mean_delay_penalised']:+.2f}"
              f" + EARS C1 {e0['mean_delay_penalised'] - e1['mean_delay_penalised']:+.2f} (EARS C1 false alarms {e0['false_alarms_per_cell_year']:.2f} -> {e1['false_alarms_per_cell_year']:.2f}); holds: {holds}")
seeds, rules = ("7002", "7003"), ("fixed_count_7d", "fixed_count_14d")
if all(cell.values()): rb = "REPLICATED"
elif any(all(cell[(s, r)] for r in rules) for s in seeds) or any(all(cell[(s, r)] for s in seeds) for r in rules): rb = "PARTLY REPLICATED"
elif sum(cell.values()) == 0: rb = "NOT REPLICATED"
else: rb = "NOT REPLICATED (literal reading; holds in some cells: " + ", ".join(f"{s}/{r}" for (s, r), v in cell.items() if v) + ")"
print("READING (b):", rb)
import tempfile, pandas as pd
tmp = Path(tempfile.mkdtemp())
print("\n(a') simulator 1, all three datasets pooled over 11 cities (no Barishal)")
n_rep = 0
for r, name, f in COMPS:
    ps = []
    for i, (_, d) in enumerate(SIMS["simulator 1"]):
        x = pd.read_csv(d / f); x = x[x["city"] != "barishal"]
        q = tmp / f"{i}_{f}"; x.to_csv(q, index=False); ps.append(mr.pooled_pairs(q, r))
    planned = sign(ps[0]); ok = all(sign(p) == planned for p in ps[1:]); n_rep += ok
    print(f"  {name:24s} " + " | ".join(fmt(p) + f" n={p['cities']}" for p in ps) + f"  planned {planned}, replicated {'yes' if ok else 'NO'}")
print(f"  replicated on simulator 1 over 11 cities: {n_rep} of {len(COMPS)}")
