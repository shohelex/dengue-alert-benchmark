import calendar
import csv
import datetime as dt
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://cbs.iedcr.gov.bd/ifrc2/dash/"
CITIES = {"dhaka_south": ("1", ["47", "51"]), "rajshahi": ("2", ["4", "16", "19", "24", "28"]),
          "sylhet": ("3", ["10", "23", "26", "37", "39"])}
UA = "Mozilla/5.0 (academic dengue surveillance study; aggregate counts only)"
REPO = Path(__file__).resolve().parents[2]


def get(params):
    url = BASE + "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        html = r.read().decode("utf-8", errors="ignore")
    time.sleep(3)
    return url, html


def parse(html):
    m = re.search(r'"label":"Dengue \(Alerts\)","data":\[([^\]]*)\]', html)
    daily = [int(x) for x in m.group(1).split(",")] if m else []
    v = re.search(r'([\d,]+)\s*(?:<[^>]+>\s*)*Total HH visits', html)
    return daily, (int(v.group(1).replace(",", "")) if v else None)


def params(cities, start, end):
    p = [("from_date", start), ("to_date", end), ("area_type", "urban")]
    for c in cities:
        cc, wards = CITIES[c]
        p.append(("cc[]", cc))
        p += [("ward[]", w) for w in wards]
    return p


def main(out, years=(2025, 2026), last_day=None):
    last_day = last_day or (dt.date.today() - dt.timedelta(days=1))
    out.mkdir(parents=True, exist_ok=True)
    daily_rows, city_rows, month_rows, log = [], [], [], []
    for city in CITIES:
        for year in years:
            end = min(dt.date(year, 12, 31), last_day)
            url, html = get(params([city], f"{year}-01-01", end.isoformat()))
            daily, visits = parse(html)
            log.append((url, len(daily), sum(daily), visits))
            for i, n in enumerate(daily):
                daily_rows.append((city, (dt.date(year, 1, 1) + dt.timedelta(days=i)).isoformat(), n))
            city_rows.append((city, year, sum(daily), visits))
    for year in years:
        for m in range(1, 13):
            first = dt.date(year, m, 1)
            if first > last_day:
                break
            end = min(dt.date(year, m, calendar.monthrange(year, m)[1]), last_day)
            url, html = get(params(list(CITIES), first.isoformat(), end.isoformat()))
            daily, visits = parse(html)
            log.append((url, len(daily), sum(daily), visits))
            month_rows.append((year, m, visits, sum(daily)))
    write(out, daily_rows, city_rows, month_rows, log)


def write(out, daily_rows, city_rows, month_rows, log):
    with open(out / "cbs_dengue_alerts_daily.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["city", "date", "suspected_dengue_alerts"])
        w.writerows(daily_rows)
    with open(out / "cbs_city_year.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["city", "year", "suspected_dengue_alerts", "household_visits"])
        w.writerows(city_rows)
    with open(out / "cbs_urban_monthly.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "month", "household_visits", "suspected_dengue_alerts"])
        w.writerows(month_rows)
    with open(out / "requests_log.tsv", "w", newline="") as f:
        f.write(f"# fetched {dt.datetime.now():%Y-%m-%d %H:%M} from {BASE}\nurl\tdays\talerts\thousehold_visits\n")
        for row in log:
            f.write("\t".join(str(x) for x in row) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "data" / "raw" / "dengue" / "iedcr_cbs")
