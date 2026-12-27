import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from scipy import stats

root = Path(sys.argv[1])
out5, out6, out9 = sys.argv[2:5]
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
                     "mathtext.fontset": "custom", "mathtext.rm": "Arial", "mathtext.it": "Arial:italic"})
GENS = (("denguesim", "Simulator 1", "#0072B2", "o"), ("renewal", "Simulator 2", "#D55E00", "^"))


def fmt(m, lo, hi):
    return f"{m:+.2f} [{lo:+.2f}, {hi:+.2f}]"


def pooled(d):
    m = d.diff_mean.mean()
    se = np.sqrt((d.diff_mcse ** 2).sum()) / len(d)
    return m, m - 1.96 * se, m + 1.96 * se


def t_over_cities(x):
    n = len(x)
    h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
    return x.mean(), x.mean() - h, x.mean() + h


def save(fig, out_tif):
    tmp = out_tif + ".png"
    fig.savefig(tmp, dpi=300)
    plt.close(fig)
    im = Image.open(tmp).convert("RGBA")
    flat = Image.new("RGB", im.size, (255, 255, 255))
    flat.paste(im, mask=im.split()[3])
    flat.save(out_tif, format="TIFF", compression="tiff_lzw", dpi=(300, 300))
    os.remove(tmp)
    chk = Image.open(out_tif)
    print(out_tif, chk.size, chk.mode, chk.info.get("dpi"), chk.info.get("compression"),
          round(os.path.getsize(out_tif) / 1e6, 2), "MB")


def dot_rows(ax, rows, data, interval):
    for i, (key, label) in enumerate(rows):
        for j, (gen, _, col, mk) in enumerate(GENS):
            x = data[(gen, key)]
            y = -i + (0.17 if j == 0 else -0.17)
            jit = np.linspace(-0.07, 0.07, len(x))
            ax.scatter(x, y + jit, s=9, marker=mk, facecolor=col, edgecolor="none", alpha=0.45, zorder=2)
            m, lo, hi = interval(gen, key, x)
            ax.plot([lo, hi], [y, y], color=col, lw=1.4, solid_capstyle="butt", zorder=3)
            ax.plot([lo, lo], [y - 0.07, y + 0.07], color=col, lw=1.0, zorder=3)
            ax.plot([hi, hi], [y - 0.07, y + 0.07], color=col, lw=1.0, zorder=3)
            ax.scatter([m], [y], s=34, marker=mk, facecolor=col, edgecolor="black", linewidth=0.6, zorder=4)
    ax.set_yticks([-i for i in range(len(rows))])
    ax.set_yticklabels([label for _, label in rows])
    ax.set_ylim(-len(rows) + 0.45, 0.6)
    for i in range(1, len(rows)):
        ax.axhline(-i + 0.5, color="0.88", lw=0.5, zorder=0)
    ax.axvline(0, color="k", lw=0.7, zorder=1)
    ax.tick_params(axis="y", length=0)


RQ1 = (("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100,000"), ("fixed_count_7d", "Count in 7 days"),
       ("fixed_count_14d", "Count in 14 days"), ("iedcr_500m_14d", "IEDCR rule (500 m)"),
       ("nea_150m_14d", "Singapore rule (150 m)"), ("rt_growth", "Growth ($R_t$)"))
TABLE4 = {"denguesim": ("-0.58 [-0.61, -0.55]", "-0.65 [-0.69, -0.62]", "+1.19 [+1.15, +1.23]", "+1.62 [+1.58, +1.65]",
                        "+2.12 [+2.08, +2.16]", "+2.02 [+1.98, +2.06]", "+1.06 [+1.02, +1.10]"),
          "renewal": ("-1.25 [-1.28, -1.21]", "-1.16 [-1.20, -1.13]", "-0.38 [-0.40, -0.35]", "-0.09 [-0.12, -0.06]",
                      "+0.04 [+0.00, +0.07]", "+0.99 [+0.95, +1.02]", "+1.58 [+1.55, +1.62]")}
TABLE7 = {"denguesim": ("-0.58 [-1.30, +0.13]", "-0.65 [-1.57, +0.27]", "+1.19 [+0.02, +2.36]", "+1.62 [+0.53, +2.70]",
                        "+2.12 [+1.03, +3.21]", "+2.02 [+0.94, +3.10]", "+1.06 [+0.55, +1.57]"),
          "renewal": ("-1.25 [-1.79, -0.70]", "-1.16 [-1.87, -0.45]", "-0.38 [-1.63, +0.88]", "-0.09 [-1.37, +1.19]",
                      "+0.04 [-1.27, +1.34]", "+0.99 [+0.05, +1.93]", "+1.58 [+1.25, +1.91]")}
