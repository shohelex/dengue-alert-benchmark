from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parents[2]
DATA = PROJECT / "data"
RAW = DATA / "raw"
TMP = Path(os.environ.get("DENGUE_TMP", "/tmp/dengue_downloads"))
ACCESSED = "2026-10-19"

USER_AGENT = "dengue-alert-benchmark-data/0.1 (+python-requests)"

CITIES = [
    ("Dhaka North",  "DNCC", "BD30262500", "Dhaka"),
    ("Dhaka South",  "DSCC", "BD30262000", "Dhaka"),
    ("Gazipur",      "GCC",  "BD30333300", "Dhaka"),
    ("Narayanganj",  "NCC",  "BD30674400", "Dhaka"),
    ("Chattogram",   "CCC",  "BD20151600", "Chattogram"),
    ("Cumilla",      "CuCC", "BD20195000", "Chattogram"),
    ("Khulna",       "KCC",  "BD40473300", "Khulna"),
    ("Rajshahi",     "RCC",  "BD50816600", "Rajshahi"),
    ("Sylhet",       "SCC",  "BD60915000", "Sylhet"),
    ("Barishal",     "BCC",  "BD10065000", "Barishal"),
    ("Rangpur",      "RpCC", "BD55857500", "Rangpur"),
    ("Mymensingh",   "MCC",  "BD45614000", "Mymensingh"),
]
CITY_NAMES = [c[0] for c in CITIES]

BOUNDARIES_GEOJSON = RAW / "boundaries" / "city_corporations.geojson"


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def request_with_retry(sess, method, url, *, tries=5, backoff=10, ok=(200,), **kw):
    kw.setdefault("timeout", 300)
    last = None
    for attempt in range(tries):
        try:
            r = sess.request(method, url, **kw)
            if r.status_code in ok:
                return r
            last = f"HTTP {r.status_code}: {r.text[:300]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as exc:
            last = repr(exc)
        wait = backoff * (2 ** attempt)
        log(f"  retry {attempt + 1}/{tries} after {wait}s ({last})")
        time.sleep(wait)
    raise RuntimeError(f"{method} {url} failed: {last}")


def download(url: str, dest: Path, *, sess=None, force=False) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        log(f"cached: {dest}")
        return dest
    sess = sess or session()
    tmp = dest.with_suffix(dest.suffix + ".part")
    r = request_with_retry(sess, "GET", url, stream=True)
    with open(tmp, "wb") as fh:
        for chunk in r.iter_content(chunk_size=1 << 20):
            fh.write(chunk)
    tmp.replace(dest)
    log(f"downloaded {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_city_polygons():
    import geopandas as gpd

    if not BOUNDARIES_GEOJSON.exists():
        raise SystemExit(f"{BOUNDARIES_GEOJSON} missing: run boundaries.py first")
    return gpd.read_file(BOUNDARIES_GEOJSON)
