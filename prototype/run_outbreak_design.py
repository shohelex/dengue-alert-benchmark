import pickle
import sys
import zlib
from pathlib import Path

import h3
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_benchmark as rb
import run_common_rate_replay as rp
import run_placement_sensitivity as ps
from dengue_alerts import cbs, cellbench, equity, realcheck
from dengue_alerts.data import read_table

CENTRES, PLACEMENTS = ("cells", "residents", "epidemics"), ("spread", "within_200m")
SEASON, RADIUS = rp.SEASON, rp.RADIUS
GRID = {"ears_c1": rp.GRID["ears_c1|0.2"], "ears_c1_full": rp.GRID["ears_c1|0.2"], "ears_c3": rp.GRID["ears_c3|0.2"], "ears_c3_full": rp.GRID["ears_c3|0.2"],
        "fixed_count_7d": rp.GRID["fixed_count_7d|"], "fixed_count_14d": rp.GRID["fixed_count_14d|"],
        "fixed_count_7d_rolling": rp.GRID["fixed_count_7d|"], "fixed_count_14d_rolling": rp.GRID["fixed_count_14d|"],
        "rate_per_100k": rp.GRID["rate_per_100k|"], "iedcr_500m_14d": rp.GRID["iedcr_500m_14d|"], "nea_150m_14d": rp.GRID["nea_150m_14d|"]}


def weights(datasets, work):
    for sim, d in zip(("sim1", "sim2"), datasets):
        lat, out = read_table(Path(d), "latent_cell_week", ["city", "h3_cell", "week_start", "true_new_symptomatic_onsets"]), {}
        for city, L in lat.groupby("city"):
            year, week = equity.week_bins(L.week_start)
            by_cell = equity.cell_year_matrix(L.h3_cell.to_numpy(), year, week, L.true_new_symptomatic_onsets)
            out[city] = {c: sum(realcheck.define_onset(a, baseline_weeks=16, min_count=5) is not None for a in y.values()) for c, y in by_cell.items()}
        with open(Path(work) / f"epidemics.{sim}.pkl", "wb") as fh:
            pickle.dump(out, fh)


