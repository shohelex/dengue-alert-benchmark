from __future__ import annotations

import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import pyarrow.parquet as pq

from common import RAW, TMP, download, log, session

RECORD = "19412786"
NAME = "dengue_recife_2013_2025_geo (1).parquet"
URL = f"https://zenodo.org/api/records/{RECORD}/files/dengue_recife_2013_2025_geo%20(1).parquet/content"
MD5 = "a409fb41bac6f6e560d70bed75a24aa1"

KEEP = [
    "notification_id", "date_notification", "date_symptom_onset", "notification_week", "symptom_week",
    "final_classification", "confirmation_criteria", "ns1_result", "pcr_result", "serology_result",
    "viral_isolation_result", "serotype", "sex", "age", "pregnancy_status", "hospitalized",
    "date_hospitalization", "case_outcome", "autochthonous_case", "bairro_clean",
    "fever", "headache", "myalgia", "arthralgia", "arthritis", "rash", "vomiting", "nausea", "back_pain",
    "conjunctivitis", "retro_orbital_pain", "petechiae", "leukopenia", "tourniquet_test",
    "alarm_abdominal_pain", "alarm_hematological", "alarm_hepatomegaly", "alarm_hypotension", "alarm_lethargy",
    "alarm_fluid_accumulation", "alarm_platelet_drop", "alarm_bleeding", "alarm_persistent_vomiting",
    "x_case", "y_case", "centroid_x", "centroid_y",
]


def md5(path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    from pyproj import Transformer

    src = download(URL, TMP / "recife" / NAME, sess=session())
    if md5(src) != MD5:
        raise SystemExit(f"MD5 mismatch for {src}: expected {MD5} (Zenodo record {RECORD})")
    table = pq.read_table(src, columns=KEEP)
    df = table.to_pandas()
    to_wgs = Transformer.from_crs("EPSG:31985", "EPSG:4326", always_xy=True)
    df["lon"], df["lat"] = to_wgs.transform(df["x_case"].to_numpy(), df["y_case"].to_numpy())
    df["centroid_lon"], df["centroid_lat"] = to_wgs.transform(df["centroid_x"].to_numpy(), df["centroid_y"].to_numpy())
    df = df.drop(columns=["x_case", "y_case", "centroid_x", "centroid_y"]).rename(columns={"bairro_clean": "neighborhood"})
    for c in ("lat", "lon", "centroid_lat", "centroid_lon"):
        df[c] = df[c].round(6)
    inside = df["lat"].between(-8.16, -7.92) & df["lon"].between(-35.03, -34.85)
    if (~inside & df["lat"].notna()).mean() > 0.01:
        raise SystemExit("more than 1% of converted points fall outside Recife: check the projection")
    dst = RAW / "dengue" / "recife_dengue_2013_2025.csv.gz"
    df.to_csv(dst, index=False)
    log(f"wrote {dst}: {len(df)} rows x {df.shape[1]} columns")
    print("final_classification:", df["final_classification"].value_counts(dropna=False).to_dict())
    print("confirmation_criteria:", df["confirmation_criteria"].value_counts(dropna=False).to_dict())
    print("with position:", round(df["lat"].notna().mean(), 3), "| inside Recife box:", round(inside.mean(), 3))


if __name__ == "__main__":
    main()
