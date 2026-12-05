import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from dengue_alerts import attacks, privacy, privacy_accounting as pa
from dengue_alerts.api import create_app

LAT0, LON0 = 23.80, 90.40


def _cells(rings=6):
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(LAT0, LON0, 8), rings))
    return pd.DataFrame({"h3": cells, "pop": 1000.0})


def _people(cells, rng, n=300):
    idx = rng.integers(0, len(cells), n)
    centres = np.array([h3.cell_to_latlng(c) for c in cells["h3"].to_numpy()[idx]])
    return centres[:, 0], centres[:, 1]


def test_person_key_uses_the_patient_not_the_staff_account():
    df = pd.DataFrame({"stream": ["facility", "facility", "citizen", "facility"],
                       "person_pseudonym": ["p1", "p2", "", ""], "account_pseudonym": ["staff", "staff", "c1", "staff"]})
    assert privacy.person_key(df).tolist() == ["p1", "p2", "c1", ""]


def _reports(rows):
    return pd.DataFrame([{"account_pseudonym": a, "person_pseudonym": p, "stream": s, "submitted_at": t, "city": "c", "h3_cell": "x"}
                         for a, p, s, t in rows])


def test_staff_entered_patients_are_not_merged_by_their_account():
    t = "2026-10-21T10:00:00+00:00"
    df = _reports([("staff", f"p{i}", "facility", t) for i in range(20)] + [("staff", "", "facility", t)] * 3)
    out, _ = privacy.weekly_release(df, "2026-W43", b"s", epsilon=1e6, k=1)
    assert out["n"].tolist() == [23]


def test_season_cap_stops_counting_after_m_reports():
    weeks = ["2026-10-07T10:00:00+00:00", "2026-10-14T10:00:00+00:00", "2026-10-21T10:00:00+00:00"]
    df = _reports([("c1", "", "citizen", w) for w in weeks] + [("c2", "", "citizen", weeks[2])])
    n = {w: privacy.weekly_release(df, w, b"s", 1e6, 1, max_per_season=2)[0]["n"].sum() for w in ("2026-W41", "2026-W42", "2026-W43")}
    assert n == {"2026-W41": 1, "2026-W42": 1, "2026-W43": 1}


def test_season_budget_has_no_factor_for_the_number_of_weeks():
    e, d = pa.season_budget(0.5, 2, k=5)
    assert e == 1.0 and d == pytest.approx(2 * privacy.stability_delta(0.5, 5))
    assert pa.season_budget(0.5, 2, fixed_domain=True) == (1.0, 0.0)


def test_stable_noise_repeats_per_key_and_keeps_the_laplace_scale():
    lat, lon = np.full(2, LAT0), np.full(2, LON0)
    a = privacy.stable_planar_laplace(lat, lon, ["k", "k"], 0.01, b"s")
    assert a[0][0] == a[0][1] and a[1][0] == a[1][1]
    n = 6000
    b = privacy.stable_planar_laplace(np.full(n, LAT0), np.full(n, LON0), [f"k{i}" for i in range(n)], 0.01, b"s")
    d = np.hypot((b[0] - LAT0) * privacy.METRES_PER_DEG_LAT, (b[1] - LON0) * privacy.METRES_PER_DEG_LAT * np.cos(np.radians(LAT0)))
    assert d.mean() == pytest.approx(200.0, rel=0.05)


def test_api_keeps_one_location_for_repeated_reports_from_a_place(monkeypatch):
    monkeypatch.setenv("DENGUE_ALERTS_KEYS", "r:reporter,o:health_officer")
    c = TestClient(create_app(db_path=":memory:", pseudonym_key="t", k_public=1))
    body = {"stream": "citizen", "reporter_type": "citizen_self_case", "account_id": "a", "city": "dhaka_north",
            "lat": LAT0, "lon": LON0, "case_status": "suspected", "symptoms": {}}
    for _ in range(4):
        assert c.post("/v1/reports", json=body, headers={"x-api-key": "r"}).status_code == 201
    rows = c.get("/v1/reports", headers={"x-api-key": "o"}).json()
    assert len({(r["lat_private"], r["lon_private"]) for r in rows}) == 1


def test_home_attack_is_easy_without_noise_and_hard_with_strong_noise():
    rng = np.random.default_rng(0)
    cells = _cells()
    places = attacks.candidate_places(cells)
    lat, lon = _people(cells, rng)
    weak = attacks.home_inference(lat, lon, places, 0.05, 1, rng)
    strong = attacks.home_inference(lat, lon, places, 0.002, 1, rng)
    assert weak["home_cell_hit"] > 0.8 and strong["home_cell_hit"] < 0.3
    assert strong["median_error_m"] > weak["median_error_m"]


def test_independent_noise_averages_out_and_stable_noise_does_not():
    rng = np.random.default_rng(1)
    cells = _cells()
    places = attacks.candidate_places(cells)
    lat, lon = _people(cells, rng, 400)
    one = attacks.home_inference(lat, lon, places, 0.004, 1, rng)["home_cell_hit"]
    seven = attacks.home_inference(lat, lon, places, 0.004, 7, rng)["home_cell_hit"]
    stable = attacks.home_inference(lat, lon, places, 0.004, 7, rng, stable_noise=True)["home_cell_hit"]
    assert seven > one + 0.1
    assert abs(stable - one) < 0.08


def test_auc_basics():
    assert attacks.auc([2, 3], [0, 1]) == 1.0
    assert attacks.auc([1, 1], [1, 1]) == 0.5
    assert attacks.auc([0], [1]) == 0.0


def test_membership_auc_falls_with_stronger_privacy_and_stays_above_a_coin_flip():
    rng = np.random.default_rng(2)
    counts = rng.poisson(8, 5000)
    weak = attacks.membership_auc(counts, 5.0, 1, rng)
    strong = attacks.membership_auc(counts, 0.1, 1, rng)
    assert weak > 0.9 and 0.5 < strong < 0.55
    assert attacks.membership_auc(counts, 1.0, 5, rng) < weak
