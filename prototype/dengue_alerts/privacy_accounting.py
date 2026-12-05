import math

import h3
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from .privacy import METRES_PER_DEG_LAT, planar_laplace, reidentification_risk, stability_delta


def group_privacy(epsilon, delta=0.0, contribution_bound=1):
    c = math.ceil(contribution_bound)
    if c < 1:
        raise ValueError("contribution_bound must be >= 1")
    return c * epsilon, c * math.exp((c - 1) * epsilon) * delta


def basic_composition(epsilons, deltas=None):
    eps = np.asarray(epsilons, dtype=float)
    dl = np.zeros_like(eps) if deltas is None else np.asarray(deltas, dtype=float)
    return float(eps.sum()), float(dl.sum())


def advanced_composition(epsilons, deltas=None, delta_prime=1e-6):
    if not 0 < delta_prime < 1:
        raise ValueError("delta_prime must be in (0, 1)")
    eps = np.asarray(epsilons, dtype=float)
    dl = np.zeros_like(eps) if deltas is None else np.asarray(deltas, dtype=float)
    if eps.size == 0:
        return 0.0, 0.0
    e = math.sqrt(2.0 * math.log(1.0 / delta_prime) * float(np.sum(eps ** 2))) + float(np.sum(eps * np.expm1(eps)))
    return e, float(dl.sum()) + delta_prime


class Accountant:

    def __init__(self, contribution_bound=1):
        self.contribution_bound = math.ceil(contribution_bound)
        if self.contribution_bound < 1:
            raise ValueError("contribution_bound must be >= 1")
        self.ledger = []

    def spend(self, epsilon, delta=0.0, label=None):
        if not (math.isfinite(epsilon) and epsilon >= 0 and 0 <= delta < 1):
            raise ValueError("need finite epsilon >= 0 and 0 <= delta < 1")
        pe, pd_ = group_privacy(epsilon, delta, self.contribution_bound)
        self.ledger.append({"label": label, "epsilon": float(epsilon), "delta": float(delta),
                            "person_epsilon": pe, "person_delta": pd_})
        return pe, pd_

    def total(self, method="basic", delta_prime=1e-6):
        eps = [r["person_epsilon"] for r in self.ledger]
        dl = [r["person_delta"] for r in self.ledger]
        if method == "basic":
            return basic_composition(eps, dl)
        if method == "advanced":
            return advanced_composition(eps, dl, delta_prime)
        if method == "best":
            b, a = basic_composition(eps, dl), advanced_composition(eps, dl, delta_prime)
            return b if b[0] <= a[0] else a
        raise ValueError(f"unknown method {method!r}")

    def remaining(self, budget_epsilon, method="basic", delta_prime=1e-6):
        return budget_epsilon - self.total(method, delta_prime)[0]

    def to_frame(self):
        return pd.DataFrame(self.ledger, columns=["label", "epsilon", "delta", "person_epsilon", "person_delta"])


def season_budget(epsilon_count, max_per_season, k=None, fixed_domain=False):
    if max_per_season < 1:
        raise ValueError("max_per_season must be >= 1")
    delta = 0.0 if fixed_domain else min(1.0, max_per_season * stability_delta(epsilon_count, k))
    return max_per_season * epsilon_count, delta


def weekly_epsilon_for_budget(total_epsilon, n_weeks, contribution_bound=1, method="advanced",
                              delta_prime=1e-6):
    if int(n_weeks) < 1 or not total_epsilon > 0:
        raise ValueError("need n_weeks >= 1 and total_epsilon > 0")
    n_weeks = int(n_weeks)

    def spent(e):
        acc = Accountant(contribution_bound)
        for _ in range(n_weeks):
            acc.spend(e)
        return acc.total(method, delta_prime)[0]

    lo, hi = 0.0, float(total_epsilon)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if spent(mid) <= total_epsilon else (lo, mid)
    return lo


def _offset(lat, lon, r, theta):
    dlat = r * np.sin(theta) / METRES_PER_DEG_LAT
    dlon = r * np.cos(theta) / (METRES_PER_DEG_LAT * np.cos(np.radians(lat)))
    return lat + dlat, lon + dlon


def donut_mask(lat, lon, r_min_m, r_max_m, rng, uniform="area"):
    if not 0 <= r_min_m <= r_max_m:
        raise ValueError("need 0 <= r_min_m <= r_max_m")
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    if uniform == "area":
        r = np.sqrt(rng.uniform(r_min_m ** 2, r_max_m ** 2, size=lat.shape))
    elif uniform == "distance":
        r = rng.uniform(r_min_m, r_max_m, size=lat.shape)
    else:
        raise ValueError(f"unknown uniform {uniform!r}")
    theta = rng.uniform(0, 2 * np.pi, size=lat.shape)
    return _offset(lat, lon, r, theta)


def displacement_m(lat, lon, masked_lat, masked_lon):
    lat = np.asarray(lat, dtype=float)
    dlat = (np.asarray(masked_lat, dtype=float) - lat) * METRES_PER_DEG_LAT
    dlon = (np.asarray(masked_lon, dtype=float) - np.asarray(lon, dtype=float)) * METRES_PER_DEG_LAT * np.cos(np.radians(lat))
    return np.hypot(dlat, dlon)


