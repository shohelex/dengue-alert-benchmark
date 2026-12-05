from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import RAW, download, log, session

TAG = "v2.0.0"
BASE = f"https://raw.githubusercontent.com/Mosharrof8097/Dengu-forcasting/{TAG}/"
FILES = {
    "surveillance.json": "frontend/data/surveillance.json",
    "districts_bd64.csv": "pipeline/reference/districts_bd64.csv",
    "district_population.csv": "pipeline/reference/district_population.csv",
}
STATUS = {0: "no_bulletin", 1: "observed", 2: "censored"}


def main() -> None:
    sess = session()
    out_dir = RAW / "dengue" / f"epist_shield_{TAG}"
    for name, path in FILES.items():
        download(BASE + path, out_dir / name, sess=sess)
    d = json.loads((out_dir / "surveillance.json").read_text(encoding="utf-8"))
    units = pd.DataFrame(d["districts"])
    n_d, n_u = len(d["dates"]), len(units)
    assert len(d["cases"]) == n_d and all(len(r) == n_u for r in d["cases"]), "cases is not dates x units"
    assert len(d["status"]) == n_d and all(len(r) == n_u for r in d["status"]), "status is not dates x units"
    long = pd.DataFrame({
        "date": pd.Series(d["dates"]).repeat(n_u).to_numpy(),
        "unit": list(units["name"]) * n_d,
        "division": list(units["division"]) * n_d,
        "is_metro": list(units["is_metro"]) * n_d,
        "status": [STATUS[s] for row in d["status"] for s in row],
        "new_admissions": pd.array([v for row in d["cases"] for v in row], dtype="Int64"),
    })
    bad = long[(long["status"] != "observed") & long["new_admissions"].notna()]
    assert bad.empty, f"{len(bad)} non-observed cells carry counts"
    dst = RAW / "dengue" / "epist_shield_district_daily.csv.gz"
    long.to_csv(dst, index=False)
    log(f"wrote {dst}: {len(long)} rows, {n_u} units, {d['meta']['date_min']}..{d['meta']['date_max']}")
    yearly = long.assign(year=long["date"].str[:4]).groupby("year")["new_admissions"].sum()
    print("observed admissions by year:", yearly.to_dict())
    print("status shares:", long["status"].value_counts(normalize=True).round(3).to_dict())


if __name__ == "__main__":
    main()
