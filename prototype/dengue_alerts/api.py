import json
import os
import secrets
import sqlite3
import threading
import uuid
import warnings
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

from .privacy_accounting import season_budget
from .privacy import (iso_week_bounds, last_completed_week, noise_key, protect_reports, view_for_role,
                      weekly_release)

SYMPTOM_FIELDS = ["FEBRE", "CEFALEIA", "MIALGIA", "ARTRALGIA", "DOR_RETRO", "EXANTEMA", "NAUSEA", "VOMITO",
                  "ANOREXIA", "DIARREIA", "SANGRAMENTO", "DOR_ABDOM", "LETARGIA", "DOR_COSTAS", "CONJUNTVIT",
                  "PETEQUIA_N", "TOSSE", "CORIZA", "DOR_ABDOM_INTENSA", "VOMITO_PERSIST", "SANGRAMENTO_MUCOSA",
                  "LETARGIA_INTENSA"]


class ReportIn(BaseModel):
    stream: str = Field(pattern="^(facility|citizen)$")
    reporter_type: str
    account_id: str
    person_id: str = ""
    device_id: str = ""
    facility_id: str = ""
    city: str
    lat: float = Field(ge=20.5, le=26.7)
    lon: float = Field(ge=88.0, le=92.7)
    location_type: str = "home"
    onset_date: Optional[str] = None
    illness_day: Optional[int] = Field(default=None, ge=0, le=30)
    case_status: str = Field(pattern="^(suspected|confirmed|discarded|not_applicable)$")
    test_type: str = ""
    test_result: str = ""
    age_group: str = ""
    sex: str = ""
    pregnant: str = "not_applicable"
    travel_14d: bool = False
    admitted: bool = False
    symptoms: dict = Field(default_factory=dict)


def _keys():
    raw = os.environ.get("DENGUE_ALERTS_KEYS", "")
    out = {}
    for item in raw.split(","):
        if ":" in item:
            k, r = item.split(":", 1)
            out[k.strip()] = r.strip()
    return out


def role_of(x_api_key: Optional[str] = Header(default=None)):
    if x_api_key is None:
        return "public"
    role = _keys().get(x_api_key)
    if role is None:
        raise HTTPException(status_code=401, detail="unknown API key")
    return role


class Store:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("CREATE TABLE IF NOT EXISTS reports (report_id TEXT PRIMARY KEY, payload TEXT)")
        self.conn.commit()

    def insert(self, row):
        with self.lock:
            self.conn.execute("INSERT INTO reports VALUES (?, ?)", (row["report_id"], json.dumps(row, default=str)))
            self.conn.commit()

    def frame(self):
        with self.lock:
            rows = self.conn.execute("SELECT payload FROM reports").fetchall()
        return pd.DataFrame([json.loads(r[0]) for r in rows])


