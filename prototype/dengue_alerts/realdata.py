from pathlib import Path

import numpy as np
import pandas as pd

from .data import REPO_DIR

DENGUE_DIR = REPO_DIR / "data" / "raw" / "dengue"


def opendengue_monthly():
    df = pd.read_csv(DENGUE_DIR / "opendengue_bangladesh.csv")
    df = df[(df["extract"] == "national") & (df["T_res"] == "Month")]
    out = pd.DataFrame({"month": pd.to_datetime(df["calendar_start_date"]), "y": df["dengue_total"].astype(float)})
    return out.drop_duplicates("month").sort_values("month").reset_index(drop=True)


def dashboard_monthly(year):
    df = pd.read_csv(DENGUE_DIR / "dghs_dashboard_series.csv")
    sel = df[(df["chart_id"] == "by_month_case") & df["series"].str.contains(f"in {year}", regex=False)]
    sel = sel.drop_duplicates(["series", "idx"]).sort_values("idx")
    vals = sel["value"].astype(float).to_numpy()
    if year == 2025 and len(vals) == 13 and vals[0] < 50:
        vals = vals[1:]
    months = pd.date_range(f"{year}-01-01", periods=len(vals), freq="MS")
    return pd.DataFrame({"month": months, "y": vals}), str(df["page_last_updated"].iloc[0])


def verified_dghs_monthly():
    import yaml

    cfg = yaml.safe_load((REPO_DIR / "synthetic" / "configs" / "cities.yaml").read_text(encoding="utf-8"))
    rows = []
    for year, vals in cfg["allocation"]["national_monthly_fallback"].items():
        for m, v in enumerate(vals, start=1):
            rows.append({"month": pd.Timestamp(int(year), m, 1), "y": float(v)})
    return pd.DataFrame(rows)


def national_monthly(through=None):
    dghs = verified_dghs_monthly()
    od = opendengue_monthly()
    od = od[od["month"] < dghs["month"].min()]
    d26, updated = dashboard_monthly(2026)
    snapshot = pd.to_datetime(updated, format="%d-%b-%Y")
    d26 = d26[d26["month"] < snapshot.to_period("M").start_time]
    s = pd.concat([od, dghs, d26], ignore_index=True)
    s = s[s["month"] >= "2010-01-01"]
    if through is not None:
        s = s[s["month"] <= pd.Timestamp(through)]
    s["city"] = "bangladesh"
    return s.reset_index(drop=True), snapshot


def epist_district_daily():
    df = pd.read_csv(DENGUE_DIR / "epist_shield_district_daily.csv.gz", dtype={"new_admissions": "Int64"})
    df["date"] = pd.to_datetime(df["date"])
    return df


def epist_weekly(daily=None, units=None):
    d = epist_district_daily() if daily is None else daily
    if units is not None:
        d = d[d["unit"].isin(units)]
    d = d.assign(week=d["date"].dt.to_period("W-SAT").dt.start_time,
                 observed=d["status"].eq("observed"))
    g = d.groupby(["unit", "week"])
    out = pd.DataFrame({"admissions": g["new_admissions"].sum(min_count=1),
                        "observed_days": g["observed"].sum(), "days": g.size()}).reset_index()
    out["complete"] = (out["observed_days"] == 7) & (out["days"] == 7)
    return out


RECIFE_DENGUE_CLASSES = {10, 11, 12, 1, 2, 3}


def recife_notifications():
    df = pd.read_csv(DENGUE_DIR / "recife_dengue_2013_2025.csv.gz", low_memory=False,
                     parse_dates=["date_notification", "date_symptom_onset"])
    cls = df["final_classification"]
    df["case_status"] = np.where(cls.isin(RECIFE_DENGUE_CLASSES), "confirmed",
                                 np.where(cls.eq(5), "discarded", "suspected"))
    df["lab_confirmed"] = cls.isin(RECIFE_DENGUE_CLASSES) & df["confirmation_criteria"].eq(1)
    df["submitted_at"] = df["date_notification"]
    df["city"] = "recife"
    return df


def national_weather_monthly(weather_monthly, census):
    w = weather_monthly.copy()
    w["pop"] = w["city"].map(census).fillna(0)
    g = w.groupby("month").apply(
        lambda x: pd.Series({c: np.average(x[c], weights=x["pop"]) for c in ("t_mean", "rain_mm", "rh")}),
        include_groups=False).reset_index()
    g["city"] = "bangladesh"
    return g
