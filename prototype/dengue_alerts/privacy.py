import hashlib
import hmac
import math
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

METRES_PER_DEG_LAT = 111_320.0

ROLE_FIELDS = {
    "reporter": {"report_id"},
    "health_officer": {
        "report_id", "submitted_at", "stream", "reporter_type", "account_pseudonym", "facility_pseudonym",
        "city", "h3_cell", "lat_private", "lon_private", "location_type", "onset_date", "illness_day",
        "case_status", "test_type", "test_result", "symptom_score", "age_group", "sex", "pregnant",
        "travel_14d", "admitted",
    },
    "analyst": {
        "report_id", "submitted_at", "stream", "reporter_type", "city", "h3_cell", "lat_private",
        "lon_private", "onset_date", "illness_day", "case_status", "test_result", "symptom_score",
        "age_group", "sex", "travel_14d",
    },
}


def pseudonymise(values, key):
    key = key.encode() if isinstance(key, str) else key
    out = []
    for v in values:
        if v is None or (isinstance(v, float) and np.isnan(v)) or v == "":
            out.append("")
        else:
            out.append(hmac.new(key, str(v).encode(), hashlib.sha256).hexdigest()[:16])
    return np.array(out, dtype=object)


def planar_laplace(lat, lon, epsilon_per_m, rng):
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    r = rng.gamma(shape=2.0, scale=1.0 / epsilon_per_m, size=lat.shape)
    theta = rng.uniform(0, 2 * np.pi, size=lat.shape)
    dlat = r * np.sin(theta) / METRES_PER_DEG_LAT
    dlon = r * np.cos(theta) / (METRES_PER_DEG_LAT * np.cos(np.radians(lat)))
    return lat + dlat, lon + dlon


def stable_planar_laplace(lat, lon, keys, epsilon_per_m, secret):
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    out_lat, out_lon = np.empty(lat.shape), np.empty(lon.shape)
    for i, k in enumerate(keys):
        seed = int.from_bytes(hmac.new(secret, f"loc|{k}".encode(), hashlib.sha256).digest()[:8], "big")
        g = np.random.default_rng(seed)
        r, theta = g.gamma(2.0, 1.0 / epsilon_per_m), g.uniform(0, 2 * np.pi)
        out_lat[i] = lat[i] + r * np.sin(theta) / METRES_PER_DEG_LAT
        out_lon[i] = lon[i] + r * np.cos(theta) / (METRES_PER_DEG_LAT * np.cos(np.radians(lat[i])))
    return out_lat, out_lon


def expected_displacement_m(epsilon_per_m):
    return 2.0 / epsilon_per_m


def laplace_counts(counts, epsilon, rng):
    counts = np.asarray(counts, dtype=float)
    noisy = counts + rng.laplace(0.0, 1.0 / epsilon, size=counts.shape)
    return np.clip(np.round(noisy), 0, None).astype(int)


def suppress_small(counts, k):
    return np.asarray(counts) >= k


def protect_reports(rep, key, epsilon_geo_per_m, rng, res=8, stable_locations=False):
    import h3

    out = rep.copy()
    out["account_pseudonym"] = pseudonymise(out["account_id"], key)
    out["device_pseudonym"] = pseudonymise(out["device_id"], key)
    out["facility_pseudonym"] = pseudonymise(out["facility_id"], key)
    person_ids = out["person_id"] if "person_id" in out else pd.Series([""] * len(out), index=out.index)
    out["person_pseudonym"] = pseudonymise(person_ids.fillna(""), key)
    if stable_locations:
        who = person_key(out).to_numpy()
        place = [h3.latlng_to_cell(a, b, 10) for a, b in zip(out["lat"], out["lon"])]
        lat, lon = stable_planar_laplace(out["lat"].to_numpy(), out["lon"].to_numpy(),
                                         [f"{w}|{c}" for w, c in zip(who, place)], epsilon_geo_per_m, noise_key(key))
    else:
        lat, lon = planar_laplace(out["lat"].to_numpy(), out["lon"].to_numpy(), epsilon_geo_per_m, rng)
    out["lat_private"], out["lon_private"] = np.round(lat, 5), np.round(lon, 5)
    out["h3_cell"] = [h3.latlng_to_cell(a, b, res) for a, b in zip(lat, lon)]
    drop = ["account_id", "person_id", "device_id", "facility_id", "lat", "lon", "age", "trimester", "travel_destination"]
    return out.drop(columns=[c for c in drop if c in out.columns])


def view_for_role(df, role):
    allowed = ROLE_FIELDS.get(role)
    if allowed is None:
        raise PermissionError(f"unknown role {role!r}")
    return df[[c for c in df.columns if c in allowed]]


def publish_cell_counts(df, group_cols, k, epsilon, rng, count_col="n"):
    agg = df.groupby(group_cols).size().rename(count_col).reset_index()
    agg[count_col] = laplace_counts(agg[count_col].to_numpy(), epsilon, rng)
    agg = agg[suppress_small(agg[count_col], k)]
    return agg.reset_index(drop=True)


