import sys
from pathlib import Path
import pandas as pd
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
P = repo / "prototype/outputs/final/posthoc_laptop"
lv = [("54.8%", "renewal", repo / "prototype/outputs/final/A_main_eps1.5/renewal"), ("46.1%", "renewal_ofi0.0854", P / "dengue_share_ofi0.0854"),
      ("37.1%", "renewal_ofi0.1239", P / "dengue_share"), ("30.1%", "renewal_ofi0.1697", P / "dengue_share_ofi0.1697")]
RULES = (("fixed_count_7d", "Count in 7 days"), ("fixed_count_14d", "Count in 14 days"))
pp = {(lab, r): mr.pooled_pairs(d / "paired_cf_vs_reference.csv", r) for lab, _, d in lv for r, _ in RULES}
ab = {(lab, r): mr.pooled_abs(d / "cross_fitted.csv", r, "main") for lab, _, d in lv for r in ("ears_c1", "fixed_count_7d", "fixed_count_14d")}
fz = {(lab, r): (mr.pooled_abs(d / "cross_fitted.csv", r, "federated"), mr.pooled_pairs(d / "paired_cf_vs_central_z.csv", r) if r != "fed_central_z" else None)
      for lab, _, d in lv for r in ("fed_central_z", "fed_secagg_dp", "fed_local_dp")}
def pr(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}]; {p['slower']}/{p['faster']}"
def a3(a): return f"{a['mean_delay_penalised']:.2f}; {a['sensitivity']:.2f}; {a['false_alarms_per_cell_year']:.2f}"
steps = {}
for r, _ in RULES:
    steps[r] = [(l1, l2, pp[(l2, r)]["mean"] > pp[(l1, r)]["mean"] and pp[(l2, r)]["lo"] > pp[(l1, r)]["hi"]) for (l1, _, _), (l2, _, _) in zip(lv, lv[1:])]
sup = all(ok for r, _ in RULES for _, _, ok in steps[r])
part = all(pp[("30.1%", r)]["mean"] > pp[("54.8%", r)]["mean"] for r, _ in RULES)
reading = "supported" if sup else ("partly supported" if part else "not supported")
L = []
w = L.append
w("# Share of case reports that are dengue: the second simulator at four shares (post hoc, 26-27 December 2026)\n")
w("Design: `prototype/cloud/README.md`, item 6, added at 22:56 on 26 December after the result of")
w("item 5 and before its own code and runs; committed in `d223167` before the runs (SHA-256 of the item in `RUN_LOG.md`;")
w("rechecked, unchanged). Second simulator only. Tables generated from the CSV files with the paper's pooling over cities")
w("(`paper/tools/make_results.py`) and `tabulate_amoc.py`; only the realised shares and run facts are quoted from")
w("`RUN_LOG.md`. The intervals are Monte Carlo intervals over the 100 seeds of one simulated dataset per share; they do")
w("not cover the variation between datasets, or uncertainty about the simulator.\n")
w("## Run\n")
w("- Datasets `renewal_ofi0.0854` and `renewal_ofi0.1697` (seed 7001; other febrile illness 0.0854 and 0.1697 per")
w("  person-year): realised 46.1% of 261,643 case reports dengue (citizen stream 13.8%, facility 81.8%) and 30.1% of")
w("  401,448 (7.6%, 69.1%); `latent_cell_week` and `cells.csv` equal to the final run's (`RUN_LOG.md`, 22:58).")
w("- Family A, 1,200 jobs per dataset, `run_benchmark_counted.py` of `b1a682e`: 364 jobs of `renewal_ofi0.0854` on the")
w("  laptop (26-27 December), the other 2,036 on the four large university VMs (27 December, 17:27-18:29); a VM rerun of")
w("  two laptop jobs was byte-identical. None failed; no error or warning in the job logs; 9,600 output files per")
w("  dataset; the manifests carry commit `b1a682e` and the item 6 status label.")
w("- `aggregate_benchmark.py` -> `dengue_share_ofi0.0854/`, `dengue_share_ofi0.1697/`; `tabulate_amoc.py` ->")
w("  `amoc/renewal_ofi0.0854/`, `amoc/renewal_ofi0.1697/`. At the ceiling of 1 the second equals the paper's pooling of the")
w("  first (13 paired differences each, largest relative difference 0). An independent recomputation with the csv")
w("  module only gave the same pooled differences and intervals.\n")
w("## Outcome at the planned ceiling (1 false alarm per cell-year)\n")
w("Each cell: paired cross-fitted difference in penalised delay against EARS C1, weeks [95% interval]; cities slower/faster")
w("(own interval excludes zero). Second line: the rule's delay; sensitivity; false alarms per cell-year.\n")
w("| Share of case reports that are dengue | " + " | ".join(n for _, n in RULES) + " | EARS C1 |")
w("|---|---|---|---|")
for lab, f, _ in lv:
    w(f"| {lab} (`{f}`) | " + " | ".join(f"{pr(pp[(lab, r)])}<br>{a3(ab[(lab, r)])}" for r, _ in RULES) + f" | reference<br>{a3(ab[(lab, 'ears_c1')])} |")
