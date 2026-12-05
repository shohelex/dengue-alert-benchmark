import json
import re
import warnings

import h3
import numpy as np
import pandas as pd
from scipy import sparse
from shapely.geometry import Point, shape

from .config import RAW_DIR

EARTH_RADIUS_KM = 6371.0
METRES_PER_DEG_LAT = 111_320.0


def normalise_city(name):
    s = str(name).lower()
    s = re.sub(r"city corporation|city corp\.?|\bcc\b|corporation", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    s = " ".join(s.split())
    aliases = {
        "dncc": "dhaka_north", "dhaka north": "dhaka_north", "north dhaka": "dhaka_north",
        "dscc": "dhaka_south", "dhaka south": "dhaka_south", "south dhaka": "dhaka_south",
        "chittagong": "chattogram", "chattogram": "chattogram",
        "comilla": "cumilla", "cumilla": "cumilla",
        "barisal": "barishal", "barishal": "barishal",
        "gazipur": "gazipur", "narayanganj": "narayanganj", "khulna": "khulna",
        "rajshahi": "rajshahi", "sylhet": "sylhet", "rangpur": "rangpur",
        "mymensingh": "mymensingh",
    }
    if s in aliases:
        return aliases[s]
    for alias, key in aliases.items():
        if alias in s:
            return key
    return s.replace(" ", "_")


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def load_boundaries():
    path = RAW_DIR / "boundaries" / "city_corporations.geojson"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        gj = json.load(f)
    out = {}
    for feat in gj["features"]:
        props = feat.get("properties", {})
        name = props.get("city") or props.get("name") or props.get("NAME")
        if name is None:
            continue
        out[normalise_city(name)] = shape(feat["geometry"])
    return out


def load_census_population():
    folder = RAW_DIR / "population"
    if not folder.exists():
        return {}
    for path in folder.glob("*census*.csv"):
        df = pd.read_csv(path)
        name_col = next((c for c in df.columns if c.lower() in ("city", "city_corporation", "name")), None)
        pop_col = next((c for c in df.columns if "pop" in c.lower()), None)
        if name_col and pop_col:
            vals = pd.to_numeric(df[pop_col], errors="coerce")
            return {normalise_city(n): float(v) for n, v in zip(df[name_col], vals) if pd.notna(v)}
    return {}


def load_population_points(city_keys, boundaries, cities_cfg, rng):
    path = RAW_DIR / "population" / "city_population_grid.csv.gz"
    frames = []
    have = set()
    if path.exists():
        df = pd.read_csv(path)
        df.columns = [c.lower() for c in df.columns]
        df["city_key"] = df["city"].map(normalise_city)
        df = df[df["city_key"].isin(city_keys) & (df["pop"] > 0)]
        frames.append(df[["city_key", "lon", "lat", "pop"]])
        have = set(df["city_key"].unique())
    for key in city_keys:
        if key in have:
            continue
        warnings.warn(f"No population grid for {key}; using a uniform lattice fallback.")
        frames.append(_lattice_points(key, boundaries.get(key), cities_cfg["cities"][key], rng))
    return pd.concat(frames, ignore_index=True)


def _lattice_points(key, geom, city_cfg, rng):
    lat0, lon0 = city_cfg["centroid_fallback"]
    step_lat = 100 / METRES_PER_DEG_LAT
    step_lon = step_lat / np.cos(np.radians(lat0))
    if geom is not None:
        minx, miny, maxx, maxy = geom.bounds
    else:
        radius_deg = np.sqrt(city_cfg["population_fallback"] / 25_000 / np.pi) / 111.32
        minx, maxx = lon0 - radius_deg / np.cos(np.radians(lat0)), lon0 + radius_deg / np.cos(np.radians(lat0))
        miny, maxy = lat0 - radius_deg, lat0 + radius_deg
    lons = np.arange(minx, maxx, step_lon)
    lats = np.arange(miny, maxy, step_lat)
    glon, glat = np.meshgrid(lons, lats)
    glon, glat = glon.ravel(), glat.ravel()
    if geom is not None:
        keep = np.array([geom.contains(Point(x, y)) for x, y in zip(glon, glat)])
    else:
        keep = haversine_km(lat0, lon0, glat, glon) <= radius_deg * 111.32
    glon, glat = glon[keep], glat[keep]
    pop = rng.lognormal(0, 0.8, size=glon.size)
    return pd.DataFrame({"city_key": key, "lon": glon, "lat": glat, "pop": pop})


class Geography:

    def __init__(self, points, census, cities_cfg, params, rng):
        res = params("geography.h3_resolution")
        points = points.copy()
        points["h3"] = [h3.latlng_to_cell(la, lo, res) for la, lo in zip(points["lat"], points["lon"])]

        for key, grp in points.groupby("city_key"):
            target = census.get(key, cities_cfg["cities"][key]["population_fallback"])
            points.loc[grp.index, "pop"] = grp["pop"] * (target / grp["pop"].sum())

        by_city = points.groupby(["h3", "city_key"], as_index=False).agg(pop=("pop", "sum"))
        owner = by_city.sort_values("pop", ascending=False).drop_duplicates("h3")[["h3", "city_key"]]
        cells = (by_city.groupby("h3", as_index=False).agg(pop=("pop", "sum"))
                 .merge(owner, on="h3")[["city_key", "h3", "pop"]]
                 .sort_values(["city_key", "h3"], ignore_index=True))
        cells = cells[cells["pop"] >= 50].reset_index(drop=True)
        latlng = np.array([h3.cell_to_latlng(c) for c in cells["h3"]])
        cells["lat"], cells["lon"] = latlng[:, 0], latlng[:, 1]
        self.cells = cells
        self.n = len(cells)
        self.index_of = {c: i for i, c in enumerate(cells["h3"])}
        self.pop = cells["pop"].to_numpy()
        self.city_keys = sorted(cells["city_key"].unique())
        self.city_of_cell = cells["city_key"].to_numpy()

        pts = points[points["h3"].isin(list(self.index_of))].copy()
        pts["cell"] = pts["h3"].map(self.index_of)
        pts = pts.sort_values(["cell", "pop"], ignore_index=True)
        cum = pts.groupby("cell")["pop"].cumsum() / pts.groupby("cell")["pop"].transform("sum")
        self._pt_key = pts["cell"].to_numpy() + cum.to_numpy()
        self._pt_lat = pts["lat"].to_numpy()
        self._pt_lon = pts["lon"].to_numpy()

        self.risk = self._smooth_field(rng, params("geography.spatial_risk_sd"),
                                       params("geography.spatial_risk_smoothing_rings"))
        self.ses = self._smooth_field(rng, 1.0, params("geography.spatial_risk_smoothing_rings"), log=False)
        self.commute = self._commute_matrix(params)

    def _smooth_field(self, rng, sd, rings, log=True):
        z = rng.standard_normal(self.n)
        nbrs = [[self.index_of[c] for c in h3.grid_disk(cell, rings) if c in self.index_of]
                for cell in self.cells["h3"]]
        sm = np.array([z[nb].mean() for nb in nbrs])
        sm = (sm - sm.mean()) / (sm.std() + 1e-12)
        return np.exp(sd * sm - sd ** 2 / 2) if log else sm

    def evolve_risk(self, rng, params):
        rho = params("geography.spatial_risk_year_correlation")
        sd = params("geography.spatial_risk_sd")
        old = (np.log(self.risk) + sd ** 2 / 2) / sd
        new = self._smooth_field(rng, sd, params("geography.spatial_risk_smoothing_rings"))
        new_z = (np.log(new) + sd ** 2 / 2) / sd
        z = rho * old + np.sqrt(1 - rho ** 2) * new_z
        self.risk = np.exp(sd * z - sd ** 2 / 2)

    def _commute_matrix(self, params):
        lat, lon = self.cells["lat"].to_numpy(), self.cells["lon"].to_numpy()
        k = min(params("geography.commute_top_k"), self.n - 1)
        rows, cols, vals = [], [], []
        for i in range(self.n):
            d = haversine_km(lat[i], lon[i], lat, lon)
            w = self.pop * np.exp(-d / params("geography.commute_kernel_km"))
            w[i] = 0.0
            w[d > params("geography.max_commute_km")] = 0.0
            if w.sum() == 0:
                continue
            top = np.argpartition(-w, k)[:k] if k < self.n else np.arange(self.n)
            top = top[w[top] > 0]
            rows.extend([i] * len(top))
            cols.extend(top.tolist())
            vals.extend((w[top] / w[top].sum()).tolist())
        return sparse.csr_matrix((vals, (rows, cols)), shape=(self.n, self.n))

    def exposure_matrix(self, params):
        c = 0.5 * (params("geography.commuter_share_adult") + params("geography.commuter_share_child"))
        h = params("geography.share_time_at_day_location")
        away = c * h
        return (sparse.identity(self.n, format="csr") * (1 - away) + self.commute * away).tocsr()

    def sample_points(self, cells, rng):
        cells = np.asarray(cells)
        if cells.size == 0:
            return np.empty(0), np.empty(0)
        u = rng.random(cells.size) * (1 - 1e-9)
        idx = np.searchsorted(self._pt_key, cells + u, side="left")
        idx = np.clip(idx, 0, self._pt_key.size - 1)
        lat = self._pt_lat[idx] + (rng.random(cells.size) - 0.5) * (100 / METRES_PER_DEG_LAT)
        lon = self._pt_lon[idx] + (rng.random(cells.size) - 0.5) * (
            100 / METRES_PER_DEG_LAT / np.cos(np.radians(self._pt_lat[idx])))
        return lat, lon

    def sample_day_cells(self, home_cells, rng):
        home_cells = np.asarray(home_cells)
        out = home_cells.copy()
        indptr, indices, data = self.commute.indptr, self.commute.indices, self.commute.data
        for i in np.unique(home_cells):
            sel = np.where(home_cells == i)[0]
            lo, hi = indptr[i], indptr[i + 1]
            if hi > lo:
                out[sel] = rng.choice(indices[lo:hi], size=sel.size, p=data[lo:hi] / data[lo:hi].sum())
        return out

    def cell_of_point(self, lat, lon, res):
        return np.array([h3.latlng_to_cell(a, b, res) for a, b in zip(lat, lon)], dtype=object)


def load_facilities(geo, cities_cfg, rng):
    path = RAW_DIR / "facilities" / "osm_health_facilities.csv"
    fac = pd.DataFrame(columns=["facility_id", "city_key", "name", "category", "lat", "lon"])
    if path.exists():
        df = pd.read_csv(path)
        df.columns = [c.lower() for c in df.columns]
        df["city_key"] = df["city"].map(normalise_city)
        df = df[df["city_key"].isin(geo.city_keys)].dropna(subset=["lat", "lon"])
        df["facility_id"] = "OSM-" + df["osm_type"].astype(str).str[0].str.upper() + df["osm_id"].astype(str)
        fac = df[["facility_id", "city_key", "name", "category", "lat", "lon"]].copy()
    parts = [fac]
    for key in geo.city_keys:
        n_have = int((fac["city_key"] == key).sum())
        n_need = max(0, int(geo.pop[geo.city_of_cell == key].sum() / 40_000) - n_have)
        if n_have >= 15 or n_need == 0:
            continue
        warnings.warn(f"{key}: only {n_have} OSM facilities; adding {n_need} synthetic ones.")
        cells = np.where(geo.city_of_cell == key)[0]
        pick = rng.choice(cells, size=n_need, p=geo.pop[cells] / geo.pop[cells].sum())
        lat, lon = geo.sample_points(pick, rng)
        parts.append(pd.DataFrame({
            "facility_id": [f"SYN-{key[:3].upper()}-{i:04d}" for i in range(n_need)],
            "city_key": key, "name": "Synthetic facility",
            "category": rng.choice(["hospital", "clinic", "laboratory"], size=n_need, p=[0.3, 0.4, 0.3]),
            "lat": lat, "lon": lon}))
    fac = pd.concat([p for p in parts if len(p)], ignore_index=True)
    fac["lat"] = fac["lat"].astype(float)
    fac["lon"] = fac["lon"].astype(float)
    name = fac["name"].fillna("").astype(str).str.lower()
    public = name.str.contains("government|govt|medical college|sadar|upazila health|general hospital|"
                               "district hospital|infectious diseases|mugda|dmch|ssmc|bsmmu|combined military")
    fac["sector"] = np.where(public, "public", "private")
    cat = fac["category"].fillna("").str.lower()
    fac["size_weight"] = np.select(
        [cat.str.contains("hospital"), cat.str.contains("lab|diagnostic") | name.str.contains("diagnostic")],
        [3.0, 2.0], default=1.0)
    return fac.reset_index(drop=True)


def facility_choice(geo, fac, params, kernel_km=2.0, top=15):
    choice = {}
    flat, flon = fac["lat"].to_numpy(), fac["lon"].to_numpy()
    w0 = fac["size_weight"].to_numpy()
    fcity = fac["city_key"].to_numpy()
    for i in range(geo.n):
        same = np.where(fcity == geo.city_of_cell[i])[0]
        if same.size == 0:
            same = np.arange(len(fac))
        d = haversine_km(geo.cells.at[i, "lat"], geo.cells.at[i, "lon"], flat[same], flon[same])
        w = w0[same] * np.exp(-d / kernel_km)
        k = min(top, same.size)
        best = np.argsort(-w)[:k]
        p = w[best] / w[best].sum()
        choice[i] = (same[best], p)
    return choice
