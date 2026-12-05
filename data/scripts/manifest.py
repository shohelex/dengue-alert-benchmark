from __future__ import annotations

import csv
import fnmatch
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common import ACCESSED, RAW, log, sha256

HDX = "https://data.humdata.org/dataset/cod-ab-bgd"
GB = "https://www.geoboundaries.org/api/current/gbOpen/BGD/ADM4/"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
WP = "https://hub.worldpop.org/geodata/summary?id=49746"
OSM = "https://overpass-api.de/api/interpreter"
OD = "https://doi.org/10.6084/m9.figshare.24259573.v4"
DASH = "https://dashboard.dghs.gov.bd/pages/heoc_dengue_v1.php"
BBS = ("https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/"
       "office-bbs/2024/12/9ce5bd160bb14a1ab1eabe886adddb9a.pdf")
M1 = "https://doi.org/10.17632/cgwjshkx5k.2"
M2 = "https://doi.org/10.17632/z5mvwrfgsz.1"
NOLIC = "No licence stated (Government of Bangladesh publication); facts reproduced with citation"
EPIST = "https://doi.org/10.5281/zenodo.23572711"
RECIFE = "https://doi.org/10.5281/zenodo.19412786"

META = [
    ("boundaries/city_corporations.geojson", "HDX COD-AB Bangladesh v03, admin3 city corporations (BBS; OCHA ROAP)", HDX, "CC BY-IGO 3.0",
     "12 features, EPSG:4326. Boundary vintage differs from BBS 2022 areas: Sylhet polygon is pre-2021 (27 vs 79.5 km2), Rajshahi 46 vs 97 km2, Narayanganj 49 vs 72 km2, Chattogram 199 vs 155 km2. Bogura (13th city corporation, 2026) not included."),
    ("boundaries/dhaka_wards_geoboundaries_adm4_2015.geojson", "geoBoundaries gbOpen BGD ADM4 (BBS; OCHA ROAP; 2015 vintage)", GB, "CC BY 3.0 IGO",
     "115 pre-2017 'Ward No-XX' units plus 23 unions absorbed in the 2016-2017 expansion, within DNCC/DSCC polygons (>=50% overlap). Old numbering; not the current 54/75 wards."),
    ("boundaries/city_corporations_list_2026.csv", "Compiled list of city corporations as of 19 Oct 2026", "https://observerbd.com/news/575544", "Compiled facts with sources in the file",
     "13 city corporations including Bogura (gazetted 14 May 2026, not in data products)."),
    ("weather/city_centroids.csv", "Centroids of HDX COD-AB city corporation polygons (derived)", HDX, "CC BY-IGO 3.0 (derived)",
     "Area-weighted centroid in Albers equal-area; all inside polygons. MERRA-2 cell centre given for each."),
    ("weather/nasa_power_daily_cities.csv", "NASA POWER daily point API v2.10 (community AG; MERRA-2 + GEOS-IT)", POWER, "CC BY 4.0 (NASA POWER); cite NASA LaRC POWER Project",
     "12 centroids x 2015-01-01..2026-10-16 (last day produced). 1/2 x 5/8 deg grid: Dhaka North = Gazipur and Dhaka South = Narayanganj (identical series). Daily values in local solar time. Days after the end of MERRA-2 (about a month behind real time) are GEOS-IT near-real-time and may be revised."),
    ("weather/nasa_power_request_log.json", "NASA POWER request URLs and response headers", POWER, "CC BY 4.0", "Provenance log."),
    ("population/city_population_grid.csv.gz", "WorldPop 2020 constrained 100 m (BSGM), clipped to city polygons", WP, "CC BY 4.0",
     "doi:10.5258/SOTON/WP00684. Cell centres (EPSG:4326), pop > 0 only. City totals differ from Census 2022 by -24% to +27% (see census table)."),
    ("population/city_population_worldpop_totals.csv", "WorldPop 2020 totals per city polygon (constrained and UN-adjusted)", WP, "CC BY 4.0", "UN-adjusted: doi:10.5258/SOTON/WP00685."),
    ("population/city_corporation_census_2022.csv", "BBS Population and Housing Census 2022, National Report Vol. I, Table 3.2.6", BBS, NOLIC,
     "Enumerated (not PES-adjusted) population of 12 city corporations; area implied from printed density; preliminary figures and ward counts also given."),
    ("facilities/osm_health_facilities.csv", "OpenStreetMap via Overpass API (amenity/healthcare tags, names with 'Diagnostic')", OSM, "ODbL 1.0 (c) OpenStreetMap contributors",
     "Points inside HDX city polygons; ways/relations reduced to centre. OSM completeness varies by city; not an official facility register."),
    ("facilities/osm_overpass_log.json", "Overpass queries, OSM base timestamps", OSM, "ODbL 1.0", "Provenance log."),
    ("dengue/opendengue_bangladesh.csv", "OpenDengue V1.3 (national, spatial and temporal extracts), Bangladesh rows", OD, "CC BY 4.0",
     "Admin0 only. Annual 1980-2009, monthly 2010-Mar 2025. Rows repeated across extracts (column 'extract'). 2019 sums to 104,954 and 2021 to 26,151, unlike DGHS."),
    ("dengue/dghs_annual_cases_deaths.csv", "Compiled DGHS annual dengue cases and deaths 2000-2026 YTD", DASH, NOLIC,
     "Sources per row (DGHS guideline 2018, DGHS year-end press releases via Wayback, DGHS dashboard, peer-reviewed papers). Conflicts explained in 'note'."),
    ("dengue/dghs_dashboard_series.csv", "DGHS HEOC Dengue Dynamic Dashboard, embedded chart series (snapshot)", DASH, "No licence or terms stated on the page",
     "Snapshot 19 Oct 2026 for filter_year 2023-2026: daily national admissions and deaths, weekly by division, city corporation totals, age/sex. Known problems: 2023 daily series lacks 19 days (317,012 vs 321,179), 2023 division-by-week sums to 212,364, 2025 has a spurious '01-Jan-70' point, some charts ignore filter_year."),
    ("dengue/mendeley_cgwjshkx5k_v2/*", "Mendeley Data cgwjshkx5k v2 (Hasan, Ifti, Ifty; AIUB): monthly division dengue + climate 2020-2025", M1, "CC BY 4.0",
     "Sources not named ('government health bulletins, meteorological reports'). National sums differ from DGHS (2022 65,081 vs 62,382; 2025 101,171 vs 102,861; 2025 deaths 439 vs 413). 'Class' is author-derived. Division/Year blank-filled in the sheet."),
    ("dengue/mendeley_z5mvwrfgsz_v1/*", "Mendeley Data z5mvwrfgsz v1 (Nazmun Naher): daily division dengue + weather 2022-2024", M2, "CC BY 4.0",
     "Sources not stated. National sums 62,124 / 321,209 / 101,375 vs DGHS 62,382 / 321,179 / 101,214; division totals disagree with cgwjshkx5k. Weather columns (incl. sunshine) look like BMD station data, whose terms forbid redistribution. Column names differ per file. 'Transaction receipt.pdf' in the deposit deliberately not downloaded."),
    ("dengue/epist_shield_v2.0.0/*", "EpiST-Shield v2.0.0 (Hossain, Hossen, Ahammad): district daily dengue admissions rebuilt from DGHS bulletins, as published",
     EPIST, "MIT", "GitHub tag v2.0.0 (commit 3090fb7). surveillance.json: cases and status (0 no bulletin, 1 observed, 2 censored) per date x 65 units; reference district tables.", "2026-10-30"),
    ("dengue/epist_shield_district_daily.csv.gz", "EpiST-Shield v2.0.0 district daily panel, long format (derived by data/scripts/dengue_epist_shield.py)",
     EPIST, "MIT", "65 units (64 districts, Dhaka split into DhakaCity metropolitan hospitals and the rest) x 2019-08-27..2026-07-07. new_admissions only where status = observed; no_bulletin and censored cells are empty, never zero. No bulletins Jan-Aug 2019 or Jul-Dec 2024. Admissions, not infections.", "2026-10-30"),
    ("dengue/recife_dengue_2013_2025.csv.gz", "Recife (Brazil) geocoded SINAN dengue notifications 2013-2025 (dos Santos, de Melo, Ricardo; UFPE), extract",
     RECIFE, "CC BY 4.0", "Zenodo record 19412786, file 'dengue_recife_2013_2025_geo (1).parquet' (MD5 a409fb41bac6f6e560d70bed75a24aa1), reduced by data/scripts/dengue_recife.py: 110,640 notifications; street names, postcodes and street ids dropped; positions are the authors' street-level random point and street centroid, converted from EPSG:31985 to WGS84.", "2026-10-30"),
]


