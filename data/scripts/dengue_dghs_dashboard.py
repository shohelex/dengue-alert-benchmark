from __future__ import annotations

import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import ACCESSED, RAW, TMP, log, request_with_retry, session

URL = "https://dashboard.dghs.gov.bd/pages/heoc_dengue_v1.php"
YEARS = [2023, 2024, 2025, 2026]

CHART_RE = re.compile(r"Highcharts\.chart\(\s*'([^']+)'")
CAT_RE = re.compile(r"categories\s*:\s*(\[[^\]]*\]|categories)")
SERIES_RE = re.compile(r"name\s*:\s*(['\"])(.*?)\1\s*,\s*(?:[a-zA-Z]+\s*:\s*[^,{}\[\]]+,\s*)*data\s*:\s*\[([^\]]*)\]",
                       re.S)
POINT_RE = re.compile(r"name\s*:\s*(['\"])(.*?)\1\s*,\s*y\s*:\s*(-?[0-9.]+)", re.S)
TITLE_RE = re.compile(r"title\s*:\s*\{\s*text\s*:\s*(['\"])(.*?)\1", re.S)
VARCAT_RE = re.compile(r"var\s+categories\s*=\s*(\[[^\]]*\])")
UPDATED_RE = re.compile(r"Last Updated\s*:?\s*(?:<[^>]+>\s*)*([0-9]{1,2}-[A-Za-z]{3}-[0-9]{4})")


def parse_array(txt: str) -> list:
    txt = txt.strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        t = re.sub(r",\s*\]", "]", txt.replace("'", '"'))
        return json.loads(t)


def parse_page(html: str, filter_year: int | str) -> pd.DataFrame:
    updated = UPDATED_RE.search(html)
    updated = updated.group(1) if updated else ""
    var_cats = [parse_array(m.group(1)) for m in VARCAT_RE.finditer(html)]
    starts = [(m.start(), m.group(1)) for m in CHART_RE.finditer(html)]
    out = []
    for i, (pos, cid) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(html)
        block = html[pos:end]
        cm = CAT_RE.search(block)
        cats = []
        if cm:
            if cm.group(1) == "categories":
                prior = [parse_array(m.group(1)) for m in VARCAT_RE.finditer(html[:pos])]
                cats = prior[-1] if prior else (var_cats[0] if var_cats else [])
            else:
                cats = parse_array(cm.group(1))
        tm = TITLE_RE.search(block)
        title = tm.group(2) if tm else ""
        for sm in SERIES_RE.finditer(block):
            name = sm.group(2).strip()
            raw = sm.group(3).strip()
            if "{" in raw:
                pts = POINT_RE.findall(raw)
                cats = [p[1] for p in pts]
                vals = [p[2] for p in pts]
            else:
                vals = [v.strip() for v in raw.split(",")] if raw else []
            for j, v in enumerate(vals):
                out.append({"snapshot_accessed": ACCESSED, "page_last_updated": updated,
                            "filter_year": filter_year, "chart_id": cid, "chart_title": title,
                            "series": name, "idx": j,
                            "category": cats[j] if j < len(cats) else "",
                            "value": pd.to_numeric(v, errors="coerce"),
                            "n_categories": len(cats), "n_values": len(vals),
                            "length_mismatch": len(cats) != len(vals)})
    return pd.DataFrame(out)


def main(argv: list[str]) -> None:
    frames = []
    if argv[:1] == ["--from-html"]:
        for p in argv[1:]:
            html = open(p, encoding="utf-8", errors="replace").read()
            m = re.search(r'<option value="(\d{4})"\s*selected', html)
            frames.append(parse_page(html, m.group(1) if m else ""))
    else:
        sess = session()
        d = TMP / "dghs_dashboard"
        d.mkdir(parents=True, exist_ok=True)
        for y in YEARS:
            r = request_with_retry(sess, "POST", URL, data={"filter_year": str(y)}, timeout=120)
            (d / f"heoc_dengue_v1_{y}_{ACCESSED}.html").write_text(r.text, encoding="utf-8")
            df = parse_page(r.text, y)
            log(f"{y}: {len(df)} values, {df['chart_id'].nunique()} charts, "
                f"last updated {df['page_last_updated'].iloc[0] if len(df) else '?'}")
            frames.append(df)
            time.sleep(5)
    out = pd.concat(frames, ignore_index=True)
    dst = RAW / "dengue" / "dghs_dashboard_series.csv"
    out.to_csv(dst, index=False)
    log(f"wrote {dst}: {len(out)} rows")
    s = out.groupby(["filter_year", "chart_id", "series"]).agg(
        n=("value", "size"), total=("value", "sum"), mismatch=("length_mismatch", "max"))
    print(s.to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
