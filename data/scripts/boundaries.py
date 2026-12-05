from __future__ import annotations

import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from common import CITIES, RAW, TMP, BOUNDARIES_GEOJSON, download, log, session

HDX_SHP_ZIP = ("https://data.humdata.org/dataset/401d3fae-4262-48c9-891f-461fd776d49b/resource/"
               "05d85fe2-40c0-4b57-b1b5-be9c36a592fb/download/bgd_admin_boundaries.shp.zip")
HDX_PAGE = "https://data.humdata.org/dataset/cod-ab-bgd"
GB_ADM4_ZIP = ("https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbOpen/BGD/"
               "ADM4/geoBoundaries-BGD-ADM4-all.zip")
GB_API = "https://www.geoboundaries.org/api/current/gbOpen/BGD/ADM4/"

AEA = "+proj=aea +lat_1=21 +lat_2=26 +lat_0=23.5 +lon_0=90 +datum=WGS84 +units=m +no_defs"

def merra2_cell(lon: float, lat: float) -> tuple[float, float]:
    return (round((lon + 180) / 0.625) * 0.625 - 180, round((lat + 90) / 0.5) * 0.5 - 90)


def cities() -> None:
    z = download(HDX_SHP_ZIP, TMP / "hdx_codab" / "bgd_admin_boundaries.shp.zip", sess=session())
    adm3 = gpd.read_file(f"zip://{z}!bgd_admin3.shp")
    assert adm3.crs.to_epsg() == 4326, adm3.crs
    rows = []
    for city, code, pcode, division in CITIES:
        sel = adm3[adm3["adm3_pcode"] == pcode]
        assert len(sel) == 1, (city, pcode, len(sel))
        r = sel.iloc[0]
        assert "City Corporation" in r["adm3_name"], r["adm3_name"]
        assert r["adm1_name"] == division, (city, r["adm1_name"])
        rows.append({
            "city": city, "city_code": code,
            "source": "HDX COD-AB Bangladesh v03 admin3 (BBS; OCHA ROAP)",
            "source_id": pcode, "source_name": r["adm3_name"],
            "licence": "CC BY-IGO 3.0",
            "district": r["adm2_name"], "division": r["adm1_name"],
            "source_area_sqkm": round(float(r["area_sqkm"]), 3),
            "source_valid_on": str(r["valid_on"])[:10], "source_version": r["version"],
            "geometry": r.geometry,
        })
    g = gpd.GeoDataFrame(rows, crs=4326)
    g["geometry"] = g.geometry.make_valid()
    ga = g.to_crs(AEA)
    g["area_km2"] = (ga.area / 1e6).round(3)
    BOUNDARIES_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    if BOUNDARIES_GEOJSON.exists():
        BOUNDARIES_GEOJSON.unlink()
    g.to_file(BOUNDARIES_GEOJSON, driver="GeoJSON", COORDINATE_PRECISION=6)
    log(f"wrote {BOUNDARIES_GEOJSON} ({len(g)} features)")

    cent = []
    for (_, r4326), (_, raea) in zip(g.iterrows(), ga.iterrows()):
        c = raea.geometry.centroid
        method = "polygon centroid (Albers equal-area)"
        if not raea.geometry.contains(c):
            c = raea.geometry.representative_point()
            method = "representative point (centroid outside polygon)"
        p = gpd.GeoSeries([c], crs=AEA).to_crs(4326).iloc[0]
        cell_lon, cell_lat = merra2_cell(p.x, p.y)
        cent.append({"city": r4326["city"], "city_code": r4326["city_code"],
                     "lon": round(p.x, 5), "lat": round(p.y, 5), "method": method,
                     "inside_polygon": bool(r4326.geometry.contains(Point(p.x, p.y))),
                     "merra2_cell_lon": cell_lon, "merra2_cell_lat": cell_lat,
                     "boundary_source_id": r4326["source_id"]})
    cdf = pd.DataFrame(cent)
    out = RAW / "weather" / "city_centroids.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    cdf.to_csv(out, index=False)
    log(f"wrote {out}")
    print(cdf.to_string())
    print(g.drop(columns="geometry").to_string())


