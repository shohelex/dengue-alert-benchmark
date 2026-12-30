import pickle
import sys
import zlib
from pathlib import Path

import h3
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_benchmark as rb
from dengue_alerts import cbs, cellbench, equity, realcheck
from dengue_alerts.data import read_table

FLOORS = (0.2, 0.5, 1.0)
_C1 = np.unique(np.round(np.concatenate([np.arange(.1, 3, .1), np.arange(3, 20.01, .25), np.arange(.5, 6.01, .5),
                                         [5.01, 5.1, 5.2, 5.3, 5.4]]), 3))
_C3 = np.unique(np.round(np.concatenate([np.arange(.1, 3, .1), np.arange(3, 40.01, .5), np.arange(.5, 8.01, .5)]), 3))
GRID = {**{f"ears_c1|{m}": _C1 for m in FLOORS}, **{f"ears_c3|{m}": _C3 for m in FLOORS},
        "fixed_count_7d|": np.arange(1, 81.), "fixed_count_14d|": np.arange(1, 121.),
        "rate_per_100k|": np.unique(np.concatenate([[1, 2, 5, 10, 20, 50, 100, 200, 500], np.round(np.geomspace(1, 800, 60), 2)])),
        "rate_known_population|": np.unique(np.concatenate([[1, 2, 5, 10, 20, 50, 100, 200, 500], np.round(np.geomspace(1, 800, 60), 2)])),
        "iedcr_500m_14d|": np.arange(1, 121.), "nea_150m_14d|": np.arange(1, 81.)}
RADIUS = {"iedcr_500m_14d|": 500.0, "nea_150m_14d|": 150.0}
NATURAL = ("a", "b", "c")
WEEK = 7 * 86400 * 10 ** 9
WINDOW = 2 * WEEK
SEASON = 52


def naive(t):
    t = pd.to_datetime(t)
    return t.dt.tz_localize(None) if t.dt.tz is not None else t


def natural_masks(L, cells, weeks):
    cur, index = pd.DatetimeIndex(weeks[-SEASON:]), {c: i for i, c in enumerate(cells)}
    out = {k: np.zeros((len(cells), SEASON), bool) for k in NATURAL}
    year, week = equity.week_bins(L.week_start)
    for c, by_year in equity.cell_year_matrix(L.h3_cell.to_numpy(), year, week, L.true_new_symptomatic_onsets).items():
        if c not in index:
            continue
        for yr, a in by_year.items():
            on = realcheck.define_onset(a, baseline_weeks=16, min_count=5)
            if on is None:
                continue
            start = pd.Timestamp(year=yr, month=1, day=1)
            level = max(2 * max(float(np.median(a[:16])), .5), 5)
            last = np.where(a >= level)[0].max()
            for k, p, q in (("a", on, on + 9), ("b", on - 2, last + 3)):
                out[k][index[c]] |= (cur + pd.Timedelta(days=6) >= start + pd.Timedelta(days=7 * int(p))) & (cur < start + pd.Timedelta(days=7 * int(q)))
    for c, w, v in zip(L.h3_cell, naive(L.week_start), L.true_new_symptomatic_onsets):
        if v > 0 and c in index:
            out["c"][index[c]] |= (cur + pd.Timedelta(days=6) >= w) & (cur <= w + pd.Timedelta(days=20))
    return out


def prep(sim, dataset, work):
    d = Path(dataset)
    rep = read_table(d, "reports", ["report_id", "city", "stream", "reporter_type", "facility_id", "case_status", "submitted_at", "lat", "lon"])
    rep = rep[rep["case_status"].isin(rb.STATUSES) & rep["reporter_type"].isin(rb.CASE_TYPES)]
    rep = rep.merge(read_table(d, "ground_truth", ["report_id", "true_condition"]), on="report_id", how="left")
    lat = read_table(d, "latent_cell_week", ["city", "h3_cell", "week_start", "true_new_symptomatic_onsets"])
    cells = pd.read_csv(d / "cells.csv")
    pooled = [s for _, g in lat.groupby("city") for s in rb.natural_epidemic_sizes(g)]
    for city in sorted(cells.city.unique()):
        cc, r, L = cells[cells.city == city], rb.with_cells(rep[rep.city == city]), lat[lat.city == city]
        sizes, _ = rb.natural_outbreak_sizes(L, pooled)
        cw = cellbench.build_cell_weeks(r, cells=list(cc["h3"]))
        yields = cellbench.shrunken_yield(r[r.true_condition.eq("dengue")].groupby("h3_cell").size(),
                                          L.groupby("h3_cell")["true_new_symptomatic_onsets"].sum())
        weeks = np.sort(cw.week.unique())
        first = pd.Timestamp(weeks[-SEASON]) - pd.Timedelta(days=14)
        with open(Path(work) / f"{sim}.{city}.pkl", "wb") as fh:
            pickle.dump(dict(cw=cw, sizes=sizes, yields=yields, weeks=weeks, n=len(cc), pop=dict(zip(cc.h3, cc["pop"])),
                             base=r.loc[r.submitted_at >= first, ["lat", "lon", "submitted_at", "case_status"]],
                             masks=natural_masks(L, sorted(cw.h3_cell.unique()), weeks)), fh)