CITIES = {("denguesim", "rate_per_100k"): 11, ("renewal", "ears_c3"): 10}
d5 = {}
for gen, *_ in GENS:
    p = pd.read_csv(root / "A_main_eps1.5" / gen / "paired_cf_vs_reference.csv")
    p = p[(p.family == "main") & (p.reference == "ears_c1")]
    for k, (rule, _) in enumerate(RQ1):
        g = p[p.rule == rule].dropna(subset=["diff_mean"])
        assert len(g) == CITIES.get((gen, rule), 12), (gen, rule, len(g))
        assert fmt(*pooled(g)) == TABLE4[gen][k], (gen, rule, fmt(*pooled(g)))
        assert fmt(*t_over_cities(g.diff_mean.to_numpy())) == TABLE7[gen][k], (gen, rule)
        d5[(gen, rule)] = g.diff_mean.to_numpy()

fig, ax = plt.subplots(figsize=(7.5, 4.4))
dot_rows(ax, RQ1, d5, lambda gen, key, x: t_over_cities(x))
lo = min(v.min() for v in d5.values())
hi = max(v.max() for v in d5.values())
ax.set_xlim(np.floor(lo) - 0.25, np.ceil(hi) + 0.25)
ax.set_xlabel("Difference in penalised mean delay from EARS C1 (weeks)")
ax.text(-0.1, 0.62, "\u2190 faster than EARS C1", ha="right", va="bottom", fontsize=8)
ax.text(0.1, 0.62, "slower than EARS C1 \u2192", ha="left", va="bottom", fontsize=8)
handles = [plt.Line2D([], [], color=col, marker=mk, ls="-", lw=1.4, ms=6, markeredgecolor="black", markeredgewidth=0.6,
                      label=f"{name}: mean over cities, 95% interval over cities")
           for _, name, col, mk in GENS]
handles += [plt.Line2D([], [], color=col, marker=mk, ls="none", ms=4, alpha=0.45, markeredgecolor="none",
                       label=f"{name}: one city") for _, name, col, mk in GENS]
ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.42, -0.13), ncol=2, frameon=False)
fig.tight_layout()
save(fig, out5)

c = pd.read_csv(root / "A_main_eps1.5" / "fixed_counts_by_city.csv")
c = c[c.rule == "iedcr_500m_14d"]
TUNED = "count tuned to the ceiling, against EARS C1 at the ceiling"
OWN_CEIL = "own count (3), against EARS C1 at the ceiling"
OWN_RATE = "own count (3), against EARS C1 at the rule's own false-alarm rate"
TABLE6 = {"denguesim": {"tuned": (5.85, 0.69), "three": (2.19, 7.06), "c1_ceiling": (3.73, 0.48), "c1_rate": (0.87, 5.05)},
          "renewal": {"tuned": (3.49, 0.63), "three": (2.89, 1.97), "c1_ceiling": (3.45, 0.25), "c1_rate": (3.01, 1.50)}}
POINTS = (("tuned", "IEDCR rule, count tuned to the ceiling", "#D55E00", "o", "none"),
          ("three", "IEDCR rule, three cases", "#D55E00", "o", "#D55E00"),
          ("c1_ceiling", "EARS C1 held to the ceiling", "#0072B2", "s", "none"),
          ("c1_rate", "EARS C1 allowed the rule's false-alarm rate", "#0072B2", "s", "#0072B2"))
fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.9), sharey=True)
for ax, (gen, name, *_) in zip(axes, GENS):
    s = {k: c[(c.generator == gen) & (c.setting == v)].set_index("city").sort_index()
         for k, v in (("tuned", TUNED), ("own_ceil", OWN_CEIL), ("own_rate", OWN_RATE))}
    assert all(len(v) == 12 for v in s.values())
    for a, b in (("mean_delay_penalised", "mean_delay_penalised"), ("false_alarms_per_cell_year", "false_alarms_per_cell_year")):
        assert np.allclose(s["own_ceil"][a], s["own_rate"][a])
        assert np.allclose(s["tuned"]["reference_" + b], s["own_ceil"]["reference_" + b])
    pts = {"tuned": (s["tuned"].mean_delay_penalised, s["tuned"].false_alarms_per_cell_year),
           "three": (s["own_ceil"].mean_delay_penalised, s["own_ceil"].false_alarms_per_cell_year),
           "c1_ceiling": (s["tuned"].reference_mean_delay_penalised, s["tuned"].reference_false_alarms_per_cell_year),
           "c1_rate": (s["own_rate"].reference_mean_delay_penalised, s["own_rate"].reference_false_alarms_per_cell_year)}
    for k, (dl, fa) in pts.items():
        assert (round(dl.mean(), 2), round(fa.mean(), 2)) == TABLE6[gen][k], (gen, k, dl.mean(), fa.mean())
        assert (fa > 0).all(), (gen, k)
    for k, label, col, mk, face in POINTS:
        dl, fa = pts[k]
        ax.scatter(fa, dl, s=14, marker=mk, facecolor=face if face != "none" else "white", edgecolor=col,
                   linewidth=0.7, alpha=0.55, zorder=2)
        ax.scatter([fa.mean()], [dl.mean()], s=60, marker=mk, facecolor=face if face != "none" else "white",
                   edgecolor="black" if face != "none" else col, linewidth=1.3 if face == "none" else 0.7, zorder=4,
                   label=label)
    same = int((np.isclose(pts["c1_ceiling"][0], pts["c1_rate"][0]) & np.isclose(pts["c1_ceiling"][1], pts["c1_rate"][1])).sum())
    print(f"{name}: EARS C1 at the ceiling and at the rule's rate coincide in {same} cities; "
          f"rule at three cases below the ceiling in {int((pts['three'][1] < 1).sum())} cities")
    for a, b, col in (("tuned", "three", "#D55E00"), ("c1_ceiling", "c1_rate", "#0072B2")):
        ax.annotate("", xy=(pts[b][1].mean(), pts[b][0].mean()), xytext=(pts[a][1].mean(), pts[a][0].mean()),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.0, shrinkA=6, shrinkB=6), zorder=3)
    ax.axvline(1, color="0.45", lw=0.8, ls="--", zorder=1)
    ax.text(1.08, 0.2, "ceiling", color="0.35", fontsize=8, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 30)
    ax.set_xticks([0.01, 0.1, 1, 10])
    ax.set_xticklabels(["0.01", "0.1", "1", "10"])
    ax.set_ylim(0, 7.5)
    ax.set_title(name)
    ax.set_xlabel("False alarms per cell-year (log scale)")
