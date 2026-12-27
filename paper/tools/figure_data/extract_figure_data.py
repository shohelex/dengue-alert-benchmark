import sys
from pathlib import Path
home = Path.home()
sys.path.insert(0, str(home / "dengue_alerts" / "synthetic"))
import pandas as pd
from denguesim.geo import load_boundaries

run = home / "dengue_alerts_data" / "large"
out = home / "runs" / "fig_source_s1"
out.mkdir(parents=True, exist_ok=True)

def read_table(name, columns=None):
    single = run / f"{name}.parquet"
    if single.exists():
        return pd.read_parquet(single, columns=columns)
    return pd.concat([pd.read_parquet(f, columns=columns) for f in sorted((run / name).glob("*.parquet"))], ignore_index=True)

official = read_table("official_daily")
official["date"] = pd.to_datetime(official["date"])
wk = official.groupby([pd.Grouper(key="date", freq="W-SAT"), "city"])["admissions_reported"].sum().reset_index()
wk = wk.rename(columns={"date": "week_ending"})
wk.to_csv(out / "weekly_admissions_by_city.csv", index=False)
print("official daily rows", len(official), "| weekly rows", len(wk), "| total admissions", int(wk.admissions_reported.sum()))

rep = read_table("reports", ["city", "lat", "lon", "reporter_type"])
print("reports", len(rep))
g = rep[rep.city == "dhaka_north"]
smp = g.sample(min(len(g), 15000), random_state=1)[["lon", "lat", "reporter_type"]]
smp.to_csv(out / "dhaka_north_report_sample.csv", index=False, float_format="%.6f")
print("dhaka_north reports", len(g), "| sample", len(smp)); print(smp.reporter_type.value_counts().to_string())

geom = load_boundaries()["dhaka_north"]
rows = []
for i, p in enumerate(getattr(geom, "geoms", [geom])):
    xx, yy = p.exterior.xy
    rows += [{"ring": i, "lon": a, "lat": b} for a, b in zip(xx, yy)]
pd.DataFrame(rows).to_csv(out / "dhaka_north_boundary.csv", index=False, float_format="%.6f")
print("boundary rings", len({r["ring"] for r in rows}), "points", len(rows))