def ears(y, lag, floor):
    z = np.zeros(y.shape)
    for t in range(lag + 7, y.shape[1]):
        w = y[:, t - lag - 7:t - lag]
        z[:, t] = (y[:, t] - w.mean(1)) / np.maximum(w.std(1, ddof=1), floor)
    return z


def ears_c3(y, floor):
    s = np.hstack([np.zeros((len(y), 2)), np.maximum(ears(y, 2, floor) - 1, 0)])
    return s[:, 2:] + s[:, 1:-1] + s[:, :-2]


def points(df):
    return df.lat.to_numpy(float), df.lon.to_numpy(float), naive(df.submitted_at).to_numpy("datetime64[ns]").astype("int64")


def neighbours(xa, ta, xb, tb, radius):
    n = np.zeros(len(ta), int)
    if not len(ta) or not len(tb):
        return n
    o = np.argsort(tb)
    xb, tb = xb[o], tb[o]
    for s in range(int(ta.min()), int(ta.max()) + 1, WINDOW):
        a = np.where((ta >= s) & (ta < s + WINDOW))[0]
        j0, j1 = np.searchsorted(tb, [s - WINDOW, s + WINDOW])
        if len(a) and j1 > j0:
            t = tb[j0:j1]
            for i, nb in zip(a, cKDTree(xb[j0:j1]).query_ball_point(xa[a], radius)):
                if nb:
                    n[i] = int(((t[nb] <= ta[i]) & (t[nb] > ta[i] - WINDOW)).sum())
    return n


def cell_week_max(cell, week, n, shape):
    out, k = np.zeros(shape), (cell >= 0) & (week >= 0) & (week < shape[1])
    np.maximum.at(out, (cell[k], week[k]), n[k])
    return out


def first_true(h):
    return np.where(h.any(0), h.argmax(0), len(h))


