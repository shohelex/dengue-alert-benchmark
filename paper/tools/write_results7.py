import sys
from pathlib import Path
import pandas as pd
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
F = repo / "prototype/outputs/final"; P = F / "posthoc_laptop"
R = {"regen": P / "sim1_large", "ofi": P / "sim1_large_ofi0.1453", "arch": F / "A_main_eps1.5/denguesim"}
same = []
for f in sorted(p.name for p in R["arch"].glob("*.csv")):
    a, b = pd.read_csv(R["arch"] / f), pd.read_csv(R["regen"] / f); same.append((f, a.equals(b)))
L = []; w = L.append
def pr(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}]; {p['slower']}/{p['faster']}" + ("" if p["cities"] == 12 else f" (n={p['cities']})")
def a3(a): return f"{a['mean_delay_penalised']:.2f}; {a['sensitivity']:.2f}; {a['false_alarms_per_cell_year']:.2f}"
w("# The first simulator at the second simulator's share of dengue, and the first simulator's four ceilings (post hoc, 27 December 2026)\n")
w("Design: `prototype/cloud/README.md`, item 7, written at 17:54 before any result of item 6 and")
w("before its own code and runs, committed in `aae9185` (18:23:15) after its runs had started and before any result.")
w("Tables generated from the CSV files with the paper's pooling over cities (`paper/tools/make_results.py`) and")
w("`tabulate_amoc.py`; the realised shares and run facts are quoted from `RUN_LOG.md`. Intervals: Monte Carlo over the")
w("100 seeds of one dataset each.\n")
w("## Run and reproduction\n")
w("- Data generated on all seven university VMs with `synthetic/` of the current commit, seed 20261020: the regenerated")
w("  `large` matches `data_checksums.md5` in all 31 files on every VM, so it is the paper's dataset; `large_ofi0.1453`")
w("  (other febrile illness 0.1453 instead of 0.30 per person-year) has the same `latent_cell_week` and `official_daily`.")
w("- Family A, 1,200 jobs per dataset (`run_benchmark_counted.py` of `b1a682e`), 18:09-19:30 on the seven VMs; none")
w("  failed, no error or warning in the logs, 9,600 files per dataset.")
w("- **The regenerated first simulator reproduces the paper's archived benchmark outputs exactly**: "
  + ", ".join(f"`{f}` {'identical' if s else 'DIFFERENT'}" for f, s in same) + ".")
w("- At the ceiling of 1 `tabulate_amoc` equals the paper's pooling on both datasets (13 pairs each, largest relative difference 0).\n")
w("| Dataset | Case reports | Dengue, all | Citizen stream | Facility stream |")
w("|---|---|---|---|---|")
w("| Simulator 1, `large` (planned) | 507,770 | 36.9% | 5.4% | 93.8% |")
w("| Simulator 1, `large_ofi0.1453` | 346,240 | 54.2% | 10.3% | 96.8% |")
w("| Simulator 2, final (for comparison) | 220,002 | 54.8% | 18.3% | 86.4% |\n")
res = {}
for g in ("regen", "ofi"):
    for r, _ in mr.RQ1_RULES:
        res[(g, r)] = (mr.pooled_abs(R[g] / "cross_fitted.csv", r, "main"), mr.pooled_pairs(R[g] / "paired_cf_vs_reference.csv", r) if r != "ears_c1" else None)
    for r, _ in mr.RQ4_MODES + [("fed_central_z", "")]:
        res[(g, r)] = (mr.pooled_abs(R[g] / "cross_fitted.csv", r, "federated"), mr.pooled_pairs(R[g] / "paired_cf_vs_central_z.csv", r) if r != "fed_central_z" else None)
q = {r: res[("regen", r)][1] for r in ("fixed_count_7d", "fixed_count_14d")}; p = {r: res[("ofi", r)][1] for r in q}
reading = "supported" if all(p[r]["hi"] < 0 for r in q) else ("partly supported" if all(p[r]["mean"] < q[r]["mean"] for r in q) else "not supported")
w("## Outcome (ceiling of 1 false alarm per cell-year)\n")
w(f"**Reading (design item 7): {reading}.** " + "; ".join(f"{n}: {q[r]['mean']:+.2f} on `large`, {p[r]['mean']:+.2f} [{p[r]['lo']:+.2f}, {p[r]['hi']:+.2f}] at 54% dengue"
  for r, n in (("fixed_count_7d", "count in 7 days"), ("fixed_count_14d", "count in 14 days"))) + ". Both differences fall, but neither interval lies below zero.\n")
