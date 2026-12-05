from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask
from shapely.geometry import mapping

from common import RAW, TMP, download, load_city_polygons, log, session

BASE = "https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/2020/BSGM/BGD/"
MAIN = "bgd_ppp_2020_constrained.tif"
UNADJ = "bgd_ppp_2020_UNadj_constrained.tif"


def clip(tif, geom):
    with rasterio.open(tif) as src:
        assert src.crs.to_epsg() == 4326, src.crs
        arr, tr = mask(src, [mapping(geom)], crop=True, all_touched=False, filled=False)
        band = arr[0]
        nod = src.nodata
    data = np.ma.masked_invalid(band)
    if nod is not None:
        data = np.ma.masked_equal(data, nod)
    rows, cols = np.nonzero(~np.ma.getmaskarray(data) & (data.filled(0) > 0))
    vals = data[rows, cols].astype("float64")
    xs, ys = rasterio.transform.xy(tr, rows, cols, offset="center")
    return np.asarray(xs), np.asarray(ys), np.asarray(vals), tr


def main() -> None:
    sess = session()
    tif = download(BASE + MAIN, TMP / "worldpop" / MAIN, sess=sess)
    tif_un = download(BASE + UNADJ, TMP / "worldpop" / UNADJ, sess=sess)
    with rasterio.open(tif) as src:
        log(f"{MAIN}: {src.width}x{src.height}, res {src.res}, nodata {src.nodata}, dtype {src.dtypes}")
    cities = load_city_polygons()
    parts, totals = [], []
    for _, c in cities.iterrows():
        xs, ys, vals, tr = clip(tif, c.geometry)
        _, _, vals_un, _ = clip(tif_un, c.geometry)
        parts.append(pd.DataFrame({"city": c["city"], "lon": np.round(xs, 6),
                                   "lat": np.round(ys, 6), "pop": np.round(vals, 3)}))
        totals.append({"city": c["city"], "city_code": c["city_code"], "cells_pop_gt_0": len(vals),
                       "worldpop2020_constrained_total": round(float(vals.sum())),
                       "worldpop2020_UNadj_constrained_total": round(float(vals_un.sum())),
                       "polygon_area_km2": c["area_km2"]})
        log(f"{c['city']}: {len(vals)} cells, pop {vals.sum():,.0f}")
    grid = pd.concat(parts, ignore_index=True)
    dst = RAW / "population" / "city_population_grid.csv.gz"
    dst.parent.mkdir(parents=True, exist_ok=True)
    grid.to_csv(dst, index=False, compression={"method": "gzip", "compresslevel": 9, "mtime": 0})
    tdf = pd.DataFrame(totals)
    tdf.to_csv(RAW / "population" / "city_population_worldpop_totals.csv", index=False)
    log(f"wrote {dst}: {len(grid)} rows")
    print(tdf.to_string())


if __name__ == "__main__":
    main()