axes[0].set_ylabel("Penalised mean delay (weeks)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 0.0))
fig.tight_layout(rect=(0, 0.12, 1, 1))
save(fig, out6)

RQ4 = (("A_main_eps1.5", "fed_central", "Central exact test"), ("A_main_eps1.5", "fed_federated_fisher", "Federated, Fisher"),
       ("A_main_eps1.5", "fed_federated_stouffer", "Federated, Stouffer"),
       ("A_main_eps1.5", "fed_largest_site", "Largest centre only"),
       ("B_budget_eps0.5", "fed_secagg_dp", "Secure aggregation with DP, budget 1"),
       ("A_main_eps1.5", "fed_secagg_dp", "Secure aggregation with DP, budget 3"),
       ("B_budget_eps5", "fed_secagg_dp", "Secure aggregation with DP, budget 10"),
       ("B_budget_eps0.5", "fed_local_dp", "Local DP, budget 1"), ("A_main_eps1.5", "fed_local_dp", "Local DP, budget 3"),
       ("B_budget_eps5", "fed_local_dp", "Local DP, budget 10"))
TABLE13 = {"denguesim": ("+0.15 [+0.14, +0.16]", "+0.05 [+0.04, +0.06]", "+0.10 [+0.09, +0.11]", "+0.16 [+0.14, +0.18]",
                         "+2.26 [+2.23, +2.30]", "+1.32 [+1.29, +1.36]", "-0.13 [-0.15, -0.11]", "+2.67 [+2.64, +2.71]",
                         "+2.17 [+2.13, +2.21]", "+0.91 [+0.88, +0.94]"),
           "renewal": ("-0.01 [-0.02, -0.00]", "+0.06 [+0.05, +0.08]", "+0.16 [+0.15, +0.18]", "-0.34 [-0.36, -0.33]",
                       "+2.38 [+2.34, +2.42]", "+1.24 [+1.21, +1.27]", "-0.24 [-0.26, -0.22]", "+2.81 [+2.78, +2.85]",
                       "+2.18 [+2.14, +2.21]", "+0.85 [+0.82, +0.87]")}
d9, mc9 = {}, {}
for gen, *_ in GENS:
    for k, (fam, rule, _) in enumerate(RQ4):
        p = pd.read_csv(root / fam / gen / "paired_cf_vs_central_z.csv")
        g = p[p.rule == rule]
        assert len(g) == 12 and g.diff_mean.notna().all(), (fam, gen, rule)
        assert fmt(*pooled(g)) == TABLE13[gen][k], (fam, gen, rule, fmt(*pooled(g)))
        d9[(gen, k)] = g.diff_mean.to_numpy()
        mc9[(gen, k)] = pooled(g)
fig, ax = plt.subplots(figsize=(7.5, 5.0))
rows9 = [(k, label) for k, (_, _, label) in enumerate(RQ4)]
dot_rows(ax, rows9, d9, lambda gen, key, x: mc9[(gen, key)])
lo = min(v.min() for v in d9.values())
hi = max(v.max() for v in d9.values())
ax.set_xlim(np.floor(lo) - 0.25, np.ceil(hi) + 0.25)
ax.set_xlabel("Difference in penalised mean delay from the same test without noise (weeks)")
ax.text(-0.1, 0.62, "\u2190 faster", ha="right", va="bottom", fontsize=8)
ax.text(0.1, 0.62, "slower \u2192", ha="left", va="bottom", fontsize=8)
handles = [plt.Line2D([], [], color=col, marker=mk, ls="-", lw=1.4, ms=6, markeredgecolor="black", markeredgewidth=0.6,
                      label=f"{name}: mean over cities, 95% Monte Carlo interval") for _, name, col, mk in GENS]
handles += [plt.Line2D([], [], color=col, marker=mk, ls="none", ms=4, alpha=0.45, markeredgecolor="none",
                       label=f"{name}: one city") for _, name, col, mk in GENS]
ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.35, -0.1), ncol=2, frameon=False)
fig.tight_layout()
save(fig, out9)
print("all pooled values match Tables 4, 6, 7 and 13")