def create_app(db_path=None, pseudonym_key=None, epsilon_geo_per_m=None, k_public=None, epsilon_counts=None,
               max_reports_per_person=None, cell_domain=None, clock=None, max_reports_per_season=None):
    app = FastAPI(title="dengue-alerts", version="0.1.0")
    now = clock or (lambda: datetime.now(timezone.utc))
    store = Store(db_path or os.environ.get("DENGUE_ALERTS_DB", ":memory:"))
    key = pseudonym_key or os.environ.get("DENGUE_ALERTS_PSEUDONYM_KEY")
    if not key:
        key = secrets.token_hex(32)
        warnings.warn("DENGUE_ALERTS_PSEUDONYM_KEY is not set; using a random per-process key.")
    eps_geo = epsilon_geo_per_m or float(os.environ.get("DENGUE_ALERTS_EPS_GEO", "0.01"))
    k_pub = k_public or int(os.environ.get("DENGUE_ALERTS_K", "5"))
    eps_cnt = epsilon_counts or float(os.environ.get("DENGUE_ALERTS_EPS_COUNTS", "1.0"))
    max_rep = max_reports_per_person or int(os.environ.get("DENGUE_ALERTS_MAX_REPORTS", "1"))
    max_season = max_reports_per_season or int(os.environ.get("DENGUE_ALERTS_MAX_SEASON", "2"))
    secret = noise_key(key)
    rng = np.random.default_rng()

    @app.get("/v1/health")
    def health():
        return {"status": "ok", "time": now().isoformat()}

    @app.post("/v1/reports", status_code=201)
    def submit(report: ReportIn, role: str = Depends(role_of)):
        if role != "reporter":
            raise HTTPException(status_code=403, detail="reporter role required")
        rec = report.model_dump()
        sym = rec.pop("symptoms")
        for s in SYMPTOM_FIELDS:
            rec[s] = bool(sym.get(s, False))
        rec["report_id"] = "R" + uuid.uuid4().hex[:11]
        rec["submitted_at"] = now().isoformat()
        df = protect_reports(pd.DataFrame([rec]), key, eps_geo, rng, stable_locations=True)
        stored = df.iloc[0].to_dict()
        store.insert(stored)
        return {"report_id": stored["report_id"], "h3_cell": stored["h3_cell"]}

    @app.get("/v1/reports")
    def list_reports(role: str = Depends(role_of), limit: int = Query(100, le=10000)):
        if role not in ("health_officer", "analyst"):
            raise HTTPException(status_code=403, detail="health_officer or analyst role required")
        df = store.frame()
        if df.empty:
            return []
        return json.loads(view_for_role(df, role).head(limit).to_json(orient="records"))

    releases = {}

    def release(week):
        if week not in releases:
            df = store.frame()
            if not df.empty:
                df = df[df["case_status"].isin(["confirmed", "suspected"])]
            releases[week] = weekly_release(df, week, secret, eps_cnt, k_pub, max_rep, domain=cell_domain,
                                            max_per_season=max_season)
        return releases[week]

    @app.get("/v1/heatmap")
    def heatmap(city: Optional[str] = None, week: Optional[str] = Query(None, pattern=r"^\d{4}-W\d{2}$")):
        latest = last_completed_week(now())
        week = week or latest
        try:
            _, end = iso_week_bounds(week)
        except ValueError:
            raise HTTPException(status_code=422, detail="invalid ISO week")
        if end > now():
            raise HTTPException(status_code=400, detail=f"week {week} has not ended; latest release is {latest}")
        agg, _ = release(week)
        if city:
            agg = agg[agg["city"] == city]
        return json.loads(agg.to_json(orient="records"))

    @app.get("/v1/privacy")
    def privacy_parameters():
        _, meta = weekly_release(pd.DataFrame(), last_completed_week(now()), secret, eps_cnt, k_pub, max_rep,
                                 domain=cell_domain, max_per_season=max_season)
        meta.pop("week")
        meta["person_season_epsilon"], meta["person_season_delta"] = season_budget(
            eps_cnt, max_season, k_pub, fixed_domain=cell_domain is not None)
        meta.update({"schedule": "one release per completed ISO week (UTC); per-city views are filters of it",
                     "geo_epsilon_per_m": eps_geo})
        return meta

    @app.get("/v1/alerts")
    def alerts(role: str = Depends(role_of), threshold: int = 10):
        if role not in ("health_officer",):
            raise HTTPException(status_code=403, detail="health_officer role required")
        df = store.frame()
        if df.empty:
            return []
        df["submitted_at"] = pd.to_datetime(df["submitted_at"])
        recent = df[df["submitted_at"] >= df["submitted_at"].max() - pd.Timedelta(days=7)]
        cnt = recent[recent["case_status"].isin(["confirmed", "suspected"])].groupby("h3_cell").size()
        return [{"h3_cell": c, "reports_7d": int(n)} for c, n in cnt.items() if n >= threshold]

    app.state.store = store
    return app


app = create_app()
