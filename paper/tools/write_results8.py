import statistics
import sys
import tempfile
from pathlib import Path

import pandas as pd

repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr

F = repo / "prototype/outputs/final"; P = F / "posthoc_laptop"
SIMS = {"Simulator 1": [("planned, seed 20261020", F / "A_main_eps1.5/denguesim"), ("seed 20261021", P / "rep_large_s20261021"),
                        ("seed 20261022", P / "rep_large_s20261022")],
        "Simulator 2": [("planned, seed 7001", F / "A_main_eps1.5/renewal"), ("seed 7002", P / "rep_renewal_s7002"),
                        ("seed 7003", P / "rep_renewal_s7003")]}
COMPS = [(r, n.replace("{,}", ","), "paired_cf_vs_reference.csv") for r, n in mr.RQ1_RULES if r != "ears_c1"] + \
        [(r, n, "paired_cf_vs_central_z.csv") for r, n in mr.RQ4_MODES]


def sign(p): return "+" if p["lo"] > 0 else ("-" if p["hi"] < 0 else "0")
def fmt(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}]" + ("" if p["cities"] == 12 else f" (n={p['cities']})")
def mcse(p): return (p["hi"] - p["lo"]) / 3.92


L = []; w = L.append
w("# Independent datasets of both simulators (post hoc, design item 8, 27 December 2026)\n")
w("Design: `prototype/cloud/README.md`, item 8, written at 18:44 after the result of item 6 and before any result of item 7")
w("and before its own code and runs; committed in `4c12a90` (18:45:36) before its code ran. Tables generated from the CSV")
w("files with the paper's pooling over cities (`paper/tools/make_results.py`); run facts and realised shares are quoted")
w("from `RUN_LOG.md`. Intervals: Monte Carlo over the 100 seeds of each dataset.\n")
w("## Outcome (a): the planned comparisons on each dataset (ceiling of 1 false alarm per cell-year)\n")
w("Each cell: pooled paired difference in penalised mean delay (weeks) [95% interval]; n = cities pooled if fewer than 12.")
w("Replicated: every new dataset has the planned sign class (+, - or 0 = interval includes zero). SD: standard")
w("deviation of the three pooled differences of a simulator; MCSE: mean Monte Carlo standard error of the three.\n")
rows, verdicts = [], []
for r, name, f in COMPS:
    out = {}
    for sim, ds in SIMS.items():
        ps = [mr.pooled_pairs(d / f, r) for _, d in ds]
        planned = sign(ps[0]); ok = all(sign(p) == planned for p in ps[1:])
        out[sim] = (ps, planned, ok, statistics.stdev([p["mean"] for p in ps]), statistics.mean([mcse(p) for p in ps]))
    rows.append((name, out))
    s1, s2 = out["Simulator 1"][1], out["Simulator 2"][1]
    v = ("faster on both" if s1 == s2 == "-" else "slower on both" if s1 == s2 == "+" else
         "opposite directions" if {s1, s2} == {"+", "-"} else "not determined")
    verdicts.append((name, v, out["Simulator 1"][2] and out["Simulator 2"][2]))
for sim in SIMS:
    w(f"### {sim}\n")
    w("| Comparison | " + " | ".join(n for n, _ in SIMS[sim]) + " | Planned sign | Replicated | SD / MCSE |")
    w("|---|---|---|---|---|---|---|")
    for name, out in rows:
        ps, planned, ok, sd, mc = out[sim]
        w(f"| {name} | " + " | ".join(fmt(p) for p in ps) + f" | {planned} | {'yes' if ok else '**no**'} | {sd:.3f} / {mc:.3f} ({sd / mc:.0f}x) |")
    w("")
w("### Verdicts of the plan's two-simulator rule\n")
w("RQ1 against EARS C1, RQ4 against the normal test without noise. A verdict is replicated when the results behind it")
w("replicate on both simulators.\n")
w("| Comparison | Planned verdict | Replicated |")
w("|---|---|---|")
for name, v, ok in verdicts:
    w(f"| {name} | {v} | {'yes' if ok else '**no**'} |")
n_rep = sum(ok for _, _, ok in verdicts)
w(f"\n**Reading (a): {n_rep} of {len(verdicts)} planned verdicts replicated**; simulator 1 alone "
  f"{sum(out['Simulator 1'][2] for _, out in rows)} of {len(rows)}, simulator 2 alone {sum(out['Simulator 2'][2] for _, out in rows)} of {len(rows)}.\n")
ratios = [out[s][3] / out[s][4] for _, out in rows for s in SIMS]
w(f"SD over datasets against MCSE: median {statistics.median(ratios):.0f} times, range {min(ratios):.0f} to {max(ratios):.0f} times.\n")

