import copy
import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

UID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{10}$")
PLACEHOLDER_PREFIX = "PH"

WEEK_TYPES = {
    "Weekly": ("", 0),
    "WeeklyWednesday": ("Wed", 2),
    "WeeklyThursday": ("Thu", 3),
    "WeeklySaturday": ("Sat", 5),
    "WeeklySunday": ("Sun", 6),
}

ALERT_LEVELS = {"none": 0, "low": 1, "moderate": 2, "high": 3}

DEFAULT_MAPPING = {
    "data_set": "PHdsDNGUE01",
    "period_type": "Weekly",
    "org_units": {
        "dhaka_north": "PHouDHKN001", "dhaka_south": "PHouDHKS001", "gazipur": "PHouGAZI001",
        "narayanganj": "PHouNARA001", "chattogram": "PHouCHAT001", "cumilla": "PHouCUMI001",
        "khulna": "PHouKHUL001", "rajshahi": "PHouRAJS001", "sylhet": "PHouSYLH001",
        "barishal": "PHouBARI001", "rangpur": "PHouRANG001", "mymensingh": "PHouMYME001",
    },
    "data_elements": {"count": "PHdeCOUNT01", "alert_level": "PHdeALERT01"},
    "value_types": {"count": "INTEGER_ZERO_OR_POSITIVE", "alert_level": "INTEGER_ZERO_OR_POSITIVE"},
    "category_option_combo": None,
    "attribute_option_combo": None,
}

_VALUE_RES = {
    "INTEGER": re.compile(r"^-?(0|[1-9]\d*)$"),
    "INTEGER_POSITIVE": re.compile(r"^[1-9]\d*$"),
    "INTEGER_ZERO_OR_POSITIVE": re.compile(r"^(0|[1-9]\d*)$"),
    "INTEGER_NEGATIVE": re.compile(r"^-[1-9]\d*$"),
    "BOOLEAN": re.compile(r"^(true|false)$"),
}
_INTEGER_TYPES = {"INTEGER", "INTEGER_POSITIVE", "INTEGER_ZERO_OR_POSITIVE", "INTEGER_NEGATIVE"}


def placeholder_mapping():
    return copy.deepcopy(DEFAULT_MAPPING)


def is_uid(s):
    return isinstance(s, str) and bool(UID_RE.match(s))


def is_placeholder(uid):
    return isinstance(uid, str) and uid.startswith(PLACEHOLDER_PREFIX)


def _to_date(d):
    if isinstance(d, str):
        d = pd.Timestamp(d)
    if isinstance(d, pd.Timestamp):
        return d.date()
    if isinstance(d, dt.datetime):
        return d.date()
    if isinstance(d, np.datetime64):
        return pd.Timestamp(d).date()
    return d


def week_period(date, period_type="Weekly"):
    infix, first = WEEK_TYPES[period_type]
    d = _to_date(date)
    start = d - dt.timedelta(days=(d.weekday() - first) % 7)
    mid = start + dt.timedelta(days=3)
    week = (mid.timetuple().tm_yday - 1) // 7 + 1
    return f"{mid.year}{infix}W{week}"


def _week1_start(year, first):
    jan4 = dt.date(year, 1, 4)
    return jan4 - dt.timedelta(days=(jan4.weekday() - first) % 7)


def parse_period(period):
    m = re.fullmatch(r"(\d{4})(Wed|Thu|Sat|Sun)?W([1-9]\d?)", str(period))
    if not m:
        raise ValueError(f"not a weekly DHIS2 period: {period!r}")
    year, infix, week = int(m.group(1)), m.group(2) or "", int(m.group(3))
    ptype = next(k for k, (i, _) in WEEK_TYPES.items() if i == infix)
    start = _week1_start(year, WEEK_TYPES[ptype][1]) + dt.timedelta(weeks=week - 1)
    if week > 53 or week_period(start, ptype) != period:
        raise ValueError(f"week {week} does not exist in {year} ({ptype}): {period!r}")
    return ptype, start


def _format_value(v, value_type):
    if isinstance(v, (int, float, np.number)) and not isinstance(v, (bool, np.bool_)) \
            and not np.isfinite(v):
        raise ValueError(f"non-finite value {v!r} cannot be sent to DHIS2")
    if isinstance(v, (bool, np.bool_)):
        return ("true" if v else "false") if value_type == "BOOLEAN" else str(int(v))
    if value_type in _INTEGER_TYPES:
        return str(int(round(float(v))))
    if value_type == "BOOLEAN":
        return "true" if v else "false"
    if value_type in ("NUMBER", "PERCENTAGE", "UNIT_INTERVAL"):
        return repr(float(v)) if float(v) != int(float(v)) else str(int(float(v)))
    return str(v)


def _alert_level(v, labels):
    if isinstance(v, str):
        key = v.strip().lower()
        if key not in labels:
            raise ValueError(f"unknown alert label {v!r}; expected one of {sorted(labels)}")
        return labels[key]
    return int(v)


def _long(df, value_cols, city_col, week_col):
    keep = [] if df is None else [c for c in value_cols if c in df.columns]
    if not keep or df.empty:
        return pd.DataFrame(columns=["city", "week", "column", "value"])
    out = df.melt(id_vars=[city_col, week_col], value_vars=keep, var_name="column", value_name="value")
    return out.rename(columns={city_col: "city", week_col: "week"}).dropna(subset=["value"])