def run(sim, city, first, end, work):
    with open(Path(work) / f"{sim}.{city}.pkl", "rb") as fh:
        D = pickle.load(fh)
    cw, cells = D["cw"], sorted(D["cw"].h3_cell.unique())
    index, shape = {c: i for i, c in enumerate(cells)}, (len(cells), SEASON)
    pop = np.array([max(D["pop"].get(c, 1), 1) for c in cells], float)
    known = np.array([c in D["pop"] for c in cells])
    w0, n_outbreaks = pd.Timestamp(D["weeks"][-SEASON]).value, int(min(40, max(1, D["n"] // 5)))
    cell_of = lambda la, lo: np.array([index.get(h3.latlng_to_cell(p, q, 8), -1) for p, q in zip(la, lo)], int)
    week_of = lambda t: ((t - w0) // WEEK).astype(int)
    la, lo, tb = points(D["base"])
    ref = float(la.mean())
    xy = lambda p, q: np.asarray(cbs._xy(pd.Series(p), pd.Series(q), ref))
    xb, bc = xy(la, lo), cell_of(la, lo)
    own = {k: neighbours(xb, tb, xb, tb, r) for k, r in RADIUS.items()}
    masks = {"": np.zeros(shape, bool), **D["masks"]}
    out, sizes = [], []
    for seed in range(first, end):
        rng = np.random.default_rng([seed, zlib.crc32(city.encode())])
        tr, _ = cellbench.inject_cell_outbreaks(cw, n_outbreaks, D["sizes"], rng)
        tr = cellbench.thin_outbreaks(tr, D["yields"], rng)
        tr, _, _ = cellbench.distort_truth(tr, "none", rng)
        nw = tr.week.nunique()
        grid = lambda col: tr[col].to_numpy(int).reshape(len(cells), nw)
        ob = grid("outbreak_id")[:, -SEASON:]
        P = cbs.points_from_cell_weeks(tr, rng)
        pa, po, tp = points(P) if len(P) else (np.zeros(0), np.zeros(0), np.zeros(0, "int64"))
        xp, pc = (xy(pa, po) if len(P) else np.zeros((0, 2))), cell_of(pa, po)
        S, S0 = {}, {}
        for T, z in ((S, grid("count").astype(float)), (S0, grid("baseline_count").astype(float))):
            c = z[:, -SEASON:]
            before = z[:, -SEASON - 1] if nw > SEASON + 51 else np.zeros(len(cells))
            for m in FLOORS:
                T[f"ears_c1|{m}"], T[f"ears_c3|{m}"] = ears(c, 0, m), ears_c3(c, m)
            T["fixed_count_7d|"] = c
            T["fixed_count_14d|"] = c + np.hstack([before[:, None], c[:, :-1]])
            T["rate_per_100k|"] = c / pop[:, None] * 1e5
            T["rate_known_population|"] = np.where(known[:, None], T["rate_per_100k|"], 0)
        for k, r in RADIUS.items():
            S0[k] = cell_week_max(bc, week_of(tb), own[k], shape)
            S[k] = np.maximum(cell_week_max(bc, week_of(tb), own[k] + neighbours(xb, tb, xp, tp, r), shape),
                              cell_week_max(pc, week_of(tp), neighbours(xp, tp, xb, tb, r) + neighbours(xp, tp, xp, tp, r), shape))
        foot = [(np.where((ob == o).any(1))[0], np.where((ob == o).any(0))[0]) for o in np.unique(ob[ob >= 0])]
        sizes += [(len(c), len(t)) for c, t in foot]
        for k, g in GRID.items():
            rec = {"seed": seed, "rule": k}
            last_week = np.hstack([np.full((len(cells), 1), -np.inf), S[k][:, :-1]])
            for f, mask in masks.items():
                free = (ob < 0) & ~mask
                v = np.sort(S[k][free])
                alerts = len(v) - np.searchsorted(v, g, "left")
                rec["fa" + f] = alerts / max(len(v), 1) * 52
                u = np.sort(np.minimum(S[k], last_week)[free])
                rec["runs" + f] = (alerts - (len(u) - np.searchsorted(u, g, "left"))) / max(len(v), 1) * 52
            d = {"": [], "_none": [], "_caused": []}
            for c, t in foot:
                a, b = S[k][np.ix_(c, t)][:, :, None] >= g, S0[k][np.ix_(c, t)][:, :, None] >= g
                for name, h in (("", a), ("_none", b), ("_caused", a & ~b)):
                    d[name].append(first_true(h.any(0)))
            for name, v in d.items():
                rec["delay" + name], rec["detected" + name] = np.mean(v, 0), (np.array(v) < [[len(t)] for _, t in foot]).mean(0)
            out.append(rec)
    with open(Path(work) / f"result.{sim}.{city}.{first}.pkl", "wb") as fh:
        pickle.dump((out, sizes), fh)


COLUMNS = {**{"runs" + k: "false_alarm_runs" + (k and f"_excl_{k}") for k in ("",) + NATURAL}, "fa": "false_alarms", "faa": "false_alarms_excl_a", "fab": "false_alarms_excl_b", "fac": "false_alarms_excl_c",
           "delay": "delay", "detected": "detected", "delay_none": "delay_without_outbreak", "detected_none": "detected_without_outbreak",
           "delay_caused": "delay_caused", "detected_caused": "detected_caused"}


def summarise(work, out):
    rows, sizes = [], []
    for sim in ("sim1", "sim2"):
        for city in sorted({p.name.split(".")[2] for p in Path(work).glob(f"result.{sim}.*.pkl")}):
            rec, ob = [], []
            for p in sorted(Path(work).glob(f"result.{sim}.{city}.*.pkl")):
                with open(p, "rb") as fh:
                    r, s = pickle.load(fh)
                rec, ob = rec + r, ob + s
            assert sorted({q["seed"] for q in rec}) == list(range(1001, 1101)), (sim, city)
            n = pd.DataFrame(ob, columns=["cells", "weeks"]).value_counts().sort_index()
            sizes += [(sim, city, c, w, k) for (c, w), k in n.items()]
            for k, g in GRID.items():
                x = [q for q in rec if q["rule"] == k]
                rule, floor = k.split("|")
                rows.append(pd.DataFrame({"simulator": sim, "city": city, "rule": rule, "sd_floor": floor, "threshold": g,
                                          **{name: np.mean([q[c] for q in x], 0) for c, name in COLUMNS.items()}}))
    gz = {"method": "gzip", "mtime": 0}
    Path(out).mkdir(parents=True, exist_ok=True)
    pd.concat(rows).to_csv(Path(out) / "replay_curves.csv.gz", index=False, float_format="%.8g", compression=gz)
    pd.DataFrame(sizes, columns=["simulator", "city", "cells", "weeks", "outbreaks"]).to_csv(Path(out) / "outbreak_areas.csv", index=False)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "prep":
        prep(a[1], a[2], a[3])
    elif a[0] == "run":
        run(a[1], a[2], int(a[3]), int(a[4]), a[5])
    else:
        summarise(a[1], a[2])
