import pickle
import sys
import zlib
from pathlib import Path

import h3
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_common_rate_replay as rp
from dengue_alerts import cbs, cellbench
from dengue_alerts.privacy import METRES_PER_DEG_LAT

PLACEMENTS = ("spread", "cell_place", "one_place", "one_place_all", "within_200m")
NEAR = 200.0
GRID = {k: rp.GRID[k] for k in ("ears_c1|0.2", "fixed_count_7d|", "fixed_count_14d|", "iedcr_500m_14d|", "nea_150m_14d|")}
SEASON, RADIUS = rp.SEASON, rp.RADIUS


def point_in(cell, rng):
    b = np.array(h3.cell_to_boundary(cell))
    while True:
        p = rng.uniform(b.min(0), b.max(0))
        if h3.latlng_to_cell(p[0], p[1], 8) == cell:
            return p


def moved(P, outbreak, centre, area, placement, rng):
    if placement == "spread" or not len(P):
        return P
    P = P.copy()
    key = list(zip(outbreak, P.h3_cell)) if placement == "cell_place" else list(outbreak)
    at = {k: point_in(k[1] if placement == "cell_place" else centre[k], rng) for k in dict.fromkeys(key)}
    P[["lat", "lon"]] = np.array([at[k] for k in key])
    if placement == "within_200m":
        q = P[["lat", "lon"]].to_numpy(copy=True)
        for i, o in enumerate(outbreak):
            while True:
                a, d = rng.uniform(0, 2 * np.pi), NEAR * np.sqrt(rng.uniform())
                la = at[o][0] + d * np.sin(a) / METRES_PER_DEG_LAT
                lo = at[o][1] + d * np.cos(a) / (METRES_PER_DEG_LAT * np.cos(np.radians(at[o][0])))
                if h3.latlng_to_cell(la, lo, 8) in area[o]:
                    q[i] = la, lo
                    break
        P[["lat", "lon"]] = q
    return P


def outbreak_of_points(P, footprints):
    week = cellbench._week_start(P.submitted_at)
    out = np.full(len(P), -1)
    for i, (c, w) in enumerate(zip(P.h3_cell, week)):
        before = [(start, o) for o, start, cells in footprints if c in cells and start <= w]
        out[i] = max(before)[1]
    return out