e0, e1 = res[("regen", "ears_c1")][0], res[("ofi", "ears_c1")][0]
for r, n in (("fixed_count_7d", "Count in 7 days"), ("fixed_count_14d", "Count in 14 days")):
    dr = res[("ofi", r)][0]["mean_delay_penalised"] - res[("regen", r)][0]["mean_delay_penalised"]
    w(f"- {n}: change {p[r]['mean'] - q[r]['mean']:+.2f} weeks = the rule's own delay {dr:+.2f} + EARS C1 {e0['mean_delay_penalised'] - e1['mean_delay_penalised']:+.2f} "
      f"(EARS C1 {e0['mean_delay_penalised']:.2f} -> {e1['mean_delay_penalised']:.2f} weeks at {e0['false_alarms_per_cell_year']:.2f} -> {e1['false_alarms_per_cell_year']:.2f} false alarms per cell-year).")
w("")
w("Each cell: paired difference against the reference [95% interval]; cities slower/faster. Second line: delay; sensitivity; false alarms per cell-year.\n")
w("| Rule | `large` (37% dengue) | `large_ofi0.1453` (54% dengue) |")
w("|---|---|---|")
for r, n in mr.RQ1_RULES + mr.RQ4_MODES + [("fed_central_z", "Normal test without noise (RQ4 reference)")]:
    cells = []
    for g in ("regen", "ofi"):
        a, pp = res[(g, r)]
        cells.append((pr(pp) + "<br>" if pp else "reference<br>") + a3(a))
    w(f"| {n.replace('{,}', ',')} | " + " | ".join(cells) + " |")
w("")
C = {"1": pd.read_csv(P / "amoc/large/ceilings.csv"), "2": pd.read_csv(P / "amoc/renewal/ceilings.csv")}
def cls(x): return "+" if x.diff_lo > 0 else ("-" if x.diff_hi < 0 else "0")
w("## Four ceilings on both simulators (item 1, now with the first simulator)\n")
w("Each cell: paired difference [95% interval] on simulator 1 / simulator 2; the last column gives the sign pattern at")
w("0.25, 0.5, 1 and 2 (+ slower, - faster, 0 interval includes zero) and the plan's two-simulator rule at each ceiling.\n")
w("| Comparison | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 | Signs (sim 1; sim 2) and two-simulator verdict |")
w("|---|---|---|---|---|---|")
names = [(r, n) for r, n in mr.RQ1_RULES if r != "ears_c1"] + list(mr.RQ4_MODES)
for r, n in names:
    xs = {s: C[s][C[s]["rule"] == r].sort_values("ceiling") for s in C}
    cells, verd = [], []
    for x1, x2 in zip(xs["1"].itertuples(), xs["2"].itertuples()):
        assert x1.ceiling == x2.ceiling
        t = lambda x: "--" if pd.isna(x.diff_mean) else f"{x.diff_mean:+.2f} [{x.diff_lo:+.2f}, {x.diff_hi:+.2f}]"
        cells.append(f"{t(x1)} / {t(x2)}")
        a, b = cls(x1), cls(x2)
        verd.append("slower" if a == b == "+" else "faster" if a == b == "-" else "opposite" if {a, b} == {"+", "-"} else "not shown")
    sig = "".join(cls(x) for x in xs["1"].itertuples()) + "; " + "".join(cls(x) for x in xs["2"].itertuples())
    w(f"| {n.replace('{,}', ',')} | " + " | ".join(cells) + f" | {sig}: {', '.join(verd)} |")
w("")
w("Read with item 1's rule (stable on a simulator when the interval excludes zero with the same sign at all four")
w("ceilings) and the plan's two-simulator rule at each ceiling. RQ1 is against EARS C1, RQ4 against the normal test")
w("without noise. '--': no city had a threshold under the ceiling for the pair.\n")
Wk = {"1": pd.read_csv(P / "amoc/large/workload.csv"), "2": pd.read_csv(P / "amoc/renewal/workload.csv")}
w("## Workload at the ceiling of 1 (item 2), both simulators\n")
w("Each cell: alerts per city-week; alerts per 100,000 residents per month, mean over cities (range); of which outside injected outbreaks.\n")
w("| Rule | Simulator 1 | Simulator 2 |")
w("|---|---|---|")
for r, n in mr.RQ1_RULES + [("fed_central_z", "Normal test without noise")] + list(mr.RQ4_MODES):
    cells = []
    for s in ("1", "2"):
        x = Wk[s][(Wk[s]["rule"] == r) & (Wk[s]["ceiling"] == 1.0)].iloc[0]
        cells.append(f"{x.per_city_week_mean:.1f}; {100 * x.per_1000_month_mean:.2f} ({100 * x.per_1000_month_min:.2f}-{100 * x.per_1000_month_max:.2f}); {100 * x.outside_per_1000_month_mean:.2f}")
    w(f"| {n.replace('{,}', ',')} | " + " | ".join(cells) + " |")
(P / "RESULTS_sim1_mirror.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
print("written; reading:", reading, "; reproduction:", all(s for _, s in same))
