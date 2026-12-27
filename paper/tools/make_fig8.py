import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image

src, out_tif = sys.argv[1], sys.argv[2]
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8})
d = pd.read_csv(src)
ROWS = (("as audited", "Planned thresholds", (("ears_c1", "EARS C1, k = 3", "#0072B2", "o"),
                                             ("rt_growth_q99", "Growth, q = 0.99", "#009E73", "D"),
                                             ("fixed_count_10", "Ten-report rule", "#E69F00", "s"),
                                             ("iedcr_500m_14d", "IEDCR rule, three cases", "#D55E00", "^"))),
        ("one false-alarm rate", "One false-alarm rate", (("ears_c1", "EARS C1, tuned", "#0072B2", "o"),
                                                          ("fixed_count_7d", "Count in 7 days, tuned", "#E69F00", "s"),
                                                          ("iedcr_500m_14d", "IEDCR rule, tuned count", "#D55E00", "^"))))
fig, axes = plt.subplots(2, 2, figsize=(7.5, 6.0), sharex=True, sharey="row")
for i, (audit, row_title, rules) in enumerate(ROWS):
    for j, sim in enumerate(("simulator 1", "simulator 2")):
        ax = axes[i, j]
        for k, (rule, label, col, mk) in enumerate(rules):
            g = d[(d.audit == audit) & (d.simulator == sim) & (d.rule == rule)].sort_values("gradient_multiplier")
            assert len(g) == 4, (audit, sim, rule, len(g))
            x = g.gradient_multiplier + (k - (len(rules) - 1) / 2) * 0.03
            ax.errorbar(x, 100 * g.gap, yerr=[100 * (g.gap - g.lo), 100 * (g.hi - g.gap)], color=col, marker=mk, ms=4,
                        lw=1.2, capsize=2, elinewidth=0.8, label=label)
        ax.axhline(0, color="k", lw=0.6)
        ax.axvline(1, color="0.6", lw=0.6, ls=":")
        ax.set_xticks([0, 0.5, 1, 2])
        ax.set_xticklabels(["0", "0.5", "1", "2"])
        ax.set_title(f"{row_title}: {sim.capitalize()}")
        if j == 0:
            ax.set_ylabel("Detected, poorest minus richest third\n(percentage points)")
    axes[i, 1].legend(loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
fig.tight_layout(rect=(0, 0.035, 1, 1))
left, right = axes[1, 0].get_position().x0, axes[1, 1].get_position().x1
fig.text((left + right) / 2, 0.012, "Income gradient of reporting (multiple of the assumed value)", ha="center", va="bottom", fontsize=9)
tmp = out_tif + ".png"
fig.savefig(tmp, dpi=300)
im = Image.open(tmp).convert("RGBA")
flat = Image.new("RGB", im.size, (255, 255, 255))
flat.paste(im, mask=im.split()[3])
flat.save(out_tif, format="TIFF", compression="tiff_lzw", dpi=(300, 300))
os.remove(tmp)
chk = Image.open(out_tif)
print(chk.size, chk.mode, chk.info.get("dpi"), chk.info.get("compression"), round(os.path.getsize(out_tif) / 1e6, 2), "MB")