w("")
w(f"**Reading (design item 6): {reading}.** Steps (the difference rises and the 95% intervals of neighbouring shares do not overlap):")
for r, n in RULES:
    w(f"- {n}: " + "; ".join(f"{l1} -> {l2} {'yes' if ok else 'no'}" for l1, l2, ok in steps[r]) + ".")
w("- Both count rules are higher at 30.1% than at 54.8%, which makes the reading at least partly supported.\n")
w("Reported without a reading:\n")
for r, n in RULES:
    above = [lab for lab, _, _ in lv if pp[(lab, r)]["lo"] > 0]
    w(f"- {n}: highest share at which the pooled interval lies above zero: {above[0] if above else 'none'}.")
e0 = ab[("54.8%", "ears_c1")]["mean_delay_penalised"]
w("- Split of each change from the final run into the rule's own delay and EARS C1's (12 cities in every pool, so the")
w("  split is exact):\n")
w("| Share | Rule | Change in the difference | Rule slower by | EARS C1 faster by | EARS C1 share |")
w("|---|---|---|---|---|---|")
for lab, _, _ in lv[1:]:
    for r, n in RULES:
        dr = ab[(lab, r)]["mean_delay_penalised"] - ab[("54.8%", r)]["mean_delay_penalised"]; de = e0 - ab[(lab, "ears_c1")]["mean_delay_penalised"]
        w(f"| {lab} | {n} | {pp[(lab, r)]['mean'] - pp[('54.8%', r)]['mean']:+.2f} | {dr:+.2f} | {de:+.2f} | {de / (dr + de):.0%} |")
w("")
w("## Four ceilings (descriptive)\n")
w("Paired difference against EARS C1 [95% interval] (false alarms per cell-year the rule reached); EARS C1's own false")
w("alarms in the last rows.\n")
C = {lab: pd.read_csv(P / "amoc" / f / "ceilings.csv") for lab, f, _ in lv}
w("| Rule, share | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 |")
w("|---|---|---|---|---|")
for r, n in RULES + (("ears_c1", "EARS C1"),):
    for lab, _, _ in lv:
        c = C[lab][C[lab]["rule"] == r].sort_values("ceiling")
        cells = [(f"{x.diff_mean:+.2f} [{x.diff_lo:+.2f}, {x.diff_hi:+.2f}] ({x.false_alarms_per_cell_year:.2f})" if r != "ears_c1"
                  else f"delay {x.mean_delay_penalised:.2f} ({x.false_alarms_per_cell_year:.2f})") for x in c.itertuples()]
        w(f"| {n}, {lab} | " + " | ".join(cells) + " |")
w("")
w("## Facility stream (RQ4, ceiling 1, reported without a reading)\n")
w("| Share | Normal test without noise: delay; sensitivity; false alarms | Secure aggregation + DP vs it | Local DP vs it |")
w("|---|---|---|---|")
for lab, _, _ in lv:
    a = fz[(lab, "fed_central_z")][0]
    w(f"| {lab} | {a3(a)} | {pr(fz[(lab, 'fed_secagg_dp')][1])} | {pr(fz[(lab, 'fed_local_dp')][1])} |")
w("")
w("## Notes\n")
w("- At 46.1% both count rules are already slower than EARS C1; the change of sign lies between 54.8% and 46.1%.")
w("- The count in 7 days is less slow at 30.1% than at 37.1%; at 30.1% its cross-fitted threshold reached more false")
w("  alarms (see the false-alarm columns). Single datasets per share: the steps mix the effect of the share with the")
c37, c30 = fz[("37.1%", "fed_central_z")][0], fz[("30.1%", "fed_central_z")][0]
w("  variation between datasets and the jumps of the threshold grid. The reference of RQ4 shows the size of that")
w(f"  variation: it is {c37['mean_delay_penalised'] - c30['mean_delay_penalised']:.2f} weeks faster at 30.1% than at 37.1% (false alarms {c30['false_alarms_per_cell_year']:.2f} against {c37['false_alarms_per_cell_year']:.2f}), although")
w("  fewer dengue reports in the facility stream should not make it faster.")
w("- On the final run the count rules are faster than EARS C1 only at the ceiling of 1 (`RESULTS_amoc.md`); at the")
w("  other three ceilings they are slower at every share.")
(P / "RESULTS_dengue_share_gradient.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
print("written; reading:", reading)