def to_data_value_set(weekly_df, alerts_df=None, mapping=None, city_col="city", week_col="week"):
    m = mapping or DEFAULT_MAPPING
    ptype = m.get("period_type", "Weekly")
    des, vtypes = m["data_elements"], m.get("value_types", {})
    parts = [_long(weekly_df, [c for c in des if c != "alert_level"], city_col, week_col)]
    if alerts_df is not None and len(alerts_df):
        a = alerts_df.copy()
        labels = m.get("alert_levels", ALERT_LEVELS)
        a["alert_level"] = [_alert_level(v, labels) if pd.notna(v) else np.nan for v in a["alert_level"]]
        parts.append(_long(a, ["alert_level"], city_col, week_col))
    long = pd.concat(parts, ignore_index=True)
    unknown = sorted(set(long["city"]) - set(m["org_units"]), key=str)
    if unknown:
        raise ValueError(f"no organisation-unit UID for: {unknown}")
    if long["week"].isna().any():
        raise ValueError(f"{int(long['week'].isna().sum())} row(s) have a value but no week")
    coc, aoc = m.get("category_option_combo"), m.get("attribute_option_combo")
    values = []
    for city, week, col, v in long[["city", "week", "column", "value"]].itertuples(index=False):
        dv = {"dataElement": des[col], "period": week_period(week, ptype),
              "orgUnit": m["org_units"][city], "value": _format_value(v, vtypes.get(col, "TEXT"))}
        if coc:
            dv["categoryOptionCombo"] = coc
        if aoc:
            dv["attributeOptionCombo"] = aoc
        values.append(dv)
    values.sort(key=lambda d: (d["orgUnit"], parse_period(d["period"])[1], d["dataElement"]))
    dvs = {"dataValues": values}
    if m.get("data_set"):
        dvs = {"dataSet": m["data_set"], **dvs}
    return dvs


def _check_value(v, value_type):
    if not isinstance(v, str):
        return f"value {v!r} is not a string"
    if value_type in _VALUE_RES:
        return None if _VALUE_RES[value_type].match(v) else f"value {v!r} is not {value_type}"
    if value_type in ("NUMBER", "PERCENTAGE", "UNIT_INTERVAL"):
        try:
            x = float(v)
        except ValueError:
            return f"value {v!r} is not {value_type}"
        if not np.isfinite(x) or (value_type == "PERCENTAGE" and not 0 <= x <= 100) \
                or (value_type == "UNIT_INTERVAL" and not 0 <= x <= 1):
            return f"value {v!r} is not {value_type}"
    return None


def validate(dvs, mapping=None, allow_placeholders=True):
    m = mapping or DEFAULT_MAPPING
    by_uid = {uid: m.get("value_types", {}).get(col, "TEXT") for col, uid in m["data_elements"].items()}
    problems = []
    if not isinstance(dvs, dict) or not isinstance(dvs.get("dataValues"), list):
        return ["payload must be a dict with a 'dataValues' list"]

    def uid_problem(where, uid):
        if not is_uid(uid):
            problems.append(f"{where}: invalid UID {uid!r}")
        elif is_placeholder(uid) and not allow_placeholders:
            problems.append(f"{where}: placeholder UID {uid!r}")

    if "dataSet" in dvs:
        uid_problem("dataSet", dvs["dataSet"])
    seen = set()
    for i, dv in enumerate(dvs["dataValues"]):
        where = f"dataValues[{i}]"
        if not isinstance(dv, dict):
            problems.append(f"{where}: not an object")
            continue
        for key in ("dataElement", "period", "orgUnit", "value"):
            if key not in dv:
                problems.append(f"{where}: missing {key}")
        for key in ("dataElement", "orgUnit", "categoryOptionCombo", "attributeOptionCombo"):
            if key in dv:
                uid_problem(f"{where}.{key}", dv[key])
        if "period" in dv:
            try:
                parse_period(dv["period"])
            except ValueError as e:
                problems.append(f"{where}.period: {e}")
        if "value" in dv:
            de = dv.get("dataElement")
            err = _check_value(dv["value"], by_uid.get(de, "TEXT") if isinstance(de, str) else "TEXT")
            if err:
                problems.append(f"{where}: {err}")
        key = tuple(repr(dv.get(k)) for k in ("dataElement", "period", "orgUnit", "categoryOptionCombo",
                                        "attributeOptionCombo"))
        if key in seen:
            problems.append(f"{where}: duplicate of an earlier data value {key}")
        seen.add(key)
    return problems


def write(dvs, path, mapping=None, check=True):
    if check:
        problems = validate(dvs, mapping)
        if problems:
            raise ValueError(f"{len(problems)} problem(s), first: {problems[0]}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dvs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _parse_value(v):
    if v in ("true", "false"):
        return v == "true"
    try:
        x = float(v)
    except ValueError:
        return v
    return int(x) if re.fullmatch(r"-?\d+", v) else x

def to_frame(dvs, mapping=None):
    m = mapping or DEFAULT_MAPPING
    city_of = {u: c for c, u in m["org_units"].items()}
    col_of = {u: c for c, u in m["data_elements"].items()}
    rows = [{"city": city_of.get(dv["orgUnit"], dv["orgUnit"]),
             "week": pd.Timestamp(parse_period(dv["period"])[1]),
             "column": col_of.get(dv["dataElement"], dv["dataElement"]),
             "value": _parse_value(dv["value"])} for dv in dvs["dataValues"]]
    if not rows:
        return pd.DataFrame(columns=["city", "week"])
    wide = pd.DataFrame(rows).pivot_table(index=["city", "week"], columns="column", values="value",
                                          aggfunc="first").reset_index()
    wide.columns.name = None
    return wide