def wards() -> None:
    z = download(GB_ADM4_ZIP, TMP / "geoboundaries" / "geoBoundaries-BGD-ADM4-all.zip", sess=session())
    names = zipfile.ZipFile(z).namelist()
    shp = [n for n in names if n.endswith(".shp")]
    assert shp, names
    cc = gpd.read_file(BOUNDARIES_GEOJSON)
    dhaka = cc[cc["city_code"].isin(["DNCC", "DSCC"])]
    minx, miny, maxx, maxy = dhaka.total_bounds
    pad = 0.02
    adm4 = gpd.read_file(f"zip://{z}!{shp[0]}", bbox=(minx - pad, miny - pad, maxx + pad, maxy + pad))
    adm4 = adm4.to_crs(4326)
    adm4["geometry"] = adm4.geometry.make_valid()
    log(f"geoBoundaries ADM4 features in Dhaka bbox: {len(adm4)}")
    a = adm4.to_crs(AEA)
    d = dhaka.to_crs(AEA)
    out = []
    for i, r in a.iterrows():
        area = r.geometry.area
        best, share = None, 0.0
        for _, cr in d.iterrows():
            s = r.geometry.intersection(cr.geometry).area / area if area > 0 else 0
            if s > share:
                best, share = cr["city"], s
        out.append((best, share, area / 1e6))
    adm4["city_2026_polygon"] = [o[0] for o in out]
    adm4["share_inside_city_polygon"] = [round(o[1], 3) for o in out]
    adm4["area_km2"] = [round(o[2], 4) for o in out]
    keep = adm4[adm4["share_inside_city_polygon"] >= 0.5].copy()
    is_ward = keep["shapeName"].str.contains("Ward", case=False, na=False)
    keep["unit_type"] = is_ward.map({True: "ward (pre-2017 numbering of former Dhaka City Corporation)",
                                     False: "union or part-union absorbed into DNCC/DSCC in the 2016-2017 expansion"})
    keep = keep.rename(columns={"shapeName": "ward_name", "shapeID": "source_id"})
    keep["source"] = "geoBoundaries gbOpen BGD ADM4 (BBS; OCHA ROAP; 2015 vintage)"
    keep["licence"] = "CC BY 3.0 IGO"
    keep["caveat"] = ("Pre-2017 ward numbering of the former Dhaka City Corporation; does not match "
                      "the current DNCC (54) and DSCC (75) wards. Union units cover the expansion area as it was in 2015. Use only as an approximate "
                      "sub-city grid.")
    cols = ["ward_name", "unit_type", "city_2026_polygon", "share_inside_city_polygon", "area_km2", "source",
            "source_id", "licence", "caveat", "geometry"]
    keep = keep[cols].sort_values(["city_2026_polygon", "ward_name"]).reset_index(drop=True)
    dst = RAW / "boundaries" / "dhaka_wards_geoboundaries_adm4_2015.geojson"
    if dst.exists():
        dst.unlink()
    keep.to_file(dst, driver="GeoJSON", COORDINATE_PRECISION=6)
    log(f"wrote {dst} ({len(keep)} wards)")
    print(keep.groupby(["city_2026_polygon", "unit_type"]).size())
    union = keep.to_crs(AEA).dissolve(by="city_2026_polygon")
    for _, cr in d.iterrows():
        cov = union.loc[cr["city"]].geometry.intersection(cr.geometry).area / cr.geometry.area
        log(f"{cr['city']}: ADM4 units cover {cov:.1%} of the HDX city polygon")
    print("ADM4 units in bbox not kept (first 40):")
    print(adm4.loc[~adm4["shapeID"].isin(keep["source_id"]), ["shapeName", "city_2026_polygon",
          "share_inside_city_polygon", "area_km2"]].head(40).to_string())


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("cities", "all"):
        cities()
    if what in ("wards", "all"):
        wards()
