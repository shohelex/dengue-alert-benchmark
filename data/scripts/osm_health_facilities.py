from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from common import RAW, TMP, load_city_polygons, log, request_with_retry, session

ENDPOINTS = [os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter"),
             "https://overpass.private.coffee/api/interpreter"]
CACHE = TMP / "overpass_cache"
BN_PRE = "ডায়াগন"
BN_DEC = "ডায়াগন"
BN = BN_PRE + "|" + BN_DEC

QUERY = """[out:json][timeout:90][bbox:{s},{w},{n},{e}];
(
  nwr["amenity"~"^(hospital|clinic|doctors)$"];
  nwr["healthcare"~"^(hospital|clinic|laboratory|centre)$"];
  nwr["name"~"diagnostic",i];
  nwr["name:en"~"diagnostic",i];
  nwr["name"~"{bn}"];
  nwr["name:bn"~"{bn}"];
);
out center tags;"""

AMENITY = {"hospital", "clinic", "doctors"}
HEALTHCARE = {"hospital", "clinic", "laboratory", "centre"}


def classify(t: dict) -> tuple[str, str]:
    am, hc = t.get("amenity", ""), t.get("healthcare", "")
    names = " ".join(t.get(k, "") for k in ("name", "name:en", "name:bn"))
    rules = []
    if am in AMENITY:
        rules.append(f"amenity={am}")
    if hc in HEALTHCARE:
        rules.append(f"healthcare={hc}")
    if "diagnostic" in names.lower() or BN_PRE in names or BN_DEC in names:
        rules.append("name~diagnostic")
    if am in AMENITY:
        cat = am
    elif hc in HEALTHCARE:
        cat = hc
    else:
        cat = "diagnostic (name match only)"
    return cat, ";".join(rules)


def fetch(sess, q: str) -> dict:
    last = None
    for rnd in range(3):
        for ep in ENDPOINTS:
            try:
                r = request_with_retry(sess, "POST", ep, data={"data": q}, timeout=150,
                                       tries=2, backoff=30)
                js = r.json()
            except (RuntimeError, ValueError) as exc:
                last = f"{ep}: {exc}"
                log(f"  failed {last[:200]}")
                time.sleep(60)
                continue
            if "runtime error" in str(js.get("remark", "")):
                last = f"{ep}: {js.get('remark')}"
                log(f"  {last[:200]}")
                time.sleep(60)
                continue
            js["_endpoint"] = ep
            return js
        time.sleep(300 * (rnd + 1))
    raise RuntimeError(f"Overpass failed: {last}")


def main() -> None:
    cities = load_city_polygons()
    sess = session()
    rows, qlog = [], []
    for _, c in cities.iterrows():
        w, s, e, n = c.geometry.bounds
        pad = 0.005
        q = QUERY.format(s=s - pad, w=w - pad, n=n + pad, e=e + pad, bn=BN)
        log(f"Overpass: {c['city']}")
        cache = CACHE / f"{c['city_code']}.json"
        js = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else None
        if js is None:
            js = fetch(sess, q)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(js), encoding="utf-8")
            time.sleep(10)
        else:
            log("  (cached response)")
        els = js.get("elements", [])
        kept = 0
        for el in els:
            if el["type"] == "node":
                lat, lon = el["lat"], el["lon"]
            elif "center" in el:
                lat, lon = el["center"]["lat"], el["center"]["lon"]
            else:
                continue
            if not c.geometry.contains(Point(lon, lat)):
                continue
            t = el.get("tags", {})
            cat, rules = classify(t)
            rows.append({"city": c["city"], "osm_type": el["type"], "osm_id": el["id"],
                         "name": t.get("name", ""), "name_en": t.get("name:en", ""),
                         "category": cat, "lat": round(lat, 7), "lon": round(lon, 7),
                         "amenity": t.get("amenity", ""), "healthcare": t.get("healthcare", ""),
                         "healthcare_speciality": t.get("healthcare:speciality", ""),
                         "operator_type": t.get("operator:type", ""),
                         "emergency": t.get("emergency", ""), "match_rule": rules})
            kept += 1
        qlog.append({"city": c["city"], "bbox": [s - pad, w - pad, n + pad, e + pad],
                     "elements_in_bbox": len(els), "kept_inside_polygon": kept,
                     "osm_base_timestamp": js.get("osm3s", {}).get("timestamp_osm_base"),
                     "endpoint": js.get("_endpoint", "")})
        log(f"  {len(els)} in bbox, {kept} inside polygon")
        write(rows, qlog, complete=len(qlog) == len(cities))
    df = write(rows, qlog, complete=True)
    print(pd.crosstab(df["city"], df["category"], margins=True))


def write(rows, qlog, complete: bool):
    cols = ["city", "osm_type", "osm_id", "name", "category", "lat", "lon", "name_en", "amenity",
            "healthcare", "healthcare_speciality", "operator_type", "emergency", "match_rule"]
    df = pd.DataFrame(rows, columns=cols).drop_duplicates(["osm_type", "osm_id"])
    dst = RAW / "facilities" / "osm_health_facilities.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False)
    with open(RAW / "facilities" / "osm_overpass_log.json", "w", encoding="utf-8") as fh:
        json.dump({"endpoints": ENDPOINTS, "query_template": QUERY, "accessed": "2026-10-19",
                   "licence": "ODbL 1.0, (c) OpenStreetMap contributors",
                   "complete": complete, "cities_done": [q["city"] for q in qlog],
                   "queries": qlog}, fh, indent=1, ensure_ascii=False)
    log(f"wrote {dst}: {len(df)} rows ({len(qlog)} cities{'' if complete else ', partial'})")
    return df


if __name__ == "__main__":
    main()
