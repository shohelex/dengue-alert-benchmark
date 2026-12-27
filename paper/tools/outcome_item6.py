import sys
from pathlib import Path
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / "paper" / "tools"))
import make_results as mr
P = repo / "prototype/outputs/final"
levels = [("54.8%", P / "A_main_eps1.5/renewal"), ("46.1%", P / "posthoc_laptop/dengue_share_ofi0.0854"),
          ("37.1%", P / "posthoc_laptop/dengue_share"), ("30.1%", P / "posthoc_laptop/dengue_share_ofi0.1697")]
RULES = ("fixed_count_7d", "fixed_count_14d")
def fmt(p): return f"{p['mean']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}] {p['slower']}/{p['faster']} (n={p['cities']})"
pairs = {(lab, r): mr.pooled_pairs(d / "paired_cf_vs_reference.csv", r) for lab, d in levels for r in RULES}
absv = {(lab, r): mr.pooled_abs(d / "cross_fitted.csv", r, "main") for lab, d in levels for r in RULES + ("ears_c1",)}
for r in RULES:
    print(r)
    for lab, _ in levels:
        a = absv[(lab, r)]
        print(f"  {lab}: {fmt(pairs[(lab, r)])}  delay {a['mean_delay_penalised']:.2f} sens {a['sensitivity']:.3f} fa {a['false_alarms_per_cell_year']:.2f}")
for lab, _ in levels:
    a = absv[(lab, "ears_c1")]
    print(f"EARS C1 {lab}: delay {a['mean_delay_penalised']:.3f} sens {a['sensitivity']:.3f} fa {a['false_alarms_per_cell_year']:.3f}")
steps_ok = {}
for r in RULES:
    ok = []
    for (l1, _), (l2, _) in zip(levels, levels[1:]):
        hi_share, lo_share = pairs[(l1, r)], pairs[(l2, r)]
        ok.append(lo_share["mean"] > hi_share["mean"] and lo_share["lo"] > hi_share["hi"])
        print(f"{r} step {l1} -> {l2}: {hi_share['mean']:+.3f} -> {lo_share['mean']:+.3f}; "
              f"rises with intervals apart: {ok[-1]}")
    steps_ok[r] = all(ok)
higher_at_30 = all(pairs[("30.1%", r)]["mean"] > pairs[("54.8%", r)]["mean"] for r in RULES)
if all(steps_ok.values()): reading = "SUPPORTED"
elif higher_at_30: reading = "PARTLY SUPPORTED"
else: reading = "NOT SUPPORTED"
print("READING (item 6):", reading)
for r in RULES:
    above = [lab for lab, _ in levels if pairs[(lab, r)]["lo"] > 0]
    print(f"{r}: levels with the pooled interval above zero: {above}; highest share: {above[0] if above else 'none'}")
e0 = absv[("54.8%", "ears_c1")]["mean_delay_penalised"]
for r in RULES:
    d0 = absv[("54.8%", r)]["mean_delay_penalised"]
    for lab, _ in levels[1:]:
        n_ok = pairs[(lab, r)]["cities"] == 12 and pairs[("54.8%", r)]["cities"] == 12
        dr = absv[(lab, r)]["mean_delay_penalised"] - d0; de = e0 - absv[(lab, "ears_c1")]["mean_delay_penalised"]
        print(f"split {r} {lab}: change {pairs[(lab, r)]['mean'] - pairs[('54.8%', r)]['mean']:+.3f} = rule slower {dr:+.3f} + EARS C1 faster {de:+.3f}"
              f" (EARS share {de / (dr + de):.0%}){'' if n_ok else '  [fewer than 12 cities: split not exact]'}")
