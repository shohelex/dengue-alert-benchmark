from __future__ import annotations

import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import RAW, TMP, download, log, session

FILES = {
    "national": ("National_extract_V1_3.zip", "https://ndownloader.figshare.com/files/54854150"),
    "spatial": ("Spatial_extract_V1_3.zip", "https://ndownloader.figshare.com/files/54854153"),
    "temporal": ("Temporal_extract_V1_3.zip", "https://ndownloader.figshare.com/files/54854156"),
}


def main() -> None:
    sess = session()
    parts = []
    for ext, (name, url) in FILES.items():
        z = download(url, TMP / "opendengue" / name, sess=sess)
        with zipfile.ZipFile(z) as zf:
            csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            assert len(csvs) == 1, csvs
            with zf.open(csvs[0]) as fh:
                chunks = pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8"), chunksize=200_000,
                                     dtype=str, keep_default_na=False)
                sel = pd.concat([c[c["ISO_A0"] == "BGD"] for c in chunks], ignore_index=True)
        sel.insert(0, "extract", ext)
        log(f"{ext}: {len(sel)} Bangladesh rows")
        parts.append(sel)
    out = pd.concat(parts, ignore_index=True)
    dst = RAW / "dengue" / "opendengue_bangladesh.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dst, index=False)
    log(f"wrote {dst}: {len(out)} rows")
    for ext, g in out.groupby("extract"):
        print(ext, g["S_res"].value_counts().to_dict() if "S_res" in g else "",
              g["T_res"].value_counts().to_dict() if "T_res" in g else "")
    print(out.columns.tolist())


if __name__ == "__main__":
    main()