def run(sim, city, first, end, work):
    with open(Path(work) / f"{sim}.{city}.pkl", "rb") as fh:
        D = pickle.load(fh)
    cw, cells = D["cw"], sorted(D["cw"].h3_cell.unique())
    index, shape = {c: i for i, c in enumerate(cells)}, (len(cells), SEASON)
    w0, n_outbreaks = pd.Timestamp(D["weeks"][-SEASON]).value, int(min(40, max(1, D["n"] // 5)))
    cell_of = lambda la, lo: np.array([index.get(h3.latlng_to_cell(p, q, 8), -1) for p, q in zip(la, lo)], int)
    week_of = lambda t: ((t - w0) // rp.WEEK).astype(int)
    la, lo, tb = rp.points(D["base"])
    ref = float(la.mean())
    xy = lambda p, q: np.asarray(cbs._xy(pd.Series(p), pd.Series(q), ref))
    xb, bc = xy(la, lo), cell_of(la, lo)
    own = {k: rp.neighbours(xb, tb, xb, tb, r) for k, r in RADIUS.items()}
    out = []
    for seed in range(first, end):
        rng = np.random.default_rng([seed, zlib.crc32(city.encode())])
        tr, info = cellbench.inject_cell_outbreaks(cw, n_outbreaks, D["sizes"], rng)
        tr = cellbench.thin_outbreaks(tr, D["yields"], rng)
        tr, _, _ = cellbench.distort_truth(tr, "none", rng)
        P = cbs.points_from_cell_weeks(tr, rng)
        own_rng = np.random.default_rng([seed, zlib.crc32(city.encode()), 9])
        centre = dict(zip(info.outbreak_id, info.centre))
        cell_set = set(cells)
        prints = [(o, pd.Timestamp(s), set(cellbench._footprint_cells(c, cell_set))) for o, s, c in zip(info.outbreak_id, info.start_week, info.centre)]
        area = {o: c for o, _, c in prints}
        ob_of = outbreak_of_points(P, prints) if len(P) else np.zeros(0, int)
        nw = tr.week.nunique()
        grid = lambda col: tr[col].to_numpy(int).reshape(len(cells), nw)
        ob, base, extra = grid("outbreak_id")[:, -SEASON:], grid("baseline_count").astype(float), grid("outbreak_cases").astype(float)
        assert extra.sum() == len(P)
        foot = [(np.where((ob == o).any(1))[0], np.where((ob == o).any(0))[0]) for o in np.unique(ob[ob >= 0])]
        weeks = {w: i for i, w in enumerate(np.sort(tr.week.unique()))}
        for placement in PLACEMENTS:
            Q = moved(P, ob_of, centre, area, placement, own_rng)
            z = base + extra
            pa, po, tp = rp.points(Q) if len(Q) else (np.zeros(0), np.zeros(0), np.zeros(0, "int64"))
            xp, pc = (xy(pa, po) if len(Q) else np.zeros((0, 2))), cell_of(pa, po)
            if placement in ("one_place_all", "within_200m") and len(P):
                z = base.copy()
                wk = cellbench._week_start(P.submitted_at).to_numpy()
                assert (pc >= 0).all()
                np.add.at(z, (pc, [weeks[w] for w in wk]), 1)
            assert z.sum() == (base + extra).sum()
            c = z[:, -SEASON:]
            before = z[:, -SEASON - 1] if nw > SEASON + 51 else np.zeros(len(cells))
            S = {"ears_c1|0.2": rp.ears(c, 0, 0.2), "fixed_count_7d|": c, "fixed_count_14d|": c + np.hstack([before[:, None], c[:, :-1]])}
            for k, r in RADIUS.items():
                S[k] = np.maximum(rp.cell_week_max(bc, week_of(tb), own[k] + rp.neighbours(xb, tb, xp, tp, r), shape),
                                  rp.cell_week_max(pc, week_of(tp), rp.neighbours(xp, tp, xb, tb, r) + rp.neighbours(xp, tp, xp, tp, r), shape))
            for k, g in GRID.items():
                v = np.sort(S[k][ob < 0])
                d = [rp.first_true((S[k][np.ix_(a, t)][:, :, None] >= g).any(0)) for a, t in foot]
                out.append({"seed": seed, "placement": placement, "rule": k.split("|")[0],
                            "false_alarms": (len(v) - np.searchsorted(v, g, "left")) / max(len(v), 1) * 52,
                            "delay": np.mean(d, 0), "detected": (np.array(d) < [[len(t)] for _, t in foot]).mean(0)})
    with open(Path(work) / f"placement.{sim}.{city}.{first}.pkl", "wb") as fh:
        pickle.dump(out, fh)


def summarise(work, out):
    rows = []
    for sim in ("sim1", "sim2"):
        for city in sorted({p.name.split(".")[2] for p in Path(work).glob(f"placement.{sim}.*.pkl")}):
            rec = []
            for p in sorted(Path(work).glob(f"placement.{sim}.{city}.*.pkl")):
                with open(p, "rb") as fh:
                    rec += pickle.load(fh)
            assert sorted({q["seed"] for q in rec}) == list(range(1001, 1101)), (sim, city)
            for placement in PLACEMENTS:
                for k, g in GRID.items():
                    x = [q for q in rec if q["placement"] == placement and q["rule"] == k.split("|")[0]]
                    rows.append(pd.DataFrame({"simulator": sim, "city": city, "placement": placement, "rule": k.split("|")[0], "threshold": g,
                                              **{c: np.mean([q[c] for q in x], 0) for c in ("false_alarms", "delay", "detected")}}))
    pd.concat(rows).to_csv(Path(out) / "placement_curves.csv.gz", index=False, float_format="%.8g", compression={"method": "gzip", "mtime": 0})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "run":
        run(a[1], a[2], int(a[3]), int(a[4]), a[5])
    else:
        summarise(a[1], a[2])
