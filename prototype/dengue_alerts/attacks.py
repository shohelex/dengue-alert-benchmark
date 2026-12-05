import h3
import numpy as np
import pandas as pd

from .privacy import METRES_PER_DEG_LAT, planar_laplace, suppress_small


def candidate_places(cells, res=9):
    rows = []
    parent_res = None
    for c, p in zip(cells["h3"], cells["pop"]):
        parent_res = parent_res or h3.get_resolution(c)
        kids = list(h3.cell_to_children(c, res))
        for k in kids:
            la, lo = h3.cell_to_latlng(k)
            rows.append((k, c, la, lo, float(p) / len(kids)))
    out = pd.DataFrame(rows, columns=["h3", "parent", "lat", "lon", "pop"])
    out["prior"] = out["pop"] / out["pop"].sum()
    return out


def _metres(places):
    lat0 = float(places["lat"].mean())
    return (places["lat"].to_numpy() * METRES_PER_DEG_LAT,
            places["lon"].to_numpy() * METRES_PER_DEG_LAT * np.cos(np.radians(lat0)), lat0)


def home_inference(true_lat, true_lon, places, epsilon_per_m, n_reports, rng, stable_noise=False, chunk=200):
    true_lat, true_lon = np.asarray(true_lat, float), np.asarray(true_lon, float)
    y_c, x_c, lat0 = _metres(places)
    log_prior = np.log(np.maximum(places["prior"].to_numpy(), 1e-300))
    parents = places["parent"].to_numpy()
    res = h3.get_resolution(parents[0])
    true_parent = np.array([h3.latlng_to_cell(a, b, res) for a, b in zip(true_lat, true_lon)], dtype=object)
    uniq = pd.unique(parents)
    parent_idx = pd.Series(np.arange(uniq.size), index=uniq)
    p_i = parent_idx.reindex(parents).to_numpy()
    n = true_lat.size
    hits, errors = np.zeros(n, bool), np.zeros(n)
    for start in range(0, n, chunk):
        idx = np.arange(start, min(start + chunk, n))
        ll = np.tile(log_prior, (idx.size, 1))
        draws = 1 if stable_noise else n_reports
        for _ in range(draws):
            rlat, rlon = planar_laplace(true_lat[idx], true_lon[idx], epsilon_per_m, rng)
            d = np.hypot((rlat * METRES_PER_DEG_LAT)[:, None] - y_c[None, :],
                         (rlon * METRES_PER_DEG_LAT * np.cos(np.radians(lat0)))[:, None] - x_c[None, :])
            ll -= epsilon_per_m * d
        post = np.exp(ll - ll.max(axis=1, keepdims=True))
        by_parent = np.stack([np.bincount(p_i, weights=row, minlength=uniq.size) for row in post])
        best = by_parent.argmax(axis=1)
        hits[idx] = uniq[best] == true_parent[idx]
        place = ll.argmax(axis=1)
        errors[idx] = np.hypot(y_c[place] - true_lat[idx] * METRES_PER_DEG_LAT,
                               x_c[place] - true_lon[idx] * METRES_PER_DEG_LAT * np.cos(np.radians(lat0)))
    return {"home_cell_hit": float(hits.mean()), "median_error_m": float(np.median(errors))}


def prior_only_hit(true_lat, true_lon, places):
    res = h3.get_resolution(places["parent"].iloc[0])
    best = places.groupby("parent")["pop"].sum().idxmax()
    cells = [h3.latlng_to_cell(a, b, res) for a, b in zip(true_lat, true_lon)]
    return float(np.mean(np.array(cells, dtype=object) == best))


def auc(score_in, score_out):
    a, b = np.asarray(score_in, float), np.asarray(score_out, float)
    values, counts_b = np.unique(b, return_counts=True)
    below = np.concatenate([[0], np.cumsum(counts_b)])
    lo = np.searchsorted(values, a, side="left")
    hi = np.searchsorted(values, a, side="right")
    wins = below[lo] + 0.5 * (below[hi] - below[lo])
    return float(wins.mean() / b.size)


def membership_auc(counts, epsilon, k, rng, n=200000):
    c = rng.choice(np.asarray(counts, float), n)

    def release(x):
        v = np.clip(np.round(x + rng.laplace(0.0, 1.0 / epsilon, n)), 0, None)
        return np.where(suppress_small(v, k), v - c, -1e9)

    return auc(release(c + 1), release(c))