def iso_week_label(ts):
    y, w, _ = pd.Timestamp(ts).isocalendar()
    return f"{y}-W{w:02d}"


def iso_week_bounds(label):
    y, w = label.split("-W")
    start = datetime.combine(date.fromisocalendar(int(y), int(w), 1), datetime.min.time(), timezone.utc)
    return start, start + timedelta(days=7)


def last_completed_week(now):
    return iso_week_label(pd.Timestamp(now) - pd.Timedelta(days=7))


def noise_key(pseudonym_key):
    key = pseudonym_key.encode() if isinstance(pseudonym_key, str) else pseudonym_key
    return hmac.new(key, b"prism-dengue/release-noise/v1", hashlib.sha256).digest()


def keyed_laplace(labels, epsilon, secret):
    out = np.empty(len(labels))
    for i, lab in enumerate(labels):
        seed = int.from_bytes(hmac.new(secret, str(lab).encode(), hashlib.sha256).digest()[:8], "big")
        out[i] = np.random.default_rng(seed).laplace(0.0, 1.0 / epsilon)
    return out


def person_key(df):
    n = len(df)
    pp = df["person_pseudonym"].fillna("").astype(str) if "person_pseudonym" in df else pd.Series([""] * n, index=df.index)
    ac = df["account_pseudonym"].fillna("").astype(str) if "account_pseudonym" in df else pd.Series([""] * n, index=df.index)
    if "stream" in df:
        ac = ac.where(df["stream"].astype(str) != "facility", "")
    return pp.where(pp != "", ac)


def bound_contributions(df, max_per_person=1, time_col="submitted_at"):
    if max_per_person < 1:
        raise ValueError("max_per_person must be >= 1")
    if df.empty:
        return df
    d = df.sort_values(time_col, kind="stable") if time_col in df.columns else df
    person = person_key(d)
    linked = person != ""
    rank = d[linked].groupby(person[linked]).cumcount()
    keep = ~linked
    keep.loc[rank.index] = rank < max_per_person
    return d[keep]


def stability_delta(epsilon, k, max_per_person=1):
    m = max_per_person
    if k < m + 0.5:
        return 1.0
    worst = max(math.exp(epsilon * m), m * math.exp(epsilon))
    return min(1.0, 0.5 * math.exp(-epsilon * (k - 0.5)) * worst)


def weekly_release(df, week, secret, epsilon, k, max_per_person=1, domain=None,
                   group_cols=("city", "h3_cell"), time_col="submitted_at", max_per_season=None):
    group_cols = list(group_cols)
    start, end = iso_week_bounds(week)
    if not df.empty:
        t = pd.to_datetime(df[time_col], utc=True)
        if max_per_season is not None:
            season_start = pd.Timestamp(start.year, 1, 1, tz="UTC")
            kept = bound_contributions(df[(t >= season_start) & (t < end)], max_per_season, time_col=time_col)
            df, t = kept, t.loc[kept.index]
        df = bound_contributions(df[(t >= start) & (t < end)], max_per_person, time_col=time_col)
    counts = (df.groupby(group_cols).size().rename("n") if not df.empty
              else pd.Series(dtype=int, name="n", index=pd.MultiIndex.from_tuples([], names=group_cols)))
    if domain is not None:
        idx = pd.MultiIndex.from_frame(pd.DataFrame(domain)[group_cols].drop_duplicates())
        counts = counts.reindex(idx, fill_value=0)
    agg = counts.reset_index()
    labels = [week + "|" + "|".join(map(str, row)) for row in agg[group_cols].itertuples(index=False)]
    noisy = agg["n"].to_numpy(float) + keyed_laplace(labels, epsilon, secret)
    agg["n"] = np.clip(np.round(noisy), 0, None).astype(int)
    agg = agg[suppress_small(agg["n"], k)].reset_index(drop=True)
    delta = 0.0 if domain is not None else stability_delta(epsilon, k, max_per_person)
    meta = {"week": week, "epsilon_per_count": epsilon, "person_epsilon": max_per_person * epsilon,
            "delta": delta, "k": k, "max_reports_per_person": max_per_person, "max_reports_per_season": max_per_season,
            "domain": "fixed" if domain is not None else "observed cells"}
    return agg, meta


def reidentification_risk(true_lat, true_lon, released_lat, released_lon, radius_m=50.0):
    dlat = (np.asarray(released_lat) - np.asarray(true_lat)) * METRES_PER_DEG_LAT
    dlon = (np.asarray(released_lon) - np.asarray(true_lon)) * METRES_PER_DEG_LAT * np.cos(np.radians(true_lat))
    return float(np.mean(np.hypot(dlat, dlon) <= radius_m))


def to_frame(records):
    return pd.DataFrame.from_records(records)