def pop_points_from_cells(cells, cell_col="h3", pop_col="pop", child_res=None):
    rows = []
    for c, p in zip(cells[cell_col], cells[pop_col]):
        kids = [c] if child_res is None else list(h3.cell_to_children(c, child_res))
        for k in kids:
            la, lo = h3.cell_to_latlng(k)
            rows.append((la, lo, float(p) / len(kids)))
    return pd.DataFrame(rows, columns=["lat", "lon", "pop"])


def _pop_arrays(pop_points):
    if isinstance(pop_points, pd.DataFrame):
        w = pop_points["pop"].to_numpy(float) if "pop" in pop_points else np.ones(len(pop_points))
        return pop_points["lat"].to_numpy(float), pop_points["lon"].to_numpy(float), w
    a = np.asarray(pop_points, dtype=float)
    w = a[:, 2] if a.shape[1] > 2 else np.ones(len(a))
    return a[:, 0], a[:, 1], w


def k_anonymity(lat, lon, masked_lat, masked_lon, pop_points):
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    plat, plon, w = _pop_arrays(pop_points)
    keep = np.isfinite(plat) & np.isfinite(plon) & np.isfinite(w)
    plat, plon, w = plat[keep], plon[keep], w[keep]
    r = displacement_m(lat, lon, masked_lat, masked_lon)
    out = np.full(lat.shape, np.nan)
    ok = np.isfinite(r)
    if not ok.any():
        return out
    lat0 = float(np.mean(lat[ok]))
    kx = METRES_PER_DEG_LAT * math.cos(math.radians(lat0))
    tree = cKDTree(np.column_stack([plon * kx, plat * METRES_PER_DEG_LAT]).reshape(-1, 2))
    xy = np.column_stack([lon[ok] * kx, lat[ok] * METRES_PER_DEG_LAT])
    if np.all(w == 1.0):
        out[ok] = tree.query_ball_point(xy, r[ok], return_length=True)
    else:
        idx = tree.query_ball_point(xy, r[ok])
        out[ok] = [w[i].sum() for i in idx]
    return out


def expected_k_donut(density_per_km2, r_min_m, r_max_m, uniform="area"):
    if uniform == "area":
        er2 = (r_min_m ** 2 + r_max_m ** 2) / 2.0
    elif r_max_m == r_min_m:
        er2 = r_min_m ** 2
    else:
        er2 = (r_max_m ** 3 - r_min_m ** 3) / (3.0 * (r_max_m - r_min_m))
    return density_per_km2 / 1e6 * math.pi * er2


def expected_k_laplace(density_per_km2, epsilon_per_m):
    return density_per_km2 / 1e6 * math.pi * 6.0 / epsilon_per_m ** 2


def donut_radii_for_k(k_min, k_max, density_per_km2):
    d = density_per_km2 / 1e6
    return math.sqrt(k_min / (math.pi * d)), math.sqrt(k_max / (math.pi * d))


def _cells(lat, lon, res):
    return np.array([h3.latlng_to_cell(a, b, res) for a, b in zip(lat, lon)], dtype=object)


def _top_cells(counts, k):
    s = counts.sort_values(ascending=False, kind="stable")
    return set(s.index[:k])


def compare_masks(lat, lon, rng, pop_points=None, laplace_eps_per_m=(0.02, 0.01),
                  donut_radii_m=((50.0, 200.0), (100.0, 400.0)), res=8, top_share=0.1, n_rep=3,
                  k_floor=5):
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    finite = np.isfinite(lat) & np.isfinite(lon)
    lat, lon = lat[finite], lon[finite]
    if lat.size == 0:
        raise ValueError("compare_masks needs at least one point with finite coordinates")
    true_cells = _cells(lat, lon, res)
    true_counts = pd.Series(true_cells).value_counts()
    k_top = max(1, int(round(top_share * len(true_counts))))
    true_top = _top_cells(true_counts, k_top)

    settings = [("planar_laplace", f"eps={e:g}/m", lambda e=e: planar_laplace(lat, lon, e, rng))
                for e in laplace_eps_per_m]
    settings += [("donut", f"r={a:g}-{b:g} m", lambda a=a, b=b: donut_mask(lat, lon, a, b, rng))
                 for a, b in donut_radii_m]
    rows = []
    for mech, param, fn in settings:
        reps = []
        for _ in range(n_rep):
            mlat, mlon = fn()
            d = displacement_m(lat, lon, mlat, mlon)
            mcells = _cells(mlat, mlon, res)
            mcounts = pd.Series(mcells).value_counts()
            allc = true_counts.index.union(mcounts.index)
            tc = true_counts.reindex(allc, fill_value=0)
            mc = mcounts.reindex(allc, fill_value=0)
            mtop = _top_cells(mc, k_top)
            rec = {"mean_disp_m": d.mean(), "median_disp_m": np.median(d), "min_disp_m": d.min(),
                   "risk_50m": reidentification_risk(lat, lon, mlat, mlon, 50.0),
                   "same_cell_share": float(np.mean(mcells == true_cells)),
                   "count_l1_share": float(np.abs(tc - mc).sum()) / max(2 * lat.size, 1),
                   "hotspot_jaccard": len(true_top & mtop) / max(len(true_top | mtop), 1)}
            if pop_points is not None:
                k = k_anonymity(lat, lon, mlat, mlon, pop_points)
                rec["median_k"] = float(np.median(k))
                rec[f"share_k_below_{k_floor}"] = float(np.mean(k < k_floor))
            reps.append(rec)
        row = {"mechanism": mech, "setting": param}
        row.update(pd.DataFrame(reps).mean().to_dict())
        rows.append(row)
    return pd.DataFrame(rows)