def reports_before(cell, t, days):
    t = t - t.min()
    span = int(t.max()) + days * rp.WEEK // 7 + 1
    key = cell.astype("int64") * span + t
    s = np.sort(key)
    lower = np.maximum(key - days * rp.WEEK // 7, cell.astype("int64") * span - 1)
    return np.searchsorted(s, key, "right") - np.searchsorted(s, lower, "right")


def run(sim, city, first, end, work):
    with open(Path(work) / f"{sim}.{city}.pkl", "rb") as fh:
        D = pickle.load(fh)
    with open(Path(work) / f"epidemics.{sim}.pkl", "rb") as fh:
        epidemics = pickle.load(fh)[city]
    cw, cells = D["cw"], sorted(D["cw"].h3_cell.unique())
    index, shape, cell_set = {c: i for i, c in enumerate(cells)}, (len(cells), SEASON), set(cells)
    residents = np.array([D["pop"].get(c, 0) for c in cells], float)
    n_epidemics = np.array([epidemics.get(c, 0) for c in cells], float)
    P_CENTRE = {"cells": None, "residents": residents / residents.sum()}
    P_CENTRE["epidemics"] = n_epidemics / n_epidemics.sum() if n_epidemics.sum() >= rb.MIN_NATURAL_EPIDEMICS else P_CENTRE["residents"]
    pop = np.maximum(np.array([D["pop"].get(c, 1) for c in cells], float), 1)
    w0, planned = pd.Timestamp(D["weeks"][-SEASON]).value, int(min(40, max(1, D["n"] // 5)))
    cell_of = lambda la, lo: np.array([index.get(h3.latlng_to_cell(p, q, 8), -1) for p, q in zip(la, lo)], int)
    week_of = lambda t: ((t - w0) // rp.WEEK).astype(int)
    la, lo, tb = rp.points(D["base"])
    ref = float(la.mean())
    xy = lambda p, q: np.asarray(cbs._xy(pd.Series(p), pd.Series(q), ref))
    xb, bc = xy(la, lo), cell_of(la, lo)
    own = {k: rp.neighbours(xb, tb, xb, tb, r) for k, r in RADIUS.items()}
    out = []
    for seed in range(first, end):
        for centre_by in CENTRES:
            rng = np.random.default_rng([seed, zlib.crc32(city.encode())])
            for n in range(planned, 0, -1):
                try:
                    tr, info = cellbench.inject_cell_outbreaks(cw, n, D["sizes"], rng, centre_p=P_CENTRE[centre_by])
                    break
                except ValueError:
                    continue
            tr = cellbench.thin_outbreaks(tr, D["yields"], rng)
            tr, _, _ = cellbench.distort_truth(tr, "none", rng)
            P = cbs.points_from_cell_weeks(tr, rng)
            own_rng = np.random.default_rng([seed, zlib.crc32(city.encode()), 11])
            centre = dict(zip(info.outbreak_id, info.centre))
            prints = [(o, pd.Timestamp(s), set(cellbench._footprint_cells(c, cell_set))) for o, s, c in zip(info.outbreak_id, info.start_week, info.centre)]
            ob_of = ps.outbreak_of_points(P, prints) if len(P) else np.zeros(0, int)
            nw = tr.week.nunique()
            grid = lambda col: tr[col].to_numpy(int).reshape(len(cells), nw)
            ob, base, extra = grid("outbreak_id")[:, -SEASON:], grid("baseline_count").astype(float), grid("outbreak_cases").astype(float)
            foot = [(np.where((ob == o).any(1))[0], np.where((ob == o).any(0))[0]) for o in np.unique(ob[ob >= 0])]
            weeks = {w: i for i, w in enumerate(np.sort(tr.week.unique()))}
            for placement in PLACEMENTS:
                Q = ps.moved(P, ob_of, centre, {o: c for o, _, c in prints}, placement, own_rng)
                pa, po, tp = rp.points(Q) if len(Q) else (np.zeros(0), np.zeros(0), np.zeros(0, "int64"))
                xp, pc = (xy(pa, po) if len(Q) else np.zeros((0, 2))), cell_of(pa, po)
                z = base + extra
                if placement == "within_200m" and len(P):
                    z = base.copy()
                    np.add.at(z, (pc, [weeks[w] for w in cellbench._week_start(P.submitted_at).to_numpy()]), 1)
                assert z.sum() == (base + extra).sum()
                c = z[:, -SEASON:]
                S = {"ears_c1": rp.ears(c, 0, .2), "ears_c1_full": rp.ears(z, 0, .2)[:, -SEASON:], "ears_c3": rp.ears_c3(c, .2), "ears_c3_full": rp.ears_c3(z, .2)[:, -SEASON:],
                     "fixed_count_7d": c, "fixed_count_14d": c + z[:, -SEASON - 1:-1], "rate_per_100k": c / pop[:, None] * 1e5}
                for k, r in RADIUS.items():
                    S[k[:-1]] = np.maximum(rp.cell_week_max(bc, week_of(tb), own[k] + rp.neighbours(xb, tb, xp, tp, r), shape),
                                           rp.cell_week_max(pc, week_of(tp), rp.neighbours(xp, tp, xb, tb, r) + rp.neighbours(xp, tp, xp, tp, r), shape))
                ac, at = np.concatenate([bc, pc]), np.concatenate([tb, tp])
                for days in (7, 14):
                    S[f"fixed_count_{days}d_rolling"] = rp.cell_week_max(ac, week_of(at), reports_before(ac, at, days), shape)
                for k, g in GRID.items():
                    v = np.sort(S[k][ob < 0])
                    d = np.array([rp.first_true((S[k][np.ix_(a, t)][:, :, None] >= g).any(0)) for a, t in foot])
                    out.append({"seed": seed, "centre": centre_by, "placement": placement, "rule": k, "outbreaks": len(foot) / planned,
                                "false_alarms": (len(v) - np.searchsorted(v, g, "left")) / len(v) * 52, "delay": d.mean(0),
                                "detected": (d < [[len(t)] for _, t in foot]).mean(0)})
    with open(Path(work) / f"design.{sim}.{city}.{first}.pkl", "wb") as fh:
        pickle.dump(out, fh)


def summarise(work, out):
    rows = []
    for sim in ("sim1", "sim2"):
        for city in sorted({p.name.split(".")[2] for p in Path(work).glob(f"design.{sim}.*.pkl")}):
            rec = {}
            for p in sorted(Path(work).glob(f"design.{sim}.{city}.*.pkl")):
                with open(p, "rb") as fh:
                    for q in pickle.load(fh):
                        rec.setdefault((q["centre"], q["placement"], q["rule"]), []).append(q)
            for (centre, placement, rule), x in rec.items():
                assert sorted(q["seed"] for q in x) == list(range(1001, 1101)), (sim, city, rule)
                rows.append(pd.DataFrame({"simulator": sim, "city": city, "centre": centre, "placement": placement, "rule": rule, "threshold": GRID[rule],
                                          **{c: np.mean([q[c] for q in x], 0) for c in ("false_alarms", "delay", "detected", "outbreaks")}}))
    pd.concat(rows).to_csv(Path(out) / "outbreak_design_curves.csv.gz", index=False, float_format="%.6g", compression={"method": "gzip", "mtime": 0})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "weights":
        weights(a[1:3], a[3])
    elif a[0] == "run":
        run(a[1], a[2], int(a[3]), int(a[4]), a[5])
    else:
        summarise(a[1], a[2])
