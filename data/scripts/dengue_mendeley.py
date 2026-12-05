from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import RAW, log, request_with_retry, session

DATASETS = [("cgwjshkx5k", 2), ("z5mvwrfgsz", 1)]
API = "https://data.mendeley.com/public-api/datasets/{id}?version={v}"
FILES_API = "https://data.mendeley.com/public-api/datasets/{id}/files?folder_id=root&version={v}"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def xlsx_to_frames(path) -> dict[str, pd.DataFrame]:
    out = {}
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid2target = {r.get("Id"): r.get("Target") for r in rels}
        for sh in wb.find("m:sheets", NS):
            rid = sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target = rid2target[rid].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            rows = {}
            for c in ET.fromstring(z.read(target)).iter(f"{{{NS['m']}}}c"):
                ref = c.get("r")
                col = re.match(r"[A-Z]+", ref).group(0)
                row = int(ref[len(col):])
                v = c.find("m:v", NS)
                if c.get("t") == "s":
                    val = shared[int(v.text)] if v is not None else ""
                elif c.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
                else:
                    val = v.text if v is not None else ""
                ci = 0
                for ch in col:
                    ci = ci * 26 + (ord(ch) - 64)
                rows.setdefault(row, {})[ci] = val
            if not rows:
                continue
            ncol = max(max(r) for r in rows.values())
            grid = [[rows[r].get(i, "") for i in range(1, ncol + 1)] for r in sorted(rows)]
            out[sh.get("name")] = pd.DataFrame(grid[1:], columns=grid[0])
    return out


def main() -> None:
    sess = session()
    for ds, ver in DATASETS:
        meta = request_with_retry(sess, "GET", API.format(id=ds, v=ver)).json()
        dst = RAW / "dengue" / f"mendeley_{ds}_v{ver}"
        dst.mkdir(parents=True, exist_ok=True)
        keep = {k: meta.get(k) for k in ("id", "doi", "name", "description", "version",
                                         "contributors", "data_licence", "publish_date",
                                         "categories", "related_links")}
        with open(dst / "mendeley_metadata.json", "w", encoding="utf-8") as fh:
            json.dump(keep, fh, indent=1, ensure_ascii=False)
        log(f"{ds} v{ver}: licence {meta.get('data_licence')}")
        files = request_with_retry(sess, "GET", FILES_API.format(id=ds, v=ver)).json()
        if not files:
            raise RuntimeError(f"no files listed for {ds} v{ver}")
        skipped = []
        for f in files:
            cd = f["content_details"]
            name = os.path.basename(f["filename"])
            if not name.lower().endswith((".csv", ".xlsx")):
                skipped.append(name)
                log(f"  skipped non-data file: {name}")
                continue
            r = request_with_retry(sess, "GET", cd["download_url"], timeout=300)
            blob = r.content
            h = hashlib.sha256(blob).hexdigest()
            if h != cd.get("sha256_hash"):
                raise RuntimeError(f"sha256 mismatch for {ds}/{name}")
            (dst / name).write_bytes(blob)
            log(f"  {name}: {len(blob)} bytes, sha256 ok")
            if name.lower().endswith(".xlsx"):
                for sheet, df in xlsx_to_frames(dst / name).items():
                    csv = dst / f"{os.path.splitext(name)[0]}__{re.sub(r'[^A-Za-z0-9]+', '_', sheet)}.csv"
                    df.to_csv(csv, index=False)
                    log(f"    sheet {sheet!r} -> {csv.name} ({len(df)} rows, {df.shape[1]} cols)")
            time.sleep(1)
        keep["files_not_downloaded"] = skipped
        with open(dst / "mendeley_metadata.json", "w", encoding="utf-8") as fh:
            json.dump(keep, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
