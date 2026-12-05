import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from dengue_alerts.api import create_app

REPORTER = {"x-api-key": "rep-key"}
OFFICER = {"x-api-key": "off-key"}
WEEK_43 = datetime(2026, 10, 21, 12, tzinfo=timezone.utc)


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def client(monkeypatch, clock=None, db_path=":memory:", key="test", **kw):
    monkeypatch.setenv("DENGUE_ALERTS_KEYS", "rep-key:reporter,off-key:health_officer,ana-key:analyst")
    opts = {"k_public": 1, "epsilon_counts": 50.0}
    opts.update(kw)
    return TestClient(create_app(db_path=db_path, pseudonym_key=key, clock=clock, **opts))


def report(i=0, status="suspected"):
    return {"stream": "citizen", "reporter_type": "citizen_self_case", "account_id": f"acc{i}",
            "city": "dhaka_north", "lat": 23.80, "lon": 90.40, "case_status": status, "illness_day": 2,
            "age_group": "15-29", "sex": "F", "symptoms": {"FEBRE": True, "CEFALEIA": True}}


def test_health(monkeypatch):
    assert client(monkeypatch).get("/v1/health").json()["status"] == "ok"


def test_submit_requires_reporter_role(monkeypatch):
    c = client(monkeypatch)
    assert c.post("/v1/reports", json=report()).status_code == 403
    assert c.post("/v1/reports", json=report(), headers={"x-api-key": "wrong"}).status_code == 401
    assert c.post("/v1/reports", json=report(), headers=REPORTER).status_code == 201


def test_validation_rejects_points_outside_bangladesh(monkeypatch):
    c = client(monkeypatch)
    bad = report()
    bad["lat"] = 10.0
    assert c.post("/v1/reports", json=bad, headers=REPORTER).status_code == 422


def test_records_are_pseudonymised_and_role_filtered(monkeypatch):
    c = client(monkeypatch)
    for i in range(3):
        c.post("/v1/reports", json=report(i), headers=REPORTER)
    assert c.get("/v1/reports").status_code == 403
    rows = c.get("/v1/reports", headers=OFFICER).json()
    assert len(rows) == 3
    assert all("account_id" not in r and "lat" not in r for r in rows)
    assert all(r["account_pseudonym"] not in ("acc0", "acc1", "acc2") for r in rows)
    ana = c.get("/v1/reports", headers={"x-api-key": "ana-key"}).json()
    assert all("account_pseudonym" not in r for r in ana)


def test_public_heatmap_and_officer_alerts(monkeypatch):
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock)
    for i in range(12):
        c.post("/v1/reports", json=report(i), headers=REPORTER)
    clock.t += timedelta(days=7)
    heat = c.get("/v1/heatmap").json()
    assert sum(r["n"] for r in heat) > 0
    assert c.get("/v1/alerts").status_code == 403
    assert isinstance(c.get("/v1/alerts", headers=OFFICER, params={"threshold": 1}).json(), list)


def test_public_heatmap_release_is_cached(monkeypatch):
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock)
    for i in range(20):
        c.post("/v1/reports", json=report(i), headers=REPORTER)
    clock.t += timedelta(days=7)
    first = c.get("/v1/heatmap").json()
    assert all(c.get("/v1/heatmap").json() == first for _ in range(5))


def test_heatmap_release_survives_restart(tmp_path, monkeypatch):
    db = str(tmp_path / "store.db")
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock, db_path=db, epsilon_counts=0.5)
    for i in range(30):
        c.post("/v1/reports", json=report(i), headers=REPORTER)
    clock.t += timedelta(days=7)
    before = c.get("/v1/heatmap").json()
    after = client(monkeypatch, clock, db_path=db, epsilon_counts=0.5).get("/v1/heatmap").json()
    assert before == after


def test_city_view_is_a_filter_of_the_single_release(monkeypatch):
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock, epsilon_counts=0.5)
    for i in range(15):
        c.post("/v1/reports", json=report(i), headers=REPORTER)
        other = report(100 + i)
        other.update(city="chattogram", lat=22.35, lon=91.80)
        c.post("/v1/reports", json=other, headers=REPORTER)
    clock.t += timedelta(days=7)
    everything = c.get("/v1/heatmap").json()
    north = c.get("/v1/heatmap", params={"city": "dhaka_north"}).json()
    assert north and north == [r for r in everything if r["city"] == "dhaka_north"]


def test_heatmap_counts_each_person_once_per_week(monkeypatch):
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock, epsilon_counts=1e6)
    for _ in range(25):
        c.post("/v1/reports", json=report(7), headers=REPORTER)
    clock.t += timedelta(days=7)
    assert sum(r["n"] for r in c.get("/v1/heatmap").json()) == 1


def test_heatmap_only_releases_completed_weeks(monkeypatch):
    clock = Clock(WEEK_43)
    c = client(monkeypatch, clock)
    c.post("/v1/reports", json=report(1), headers=REPORTER)
    assert c.get("/v1/heatmap", params={"week": "2026-W43"}).status_code == 400
    assert c.get("/v1/heatmap").json() == []
    clock.t += timedelta(days=7)
    assert c.get("/v1/heatmap", params={"week": "2026-W43"}).json() == c.get("/v1/heatmap").json()
    assert c.get("/v1/heatmap", params={"week": "2026-W99"}).status_code == 422


def test_privacy_endpoint_states_release_parameters(monkeypatch):
    p = client(monkeypatch, k_public=5, epsilon_counts=1.0).get("/v1/privacy").json()
    assert p["person_epsilon"] == 1.0 and p["k"] == 5 and p["max_reports_per_person"] == 1
    assert 0 < p["delta"] < 0.02 and p["domain"] == "observed cells"


def test_officer_cannot_submit_reports(monkeypatch):
    c = client(monkeypatch)
    assert c.post("/v1/reports", json=report(), headers=OFFICER).status_code == 403
