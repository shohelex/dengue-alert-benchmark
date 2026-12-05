import h3
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .cellbench import _week_start
from .privacy import METRES_PER_DEG_LAT


def _xy(lat, lon, lat0):
    return np.column_stack([np.asarray(lon, float) * METRES_PER_DEG_LAT * np.cos(np.radians(lat0)),
                            np.asarray(lat, float) * METRES_PER_DEG_LAT])


def _select(reports, statuses, lat_col, lon_col, time_col):
    sel = reports[reports["case_status"].isin(statuses)] if "case_status" in reports else reports
    sel = sel.dropna(subset=[lat_col, lon_col, time_col])
    out = pd.DataFrame({"lat": sel[lat_col].to_numpy(float), "lon": sel[lon_col].to_numpy(float),
                        "time": pd.to_datetime(sel[time_col]).to_numpy(), "row": sel.index.to_numpy()})
    if "city" in sel:
        out["city"] = sel["city"].to_numpy()
    return out.sort_values("time", kind="stable").reset_index(drop=True)


def cbs_alerts(reports, radius_m=500.0, window_days=14, min_cases=3, statuses=("suspected", "confirmed"),
               lat_col="lat", lon_col="lon", time_col="submitted_at"):
    pts = _select(reports, statuses, lat_col, lon_col, time_col)
    cols = ["row", "time", "lat", "lon", "n_cases"] + (["city"] if "city" in pts else [])
    if pts.empty:
        return pd.DataFrame(columns=cols)
    xy = _xy(pts["lat"], pts["lon"], float(pts["lat"].mean()))
    t = pts["time"].to_numpy("datetime64[ns]")
    win = np.timedelta64(int(window_days * 86400), "s")
    block_start = t[0]
    n_cases = np.zeros(len(pts), int)
    while block_start <= t[-1]:
        block_end = block_start + win
        a = np.where((t >= block_start) & (t < block_end))[0]
        if a.size:
            c = np.where((t >= block_start - win) & (t < block_end))[0]
            tree = cKDTree(xy[c])
            for start in range(0, a.size, 500):
                chunk = a[start:start + 500]
                for i, nb in zip(chunk, tree.query_ball_point(xy[chunk], radius_m)):
                    nb = c[np.asarray(nb, dtype=int)]
                    n_cases[i] = int(np.sum((t[nb] <= t[i]) & (t[nb] > t[i] - win)))
        block_start = block_end
    hit = n_cases >= min_cases
    out = pts.loc[hit].assign(n_cases=n_cases[hit])
    return out[cols].reset_index(drop=True)


def cbs_clusters(alerts, radius_m=500.0, window_days=14):
    if alerts.empty:
        return alerts.assign(cluster=pd.Series(dtype=int)), pd.DataFrame(
            columns=["cluster", "first_alert", "last_alert", "n_alerts", "lat", "lon"])
    a = alerts.sort_values("time", kind="stable").reset_index(drop=True)
    xy = _xy(a["lat"], a["lon"], float(a["lat"].mean()))
    pairs = cKDTree(xy).query_pairs(radius_m, output_type="ndarray")
    t = a["time"].to_numpy("datetime64[ns]")
    if len(pairs):
        close = np.abs(t[pairs[:, 0]] - t[pairs[:, 1]]) <= np.timedelta64(int(window_days * 86400), "s")
        pairs = pairs[close]
    n = len(a)
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)) if len(pairs) else \
        coo_matrix((n, n))
    _, labels = connected_components(graph, directed=False)
    a["cluster"] = labels
    first = a.groupby("cluster").head(1).set_index("cluster")
    summary = pd.DataFrame({"first_alert": a.groupby("cluster")["time"].min(),
                            "last_alert": a.groupby("cluster")["time"].max(),
                            "n_alerts": a.groupby("cluster").size(),
                            "lat": first["lat"], "lon": first["lon"]}).reset_index()
    return a, summary


def cell_week_flags(alerts, res=8):
    if alerts.empty:
        return pd.DataFrame({"h3_cell": pd.Series(dtype=object), "week": pd.Series(dtype="datetime64[ns]"),
                             "alert": pd.Series(dtype=bool)})
    cells = [h3.latlng_to_cell(a, b, res) for a, b in zip(alerts["lat"], alerts["lon"])]
    df = pd.DataFrame({"h3_cell": cells, "week": _week_start(alerts["time"]).to_numpy()})
    return df.drop_duplicates().assign(alert=True).reset_index(drop=True)


def alert_burden(n_events, population, months):
    return 1000.0 * n_events / max(population, 1) / max(months, 1e-9)


def points_from_cell_weeks(cell_weeks, rng, count_col="outbreak_cases", status="suspected"):
    rows = cell_weeks[cell_weeks[count_col] > 0]
    out = []
    for cell, week, n in zip(rows["h3_cell"], rows["week"], rows[count_col].astype(int)):
        boundary = np.array(h3.cell_to_boundary(cell))
        lo, hi = boundary.min(axis=0), boundary.max(axis=0)
        got = []
        while len(got) < n:
            cand = rng.uniform(lo, hi, size=(4 * n, 2))
            got.extend(p for p in cand if h3.latlng_to_cell(p[0], p[1], h3.get_resolution(cell)) == cell)
        got = np.array(got[:n])
        days = pd.to_datetime(week) + pd.to_timedelta(rng.uniform(0, 7, size=n), unit="D")
        out.append(pd.DataFrame({"lat": got[:, 0], "lon": got[:, 1], "submitted_at": days,
                                 "case_status": status, "h3_cell": cell}))
    if not out:
        return pd.DataFrame(columns=["lat", "lon", "submitted_at", "case_status", "h3_cell"])
    return pd.concat(out, ignore_index=True)
