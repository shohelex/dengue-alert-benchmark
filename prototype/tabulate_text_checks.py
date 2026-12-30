import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_benchmark as rb
from dengue_alerts import alerts, cellbench, equity, realdata, replay
from dengue_alerts.data import read_table

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs" / "final" / "text_checks"


def dataset(sim, d):
    d, facts, eq, edge = Path(d), {}, [], []
    rep = read_table(d, "reports", ["report_id", "city", "stream", "reporter_type", "case_status", "submitted_at", "lat", "lon"])
    rep = rep[rep.case_status.isin(rb.STATUSES) & rep.reporter_type.isin(rb.CASE_TYPES)]
    x = rep.merge(read_table(d, "ground_truth", ["report_id", "is_fake"]), on="report_id")
    fake = x.is_fake.astype(bool)
    facts["case reports"] = len(x)
    facts["case reports: confirmed tests, facility stream"] = int((x.stream.eq("facility") & x.case_status.eq("confirmed") & ~fake).sum())
    facts["case reports: citizen reports, not fake"] = int((x.stream.eq("citizen") & ~fake).sum())
    facts["case reports: fake"] = int(fake.sum())
    m = pd.DataFrame(json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))["calibration"])
    big = m[m.target_reported >= 1000]
    facts["calibration target"], facts["simulated reported admissions"] = m.target_reported.sum(), m.simulated_reported.sum()
    facts["city-years with a target of at least 1,000"] = len(big)
    facts["of these within 15%"] = int((abs(big.simulated_reported / big.target_reported - 1) <= .15).sum())
    if "g_month" in m:
        g = np.array(m.g_month.tolist())
        top = g == g.max(axis=1, keepdims=True)
        facts["monthly factor: share at the lower bound"] = float((g == .4).mean())
        facts["monthly factor: share at the upper bound before rescaling"] = float((top & (top.sum(axis=1, keepdims=True) > 1)).mean())
    lat, cells = read_table(d, "latent_cell_week"), pd.read_csv(d / "cells.csv")
    month = lat.true_new_symptomatic_onsets.groupby(pd.to_datetime(lat.week_start).dt.month).sum() / lat.true_new_symptomatic_onsets.sum()
    facts.update({f"true onsets: share in month {k}": float(month.get(k, 0)) for k in range(7, 13)})
    for city in sorted(cells.city.unique()):
        cc, r, L = cells[cells.city == city], rb.with_cells(rep[rep.city == city].dropna(subset=["lat", "lon", "submitted_at"])), lat[lat.city == city]
        cw = cellbench.build_cell_weeks(r, cells=list(cc.h3))
        q = cw[cw.week.isin(np.sort(cw.week.unique())[-52:])]
        out = ~q.h3_cell.isin(set(cc.h3))
        edge.append({"simulator": sim, "city": city, "cells": q.h3_cell.nunique(), "edge_cells": q[out].h3_cell.nunique(), "reports": q["count"].sum(),
                     "reports_in_edge_cells": q[out]["count"].sum(), "edge_alerts_per_cell_year": (q[out]["count"] > 0).sum() / q.h3_cell.nunique()})
        r = r[r.h3_cell.isin(set(L.h3_cell))]
        third = equity.ses_tertiles(L.drop_duplicates("h3_cell").set_index("h3_cell")["ses_index"])
        y, w = equity.week_bins(L.week_start)
        ry, rw = equity.week_bins(r.submitted_at)
        a = equity.audit(equity.cell_year_matrix(L.h3_cell.to_numpy(), y, w, L.true_new_symptomatic_onsets),
                         equity.cell_year_matrix(r.h3_cell.to_numpy(), ry, rw), third, {"fixed_count_10": alerts.DETECTORS["fixed_count_10"]}, {})
        a = a[a.epidemic]
        row = {"simulator": sim, "city": city, "epidemics": len(a)}
        for s in ("low", "high"):
            row[f"epidemics_{s}"], row[f"detected_{s}"] = int((a.ses == s).sum()), int(a[a.ses == s].detected.astype(float).sum())
        eq.append(row)
    return [{"simulator": sim, "fact": k, "value": v} for k, v in facts.items()], eq, edge


def sources(node):
    if isinstance(node, dict):
        if isinstance(node.get("source"), str):
            yield node["source"]
        for v in node.values():
            yield from sources(v)


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        parts = list(ex.map(dataset, (1, 2), sys.argv[1:3]))
    facts, eq, edge = (sum((p[i] for p in parts), []) for i in range(3))
    s = list(sources(yaml.safe_load((ROOT.parent / "synthetic" / "params" / "parameters.yaml").read_text(encoding="utf-8"))))
    c = replay.prepare_cases(realdata.recife_notifications(), 6)
    facts += [{"simulator": 1, "fact": "parameter entries with a source", "value": len(s)},
              {"simulator": 1, "fact": "of these an assumption", "value": sum(v.lower().startswith("assumption") for v in s)},
              {"simulator": "", "fact": "Recife notifications used", "value": len(c)},
              {"simulator": "", "fact": "of these hospitalised with a valid date", "value": int(c.hospital_day.notna().sum())}]
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("facts", facts), ("equity_by_city", eq), ("edge_cells", edge)):
        pd.DataFrame(rows).to_csv(OUT / f"{name}.csv", index=False, float_format="%.6g")