w("### Reported beside (a): sensitivity and false alarms per cell-year on each dataset\n")
w("Cross-fitted thresholds, pooled over the cities with a threshold under the ceiling (n if fewer than 12). Cell: sensitivity")
w("(%) / false alarms per cell-year.\n")
ABS = [(r, n.replace("{,}", ",")) for r, n in mr.RQ1_RULES] + [("fed_central_z", "Normal test, no noise (RQ4 reference)")] + list(mr.RQ4_MODES)
for sim in SIMS:
    w(f"#### {sim}\n")
    w("| Rule | " + " | ".join(n for n, _ in SIMS[sim]) + " |")
    w("|---|---|---|---|")
    for r, name in ABS:
        cells = []
        for _, d in SIMS[sim]:
            a = mr.pooled_abs(d / "cross_fitted.csv", r, "federated" if r.startswith("fed_") else "main")
            cells.append("--" if a is None else f"{100 * a['sensitivity']:.0f} / {a['false_alarms_per_cell_year']:.2f}"
                         + ("" if a["cities"] == 12 else f" (n={a['cities']})"))
        w(f"| {name} | " + " | ".join(cells) + " |")
    w("")

w("### Sensitivity analysis fixed with the deviation: simulator 1 pooled over the same 11 cities (no Barishal)\n")
w("| Comparison | " + " | ".join(n for n, _ in SIMS["Simulator 1"]) + " | Planned sign | Replicated |")
w("|---|---|---|---|---|---|")
tmp = Path(tempfile.mkdtemp()); n11 = 0
for r, name, f in COMPS:
    ps = []
    for i, (_, d) in enumerate(SIMS["Simulator 1"]):
        x = pd.read_csv(d / f); x = x[x["city"] != "barishal"]; q = tmp / f"{i}_{f}"; x.to_csv(q, index=False)
        ps.append(mr.pooled_pairs(q, r))
    planned = sign(ps[0]); ok = all(sign(p) == planned for p in ps[1:]); n11 += ok
    w(f"| {name} | " + " | ".join(fmt(p) for p in ps) + f" | {planned} | {'yes' if ok else '**no**'} |")
w(f"\nReplicated on simulator 1 over 11 cities: {n11} of {len(COMPS)}.\n")

w("## Outcome (b): the count rules at 37% dengue on the new datasets of simulator 2\n")
w("| Seed | Rule | Planned share | At 0.1239 per person-year | Change = rule + EARS C1 | Higher, intervals apart |")
w("|---|---|---|---|---|---|")
pairs_b = {"7001 (item 5)": (F / "A_main_eps1.5/renewal", P / "dengue_share"), "7002": (P / "rep_renewal_s7002", P / "rep_renewal_s7002_ofi0.1239"),
           "7003": (P / "rep_renewal_s7003", P / "rep_renewal_s7003_ofi0.1239")}
cell = {}
for seed, (d0, d1) in pairs_b.items():
    e0 = mr.pooled_abs(d0 / "cross_fitted.csv", "ears_c1", "main"); e1 = mr.pooled_abs(d1 / "cross_fitted.csv", "ears_c1", "main")
    for r, n in (("fixed_count_7d", "Count in 7 days"), ("fixed_count_14d", "Count in 14 days")):
        p0, p1 = mr.pooled_pairs(d0 / "paired_cf_vs_reference.csv", r), mr.pooled_pairs(d1 / "paired_cf_vs_reference.csv", r)
        a0 = mr.pooled_abs(d0 / "cross_fitted.csv", r, "main"); a1 = mr.pooled_abs(d1 / "cross_fitted.csv", r, "main")
        holds = p1["mean"] > p0["mean"] and p1["lo"] > p0["hi"]
        if not seed.startswith("7001"):
            cell[(seed, r)] = holds
        w(f"| {seed} | {n} | {fmt(p0)} | {fmt(p1)} | {p1['mean'] - p0['mean']:+.2f} = {a1['mean_delay_penalised'] - a0['mean_delay_penalised']:+.2f} "
          f"+ {e0['mean_delay_penalised'] - e1['mean_delay_penalised']:+.2f} (EARS C1 at {e0['false_alarms_per_cell_year']:.2f} -> {e1['false_alarms_per_cell_year']:.2f}) | {'yes' if holds else 'no'} |")
seeds, rules = ("7002", "7003"), ("fixed_count_7d", "fixed_count_14d")
if all(cell.values()):
    rb = "replicated"
elif any(all(cell[(s, r)] for r in rules) for s in seeds) or any(all(cell[(s, r)] for s in seeds) for r in rules):
    rb = "partly replicated"
else:
    rb = "not replicated"
w(f"\n**Reading (b): {rb}.**\n")
out_p = P / "RESULTS_replication.md"
out_p.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
print(f"written {out_p}; reading (a) {n_rep}/{len(verdicts)}; reading (b) {rb}")
