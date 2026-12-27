import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D
from PIL import Image

for f in ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"):
    if (Path("/mnt/c/Windows/Fonts") / f).exists():
        font_manager.fontManager.addfont(str(Path("/mnt/c/Windows/Fonts") / f))
font_manager.findfont("Arial", fallback_to_default=False)
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8})
RULE, REF = ("#D55E00", "o"), ("#0072B2", "s")
CEILINGS = (0.25, 0.5, 1.0, 2.0)
XMAX = 2.5
GAP = 0.5
RAMP = (("#84b9f3", "o"), ("#338ced", "s"), ("#1b64be", "^"), ("#0e3d7e", "D"))
MAIN = [("ears_c3", "EARS C3"), ("rate_per_100k", "Rate per 100,000"), ("fixed_count_7d", "Count in 7 days"),
        ("fixed_count_14d", "Count in 14 days"), ("iedcr_500m_14d", "IEDCR rule (500 m)"),
        ("nea_150m_14d", "NEA rule (150 m)"), ("rt_growth", "Rt growth")]
FED = [("fed_central", "Central exact test"), ("fed_federated_fisher", "Federated, Fisher"),
       ("fed_federated_stouffer", "Federated, Stouffer"), ("fed_largest_site", "Largest centre only"),
       ("fed_secagg_dp", "Secure aggregation + DP"), ("fed_local_dp", "Local DP")]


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


def curve(ax, d, colour, marker, label):
    d = d.sort_values("threshold")
    inside = d[d["false_alarms_per_cell_year"] <= XMAX]
    x, y = d["false_alarms_per_cell_year"].to_numpy(), d["mean_delay_penalised"].to_numpy()
    for i in range(len(x) - 1):
        gap = abs(x[i + 1] - x[i]) > GAP
        ax.plot(x[i:i + 2], y[i:i + 2], color=colour, lw=0.9 if gap else 1.2, ls=(0, (1, 1.5)) if gap else "-",
                zorder=3, clip_on=True)
    ax.plot(inside["false_alarms_per_cell_year"], inside["mean_delay_penalised"], ls="none", marker=marker, ms=3.2,
            mfc=colour, mec="white", mew=0.5, color=colour, zorder=4, label=label, clip_on=False)


def figure(pooled, family, rules, ref, ref_label, ncols, out_tif):
    p = pooled[pooled["family"] == family]
    nrows = -(-len(rules) // ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(7.5, 2.0 * nrows + 0.55), sharex=True, sharey=True)
    axes = axes.ravel()
    ymax = p[p["false_alarms_per_cell_year"] <= XMAX]["mean_delay_penalised"].max()
    for ax, (rule, name) in zip(axes, rules):
        for c in CEILINGS:
            ax.axvline(c, color="#BBBBBB", lw=0.6, ls=(0, (2, 2)), zorder=1)
        curve(ax, p[p["rule"] == ref], *REF, ref_label)
        curve(ax, p[p["rule"] == rule], *RULE, "Rule in the panel title")
        ax.set_title(name, loc="left", pad=3)
        ax.set_xlim(0, XMAX)
        ax.set_ylim(0, ymax * 1.05)
        ax.set_xticks([0, 0.5, 1, 1.5, 2, 2.5])
        ax.set_xticklabels(["0", "0.5", "1", "1.5", "2", "2.5"])
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(length=2.5, width=0.6)
        for s in ("left", "bottom"):
            ax.spines[s].set_linewidth(0.6)
    for ax in axes[len(rules):]:
        ax.set_visible(False)
    for ax in axes[(nrows - 1) * ncols:]:
        ax.set_xlabel("False alarms per cell-year")
    for ax in axes[::ncols]:
        ax.set_ylabel("Penalised mean delay (weeks)")
    missing = nrows * ncols - len(rules)
    for ax in axes[(nrows - 1) * ncols - missing:(nrows - 1) * ncols]:
        ax.xaxis.set_tick_params(labelbottom=True)
        ax.set_xlabel("False alarms per cell-year")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles[::-1], labels[::-1], loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.3 / (2.0 * nrows + 0.55)), h_pad=1.2, w_pad=0.8)
    save(fig, out_tif)


def main():
    amoc_dir, prefix = Path(sys.argv[1]), sys.argv[2]
    pooled = pd.read_csv(amoc_dir / "amoc_pooled.csv")
    figure(pooled, "main", MAIN, "ears_c1", "EARS C1 (reference)", 4, prefix + "_all_reports.tif")
    figure(pooled, "federated", FED, "fed_central_z", "Normal test without noise (reference)", 3,
           prefix + "_facility.tif")
    ceilings_figure(pd.read_csv(amoc_dir / "ceilings.csv"), prefix + "_ceilings.tif")


def ceilings_figure(c, out_tif):
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.1))
    panels = (("main", MAIN, "Rules on all case reports\nagainst EARS C1"),
              ("federated", FED, "Facility-stream modes against\nthe normal test without noise"))
    for ax, (family, rules, title) in zip(axes, panels):
        g = c[(c["family"] == family) & c["diff_mean"].notna()]
        for i, (rule, name) in enumerate(rules):
            for j, (t, (colour, marker)) in enumerate(zip(CEILINGS, RAMP)):
                r = g[(g["rule"] == rule) & (g["ceiling"] == t)]
                if r.empty:
                    continue
                r = r.iloc[0]
                yy = i + (j - 1.5) * 0.17
                ax.plot([r["diff_lo"], r["diff_hi"]], [yy, yy], color=colour, lw=1.0, zorder=2)
                few = r["pair_cities"] < 12
                ax.plot(r["diff_mean"], yy, ls="none", marker=marker, ms=4, mec=colour, mew=0.9, zorder=3,
                        mfc="white" if few else colour)
        ax.axvline(0, color="#666666", lw=0.7, zorder=1)
        ax.set_yticks(range(len(rules)))
        ax.set_yticklabels([n for _, n in rules])
        ax.set_ylim(len(rules) + 0.15, -0.5)
        ax.set_xlabel("Difference in penalised mean delay (weeks)")
        ax.set_title(title, loc="left", pad=4)
        lo, hi = ax.get_xlim()
        ax.text(-0.03 * (hi - lo), len(rules) - 0.35, "\u2190 faster", ha="right", va="top", fontsize=8, color="#666666")
        ax.text(0.03 * (hi - lo), len(rules) - 0.35, "slower \u2192", ha="left", va="top", fontsize=8, color="#666666")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_linewidth(0.6)
        ax.tick_params(length=2.5, width=0.6)
    handles = [Line2D([], [], ls="none", marker=m, ms=4, mec=col, mfc=col, mew=0.9) for col, m in RAMP]
    handles.append(Line2D([], [], ls="none", marker="o", ms=4, mec="#666666", mfc="white", mew=0.9))
    labels = [f"{t:g}" for t in CEILINGS] + ["hollow: fewer than 12 cities reach the ceiling"]
    fig.legend(handles, labels, title="Ceiling (false alarms per cell-year)", loc="upper center",
               ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.0), title_fontsize=8, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0, 1, 0.86), w_pad=2.0)
    save(fig, out_tif)


if __name__ == "__main__":
    main()