def count_rows(path: str) -> str:
    if path.endswith(".csv"):
        with open(path, newline="", encoding="utf-8", errors="replace") as fh:
            return str(max(sum(1 for _ in csv.reader(fh)) - 1, 0))
    if path.endswith(".csv.gz"):
        with gzip.open(path, "rt", newline="", encoding="utf-8") as fh:
            return str(max(sum(1 for _ in csv.reader(fh)) - 1, 0))
    if path.endswith(".geojson"):
        with open(path, encoding="utf-8") as fh:
            return str(len(json.load(fh)["features"]))
    return ""


def main() -> None:
    out = []
    total = 0
    for root, _, files in os.walk(RAW):
        for f in sorted(files):
            full = os.path.join(root, f)
            rel = os.path.relpath(full, RAW).replace(os.sep, "/")
            if rel == "MANIFEST.csv":
                continue
            size = os.path.getsize(full)
            total += size
            if size > 50e6:
                raise SystemExit(f"{rel} is over 50 MB")
            m = next((x for x in META if fnmatch.fnmatch(rel, x[0])), None)
            if m is None:
                raise SystemExit(f"no manifest metadata for {rel}")
            out.append({"path": f"data/raw/{rel}", "source_name": m[1], "source_url": m[2],
                        "licence": m[3], "accessed": m[5] if len(m) > 5 else ACCESSED, "sha256": sha256(full),
                        "rows": count_rows(full), "bytes": size, "notes": m[4]})
    out.sort(key=lambda r: r["path"])
    with open(RAW / "MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    log(f"MANIFEST: {len(out)} files, {total / 1e6:.1f} MB in data/raw")
    if total > 150e6:
        raise SystemExit("data/raw is over 150 MB")
    for r in out:
        print(f"{r['bytes']:>10}  {r['rows']:>7}  {r['path']}")


if __name__ == "__main__":
    main()
