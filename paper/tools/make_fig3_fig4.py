import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator
from PIL import Image

src, out3, out4 = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8})

CITIES = [("dhaka_north", "Dhaka North"), ("dhaka_south", "Dhaka South"), ("gazipur", "Gazipur"),
          ("narayanganj", "Narayanganj"), ("chattogram", "Chattogram"), ("cumilla", "Cumilla"),
          ("khulna", "Khulna"), ("rajshahi", "Rajshahi"), ("sylhet", "Sylhet"), ("barishal", "Barishal"),
          ("rangpur", "Rangpur"), ("mymensingh", "Mymensingh")]
TYPES = [("patient_staff_assisted", "Patient, entered by facility staff", "#0072B2"),
         ("patient_self", "Patient, self-reported", "#56B4E9"),
         ("citizen_self_case", "Citizen, own suspected case", "#E69F00"),
         ("citizen_household_case", "Citizen, suspected case in household", "#D55E00"),
         ("citizen_breeding_site", "Citizen, breeding site", "#009E73")]


def save_tif(fig, out_tif):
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


BLUE, FILL, BAND, GRID, AXIS, INK2 = "#0072B2", "#cde2f0", "#f3f3f3", "#e2e2e2", "#9a9a9a", "#555555"
wk = pd.read_csv(src / "weekly_admissions_by_city.csv", parse_dates=["week_ending"])
assert sorted(wk.city.unique()) == sorted(c for c, _ in CITIES)
assert int(wk.admissions_reported.sum()) == 354434
total = wk.groupby("city").admissions_reported.sum().sort_values(ascending=False)
name = dict(CITIES)
fig, axes = plt.subplots(4, 3, figsize=(7.5, 7.2), sharex=True)
for i, (ax, code) in enumerate(zip(axes.flat, total.index)):
    g = wk[wk.city == code].sort_values("week_ending")
    peak = g.admissions_reported.max()
    for y in (2020, 2022, 2024):
        ax.axvspan(pd.Timestamp(y, 1, 1), pd.Timestamp(y + 1, 1, 1), color=BAND, lw=0, zorder=0)
    ax.fill_between(g.week_ending, 0, g.admissions_reported, color=FILL, lw=0, zorder=1)
    ax.plot(g.week_ending, g.admissions_reported, color=BLUE, lw=0.8, zorder=2)
    ticks = MaxNLocator(nbins=3, steps=[1, 2, 2.5, 5, 10], integer=True).tick_values(0, peak)
    ticks = ticks[ticks <= max(peak, ticks[1])] if ticks[-1] > peak * 1.5 else ticks
    ax.set_yticks(ticks)
    ax.set_ylim(0, max(ticks[-1], 1.04 * peak))
    assert ax.get_ylim()[1] >= peak
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.grid(True, color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.6)
    ax.tick_params(axis="y", length=0, pad=2, labelcolor=INK2)
    ax.set_xlim(pd.Timestamp("2019-01-01"), pd.Timestamp("2026-01-01"))
    ax.set_xticks([pd.Timestamp(y, 1, 1) for y in range(2019, 2027)])
    ax.set_xticklabels([])
    ax.set_xticks([pd.Timestamp(y, 7, 2) for y in (2019, 2021, 2023, 2025)], minor=True)
    ax.set_xticklabels(["2019", "2021", "2023", "2025"] if i >= 9 else [], minor=True)
    ax.tick_params(axis="x", which="major", length=3, color=AXIS, width=0.6)
    ax.tick_params(axis="x", which="minor", length=0, pad=3, labelcolor=INK2)
    ax.set_title(name[code], loc="left", fontweight="bold", pad=4)
    ax.set_title(f"{total[code]:,} in total", loc="right", color=INK2, fontsize=8, pad=4)
fig.supylabel("Simulated admissions reported per week", fontsize=9, x=0.01)
fig.tight_layout(rect=(0.02, 0, 1, 1), h_pad=1.3, w_pad=1.2)
save_tif(fig, out3)

smp = pd.read_csv(src / "dhaka_north_report_sample.csv")
bd = pd.read_csv(src / "dhaka_north_boundary.csv")
assert len(smp) == 15000 and set(smp.reporter_type) == {t for t, _, _ in TYPES}
colour = {t: c for t, _, c in TYPES}
order = np.random.default_rng(7).permutation(len(smp))
s = smp.iloc[order]
fig, ax = plt.subplots(figsize=(5.6, 7.0))
ax.scatter(s.lon, s.lat, s=1.6, c=s.reporter_type.map(colour), alpha=0.55, linewidths=0, rasterized=True)
for _, ring in bd.groupby("ring"):
    ax.plot(ring.lon, ring.lat, color="k", lw=0.8)
ax.set_aspect(1 / np.cos(np.radians(smp.lat.mean())))
ax.set_xlabel("Longitude (degrees east)")
ax.set_ylabel("Latitude (degrees north)")
handles = [Line2D([], [], ls="", marker="o", ms=5, color=c, label=f"{lab} ({(smp.reporter_type == t).sum():,})")
           for t, lab, c in TYPES]
ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, frameon=False,
          handletextpad=0.3, columnspacing=1.2)
fig.tight_layout()
save_tif(fig, out4)
