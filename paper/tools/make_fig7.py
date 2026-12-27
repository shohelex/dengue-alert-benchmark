import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image

src, out_tif = sys.argv[1], sys.argv[2]
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8})
r = pd.read_csv(src)
fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.5), sharey=True)
styles = {"prompt_1_3d": ("onset + 1-3 days", "-"), "as_notified": ("real notification day", "--")}
levels = {"zones": ("Six zones", "#0072B2", "o"), "city": ("City", "#D55E00", "^")}
for ax, comp, title in zip(axes, ("hospital", "notified"),
                           ("Against the hospital stream", "Against routine notifications")):
    for scen, (lab, ls) in styles.items():
        for level, (lname, col, mk) in levels.items():
            d = r[(r.scenario == scen) & (r.level == level) & (r.comparator == comp)].sort_values("participation")
            assert len(d) > 0, (scen, level, comp)
            ax.plot(100 * d.participation, d.lead_weeks, ls=ls, marker=mk, ms=3.5, color=col, lw=1.2,
                    label=f"{lname}, {lab}")
            ax.fill_between(100 * d.participation, d.ci_low, d.ci_high, color=col,
                            alpha=0.08 if ls == "--" else 0.15, lw=0)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xscale("log")
    ax.set_xticks([1, 5, 10, 50, 100])
    ax.set_xticklabels(["1", "5", "10", "50", "100"])
    ax.minorticks_off()
    ax.set_xlabel("Participation (%)")
    ax.set_title(title)
axes[0].set_ylabel("Lead (weeks)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 0.0))
fig.tight_layout(rect=(0, 0.13, 1, 1))
tmp = out_tif + ".png"
fig.savefig(tmp, dpi=300)
im = Image.open(tmp).convert("RGBA")
flat = Image.new("RGB", im.size, (255, 255, 255))
flat.paste(im, mask=im.split()[3])
flat.save(out_tif, format="TIFF", compression="tiff_lzw", dpi=(300, 300))
import os
os.remove(tmp)
chk = Image.open(out_tif)
print(chk.size, chk.mode, chk.info.get("dpi"), chk.info.get("compression"))
