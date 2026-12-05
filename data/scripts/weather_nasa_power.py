from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd

from common import RAW, log, request_with_retry, session

API = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "RH2M", "WS2M"]
START = "20150101"
END = os.environ.get("POWER_END", "20261019")
COMMUNITY = "AG"


def main() -> None:
    cent = pd.read_csv(RAW / "weather" / "city_centroids.csv")
    sess = session()
    frames, logrec = [], []
    for _, c in cent.iterrows():
        q = {"parameters": ",".join(PARAMS), "community": COMMUNITY,
             "longitude": f"{c['lon']:.5f}", "latitude": f"{c['lat']:.5f}",
             "start": START, "end": END, "format": "JSON", "time-standard": "LST"}
        log(f"POWER {c['city']} ({c['lat']}, {c['lon']})")
        r = request_with_retry(sess, "GET", API, params=q, timeout=600, backoff=20)
        js = r.json()
        fill = js["header"].get("fill_value", -999.0)
        par = js["properties"]["parameter"]
        df = pd.DataFrame({p: pd.Series(par[p]) for p in PARAMS})
        df.index = pd.to_datetime(df.index, format="%Y%m%d")
        df = df.where(df != fill)
        last_valid = df.dropna(how="all").index.max()
        df = df.loc[:last_valid]
        df.insert(0, "date", df.index.strftime("%Y-%m-%d"))
        df.insert(0, "city_code", c["city_code"])
        df.insert(0, "city", c["city"])
        frames.append(df.reset_index(drop=True))
        logrec.append({"city": c["city"], "request_url": r.url, "header": js["header"],
                       "messages": js.get("messages"), "returned_point": js["geometry"]["coordinates"],
                       "last_valid_date": last_valid.strftime("%Y-%m-%d"),
                       "missing_values_per_variable": {p: int(df[p].isna().sum()) for p in PARAMS}})
        time.sleep(3)
    out = pd.concat(frames, ignore_index=True)
    dst = RAW / "weather" / "nasa_power_daily_cities.csv"
    out.to_csv(dst, index=False, float_format="%.2f")
    log(f"wrote {dst}: {len(out)} rows")
    with open(RAW / "weather" / "nasa_power_request_log.json", "w", encoding="utf-8") as fh:
        json.dump({"api": API, "accessed": "2026-10-19", "parameters": PARAMS,
                   "community": COMMUNITY, "time_standard": "LST", "requests": logrec}, fh, indent=1)
    wide = out.pivot(index="date", columns="city", values="T2M")
    cols = list(wide.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            if wide[a].equals(wide[b]):
                log(f"identical T2M series: {a} == {b}")
    print(out.groupby("city")["date"].agg(["min", "max", "count"]))
    print(out.describe().T)


if __name__ == "__main__":
    main()
