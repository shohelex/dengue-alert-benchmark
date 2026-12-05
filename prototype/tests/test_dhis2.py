import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import pytest

from dengue_alerts import dhis2


def _inputs():
    weeks = pd.to_datetime(["2026-12-21", "2026-12-28", "2027-01-04"])
    weekly = pd.DataFrame({"city": ["dhaka_north"] * 3 + ["sylhet"] * 3,
                           "week": list(weeks) * 2, "count": [12, 30, 4, 0, 2, 7]})
    alerts = pd.DataFrame({"city": ["dhaka_north"] * 3 + ["sylhet"] * 3, "week": list(weeks) * 2,
                           "alert_level": [1, "high", 0, False, True, "none"]})
    return weekly, alerts


def test_round_trip(tmp_path):
    weekly, alerts = _inputs()
    dvs = dhis2.to_data_value_set(weekly, alerts, dhis2.DEFAULT_MAPPING)
    assert dhis2.validate(dvs) == []
    assert dvs["dataSet"] == "PHdsDNGUE01" and len(dvs["dataValues"]) == 12
    assert {d["period"] for d in dvs["dataValues"]} == {"2026W52", "2026W53", "2027W1"}
    assert all(isinstance(d["value"], str) for d in dvs["dataValues"])
    path = dhis2.write(dvs, tmp_path / "out" / "dvs.json")
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")
    back = dhis2.read(path)
    assert back == dvs
    df = dhis2.to_frame(back).sort_values(["city", "week"]).reset_index(drop=True)
    exp = weekly.merge(alerts.assign(alert_level=[1, 3, 0, 0, 1, 0]), on=["city", "week"])
    exp = exp.sort_values(["city", "week"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(df[["city", "week", "count", "alert_level"]], exp,
                                  check_dtype=False)


def test_iso_week_edge_cases():
    p = dhis2.week_period
    assert p(dt.date(2026, 10, 14)) == "2026W42"
    assert p(dt.date(2026, 12, 28)) == "2026W53"
    assert p(pd.Timestamp("2027-01-03")) == "2026W53"
    assert p("2027-01-04") == "2027W1"
    assert p(dt.date(2024, 12, 30)) == "2025W1"
    assert p(dt.date(2021, 1, 1)) == "2020W53"
    d = dt.date(2015, 1, 1)
    while d < dt.date(2036, 1, 1):
        y, w, _ = d.isocalendar()
        assert p(d) == f"{y}W{w}"
        d += dt.timedelta(days=1)


def test_parse_period_and_other_week_types():
    assert dhis2.parse_period("2026W53") == ("Weekly", dt.date(2026, 12, 28))
    assert dhis2.parse_period("2025W1") == ("Weekly", dt.date(2024, 12, 30))
    for bad in ["2025W53", "2026W0", "2026W05", "2026W54", "2026-W42", "202642", "2026SunW99"]:
        with pytest.raises(ValueError):
            dhis2.parse_period(bad)
    assert dhis2.week_period(dt.date(2026, 10, 18), "WeeklySunday") == "2026SunW42"
    assert dhis2.parse_period("2026SunW42") == ("WeeklySunday", dt.date(2026, 10, 18))
    d = dt.date(2019, 12, 1)
    while d < dt.date(2028, 2, 1):
        for ptype in dhis2.WEEK_TYPES:
            per = dhis2.week_period(d, ptype)
            got_type, start = dhis2.parse_period(per)
            assert got_type == ptype and start <= d < start + dt.timedelta(days=7)
        d += dt.timedelta(days=1)


def test_validation_catches_bad_uids_periods_and_values():
    weekly, alerts = _inputs()
    dvs = dhis2.to_data_value_set(weekly, alerts)
    bad = json.loads(json.dumps(dvs))
    bad["dataSet"] = "short"
    bad["dataValues"][0]["orgUnit"] = "1abcdefghij"
    bad["dataValues"][1]["dataElement"] = "PHde-OUNT01"
    bad["dataValues"][2]["period"] = "2025W53"
    bad["dataValues"][3]["value"] = 5
    bad["dataValues"][4]["value"] = "-1"
    bad["dataValues"][5]["categoryOptionCombo"] = "abcdefghijkl"
    bad["dataValues"].append(dict(bad["dataValues"][6]))
    problems = dhis2.validate(bad)
    text = "\n".join(problems)
    assert "dataSet: invalid UID 'short'" in text
    assert "dataValues[0].orgUnit: invalid UID" in text
    assert "dataValues[1].dataElement: invalid UID" in text
    assert "dataValues[2].period" in text
    assert "dataValues[3]: value 5 is not a string" in text
    assert "dataValues[4]: value '-1' is not INTEGER_ZERO_OR_POSITIVE" in text
    assert "dataValues[5].categoryOptionCombo" in text
    assert "duplicate" in text
    assert len(problems) == 8
    with pytest.raises(ValueError):
        dhis2.write(bad, "unused.json")
    assert any("placeholder" in p for p in dhis2.validate(dvs, allow_placeholders=False))
    assert dhis2.validate({"rows": []}) == ["payload must be a dict with a 'dataValues' list"]


def test_empty_zero_nan_and_bad_inputs():
    A = pd.DataFrame
    assert dhis2.to_data_value_set(None, None)["dataValues"] == []
    assert dhis2.to_data_value_set(A({"city": [], "week": [], "count": []}))["dataValues"] == []
    assert dhis2.to_frame({"dataValues": []}).empty
    dvs = dhis2.to_data_value_set(A({"city": ["khulna", "sylhet"], "week": ["2026-10-12"] * 2,
                                     "count": [0.0, float("nan")]}),
                                  A({"city": ["khulna"], "week": ["2026-10-12"], "alert_level": [None]}))
    assert [(d["orgUnit"], d["value"]) for d in dvs["dataValues"]] == [("PHouKHUL001", "0")]
    dvs = dhis2.to_data_value_set(None, A({"city": ["khulna"], "week": ["2026-10-12"],
                                           "alert_level": ["moderate"]}))
    assert [(d["dataElement"], d["value"]) for d in dvs["dataValues"]] == [("PHdeALERT01", "2")]
    with pytest.raises(ValueError, match="no week"):
        dhis2.to_data_value_set(A({"city": ["khulna"], "week": [pd.NaT], "count": [1]}))
    with pytest.raises(ValueError, match="non-finite"):
        dhis2.to_data_value_set(A({"city": ["khulna"], "week": ["2026-10-12"], "count": [float("inf")]}))
    dup = dhis2.to_data_value_set(A({"city": ["khulna"] * 2, "week": ["2026-10-12", "2026-10-13"],
                                     "count": [1, 2]}))
    assert any("duplicate" in p for p in dhis2.validate(dup))
    probs = dhis2.validate({"dataValues": [{"dataElement": ["x"], "period": 2026,
                                            "orgUnit": "PHouKHUL001", "value": None}, "x"]})
    assert len(probs) == 4


def test_mapping_is_complete_and_unknown_city_rejected():
    m = dhis2.placeholder_mapping()
    assert len(m["org_units"]) == 12
    uids = list(m["org_units"].values()) + list(m["data_elements"].values()) + [m["data_set"]]
    assert all(dhis2.is_uid(u) and dhis2.is_placeholder(u) for u in uids)
    assert len(set(uids)) == len(uids)
    with pytest.raises(ValueError, match="no organisation-unit UID"):
        dhis2.to_data_value_set(pd.DataFrame({"city": ["cox_bazar"], "week": ["2026-10-12"], "count": [3]}))
    with pytest.raises(ValueError, match="unknown alert label"):
        dhis2.to_data_value_set(None, pd.DataFrame({"city": ["khulna"], "week": ["2026-10-12"],
                                                    "alert_level": ["severe"]}))
    m["category_option_combo"] = "PHcocDEFLT1"
    m["data_set"] = None
    dvs = dhis2.to_data_value_set(pd.DataFrame({"city": ["khulna"], "week": ["2026-10-12"],
                                                "count": [3.0]}), None, m)
    assert dvs == {"dataValues": [{"dataElement": "PHdeCOUNT01", "period": "2026W42",
                                   "orgUnit": "PHouKHUL001", "value": "3",
                                   "categoryOptionCombo": "PHcocDEFLT1"}]}
    assert dhis2.validate(dvs, m) == []
