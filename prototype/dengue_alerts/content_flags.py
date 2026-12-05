import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import SYMPTOMS, WARNING_SIGNS

DENGUE_TYPICAL = ["CEFALEIA", "MIALGIA", "ARTRALGIA", "DOR_RETRO", "EXANTEMA", "NAUSEA", "VOMITO", "PETEQUIA_N"]
RESPIRATORY = ["TOSSE", "CORIZA"]
PLAUSIBLE_ACCURACY_M = {"gps": (3, 60), "network": (20, 3000), "map_pick": (30, 500),
                        "address_geocode": (50, 3000)}
TYPICAL_ACCURACY_M = {"gps": 25, "network": 300, "map_pick": 90, "address_geocode": 180}
FEATURES = ["symptom_share", "all_symptoms", "dengue_and_respiratory_maxed", "warning_sign_count",
            "symptom_atypicality", "value_violations", "pregnant_implausible", "temp_out_of_range",
            "near_duplicates", "exact_duplicate", "no_diary", "accuracy_implausible", "accuracy_log_dev",
            "coarse_coordinates"]


def _bool(rep, cols):
    return np.column_stack([rep[c].fillna(False).astype(bool).to_numpy() if c in rep else np.zeros(len(rep), bool)
                            for c in cols]) if cols else np.zeros((len(rep), 0), bool)


def _naive_times(s):
    s = pd.to_datetime(s, errors="coerce")
    if isinstance(s, pd.Series) and getattr(s.dt, "tz", None) is not None:
        s = s.dt.tz_localize(None)
    elif isinstance(s, pd.Timestamp) and s.tzinfo is not None:
        s = s.tz_localize(None)
    return s


def _labels(is_fake):
    s = pd.Series(np.asarray(is_fake, dtype=object))
    known = s.notna().to_numpy()
    return s.where(known, False).astype(bool).to_numpy(), known


def _citizen_case(rep):
    if "stream" not in rep:
        return np.ones(len(rep), bool)
    case = rep["stream"].to_numpy() == "citizen"
    if "reporter_type" in rep:
        case &= rep["reporter_type"].to_numpy() != "citizen_breeding_site"
    return case


def symptom_prevalence(reports):
    case = _citizen_case(reports)
    if "stream" in reports:
        case = case | (reports["stream"].to_numpy() != "citizen")
    S = _bool(reports.loc[case], SYMPTOMS)
    return pd.Series((S.sum(0) + 1.0) / (S.shape[0] + 2.0), index=SYMPTOMS)


def _near_duplicates(rep, mask, t, window_days, max_diff, block=512):
    n = len(rep)
    near, exact = np.zeros(n), np.zeros(n)
    acc_col = "account_pseudonym" if "account_pseudonym" in rep else "account_id"
    if acc_col not in rep:
        return near, exact
    pos = np.flatnonzero(mask & np.isfinite(t))
    acc = rep[acc_col].to_numpy()[pos]
    sizes = pd.Series(acc).value_counts()
    multi = set(sizes.index[sizes > 1])
    if not multi:
        return near, exact
    flags = _bool(rep, SYMPTOMS + WARNING_SIGNS).astype(np.float32)
    ident = pd.Series("", index=rep.index)
    for c in ("age", "sex", "onset_date"):
        if c in rep:
            ident = ident + "|" + rep[c].astype(str)
    ident = pd.factorize(ident.to_numpy())[0]
    keep = pd.Series(acc).isin(multi).to_numpy()
    kpos = pos[keep]
    for idx in pd.Series(np.arange(kpos.size)).groupby(acc[keep]).indices.values():
        g = kpos[idx]
        g = g[np.argsort(t[g], kind="stable")]
        tg, F, cg = t[g], flags[g], ident[g]
        near_g, exact_g = np.zeros(g.size), np.zeros(g.size, bool)
        for a in range(0, g.size, block):
            r = np.arange(a, min(a + block, g.size))
            lo = np.searchsorted(tg, tg[r[0]] - window_days, "left")
            hi = np.searchsorted(tg, tg[r[-1]] + window_days, "right")
            for b in range(lo, hi, 8 * block):
                c = np.arange(b, min(b + 8 * block, hi))
                ham = F[r] @ (1 - F[c]).T + (1 - F[r]) @ F[c].T
                close = (np.abs(tg[r][:, None] - tg[c][None, :]) <= window_days) & (r[:, None] != c[None, :])
                near_g[r] += ((ham <= max_diff) & close).sum(1)
                exact_g[r] |= ((ham == 0) & close & (cg[r][:, None] == cg[c][None, :])).any(1)
        near[g], exact[g] = near_g, exact_g
    return near, exact


def content_features(reports, diary=None, prevalence=None, followup_days=3, as_of=None,
                     dup_window_days=7, dup_max_diff=2):
    rep = reports
    n = len(rep)
    case = _citizen_case(rep)
    out = pd.DataFrame(index=rep.index)
    out["citizen_case"] = case

    S = _bool(rep, SYMPTOMS)
    share = S.mean(1)
    out["symptom_share"] = share
    out["all_symptoms"] = (share >= 0.9).astype(float)
    dengue = _bool(rep, DENGUE_TYPICAL).mean(1)
    resp = _bool(rep, RESPIRATORY).all(1)
    out["dengue_and_respiratory_maxed"] = ((dengue >= 0.85) & resp).astype(float)
    out["warning_sign_count"] = _bool(rep, WARNING_SIGNS).sum(1).astype(float)
    if prevalence is None:
        prevalence = symptom_prevalence(rep)
    p = np.clip(pd.Series(prevalence).reindex(SYMPTOMS).fillna(0.5).to_numpy(float), 1e-3, 1 - 1e-3)
    out["symptom_atypicality"] = -(S * np.log(p) + ~S * np.log1p(-p)).mean(1)

    age = pd.to_numeric(rep["age"], errors="coerce").to_numpy(float) if "age" in rep else np.full(n, np.nan)
    sex = rep["sex"].astype(str).to_numpy() if "sex" in rep else np.full(n, "")
    preg = (rep["pregnant"].astype(str).str.lower().isin(["yes", "true", "1"]).to_numpy()
            if "pregnant" in rep else np.zeros(n, bool))
    preg_bad = preg & ((sex == "M") | (age < 12) | (age > 55))
    temp = (pd.to_numeric(rep["temp_max_c"], errors="coerce").to_numpy(float)
            if "temp_max_c" in rep else np.full(n, np.nan))
    temp_bad = (temp < 35.0) | (temp > 42.0)
    age_bad = (age < 0) | (age > 110)
    has_sub = "submitted_at" in rep
    sub = _naive_times(rep["submitted_at"]) if has_sub else pd.Series(pd.NaT, index=rep.index)
    t_days = ((sub - pd.Timestamp("1970-01-01")).dt.total_seconds() / 86400.0).to_numpy(float)
    onset_bad = np.zeros(n, bool)
    if "onset_date" in rep and has_sub:
        onset = _naive_times(rep["onset_date"])
        onset_bad = (onset > sub.dt.normalize()).to_numpy()
    ill = (pd.to_numeric(rep["illness_day"], errors="coerce").to_numpy(float)
           if "illness_day" in rep else np.full(n, np.nan))
    ill_bad = (ill < 1) | (ill > 30)
    out["pregnant_implausible"] = preg_bad.astype(float)
    out["temp_out_of_range"] = temp_bad.astype(float)
    out["value_violations"] = (preg_bad.astype(int) + temp_bad + age_bad + onset_bad + ill_bad).astype(float)

    near, exact = _near_duplicates(rep, case, t_days, dup_window_days, dup_max_diff)
    out["near_duplicates"] = near
    out["exact_duplicate"] = exact

    no_diary = np.zeros(n)
    if diary is not None and has_sub:
        if as_of is None:
            stamps = [sub.max()]
            if "submitted_at" in diary and len(diary):
                stamps.append(_naive_times(diary["submitted_at"]).max())
            stamps = [s for s in stamps if pd.notna(s)]
            as_of = max(stamps) if stamps else pd.NaT
        due = (sub <= _naive_times(pd.Timestamp(as_of)) - pd.Timedelta(days=followup_days)).to_numpy()
        has = rep["report_id"].isin(set(diary["report_id"])).to_numpy()
        no_diary = (due & ~has).astype(float)
    out["no_diary"] = no_diary

    src = rep["location_source"].astype(str).to_numpy() if "location_source" in rep else np.full(n, "")
    accm = (pd.to_numeric(rep["location_accuracy_m"], errors="coerce").to_numpy(float)
            if "location_accuracy_m" in rep else np.full(n, np.nan))
    lo = pd.Series(src).map({k: v[0] for k, v in PLAUSIBLE_ACCURACY_M.items()}).to_numpy(float)
    hi = pd.Series(src).map({k: v[1] for k, v in PLAUSIBLE_ACCURACY_M.items()}).to_numpy(float)
    typ = pd.Series(src).map(TYPICAL_ACCURACY_M).to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        out["accuracy_implausible"] = ((accm < lo) | (accm > hi) | (accm <= 0)).astype(float)
        dev = np.abs(np.log(np.maximum(accm, 1.0) / typ))
    out["accuracy_log_dev"] = np.nan_to_num(dev, nan=0.0)
    coarse = np.zeros(n)
    if "lat" in rep and "lon" in rep:
        def few_decimals(v):
            v = pd.to_numeric(v, errors="coerce").to_numpy(float)
            return np.isfinite(v) & (np.abs(np.round(v, 3) - v) < 1e-9)
        coarse = (few_decimals(rep["lat"]) & few_decimals(rep["lon"])).astype(float)
    out["coarse_coordinates"] = coarse

    out.loc[~case, FEATURES] = 0.0
    out[FEATURES] = out[FEATURES].astype(float)
    out.attrs["prevalence"] = pd.Series(prevalence).reindex(SYMPTOMS)
    return out


def rule_flag(features):
    f = features
    return (f["citizen_case"].astype(bool) & ((f["all_symptoms"] > 0) | (f["dengue_and_respiratory_maxed"] > 0)
            | (f["value_violations"] > 0) | (f["exact_duplicate"] > 0) | (f["no_diary"] > 0)
            | (f["accuracy_implausible"] > 0))).to_numpy()


def fit_scorer(features, is_fake, C=1.0, columns=None):
    columns = list(columns or FEATURES)
    y, known = _labels(is_fake)
    m = features["citizen_case"].to_numpy(bool) & known
    X = features.loc[m, columns].to_numpy(float)
    y = y[m]
    if y.size == 0 or y.min() == y.max():
        raise ValueError("is_fake needs both classes among citizen case reports")
    pipe = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000))
    pipe.fit(X, y)
    coef = pd.Series(pipe[-1].coef_[0] / np.where(pipe[0].scale_ > 0, pipe[0].scale_, 1.0), index=columns)
    return {"columns": columns, "pipeline": pipe, "coef_per_unit": coef,
            "prevalence": features.attrs.get("prevalence"), "train_fake_share": float(y.mean())}


def score(model, features):
    p = np.zeros(len(features))
    m = features["citizen_case"].to_numpy(bool)
    if m.any():
        p[m] = model["pipeline"].predict_proba(features.loc[m, model["columns"]].to_numpy(float))[:, 1]
    return p


def evaluate(prob, is_fake, thresholds=(0.2, 0.3, 0.5, 0.7), mask=None):
    prob = np.asarray(prob, float)
    y, keep = _labels(is_fake)
    if mask is not None:
        keep = keep & np.asarray(mask, bool)
    prob, y = prob[keep], y[keep]
    both = 0 < y.sum() < y.size
    rows = []
    for th in thresholds:
        flag = prob >= th
        tp = int((flag & y).sum())
        rows.append({"threshold": th, "flagged": int(flag.sum()),
                     "precision": tp / max(int(flag.sum()), 1),
                     "recall": tp / max(int(y.sum()), 1),
                     "false_flag_rate": int((flag & ~y).sum()) / max(int((~y).sum()), 1)})
    return {"n": int(y.size), "fake_share": float(y.mean()) if y.size else float("nan"),
            "mean_score": float(prob.mean()) if y.size else float("nan"),
            "roc_auc": float(roc_auc_score(y, prob)) if both else float("nan"),
            "average_precision": float(average_precision_score(y, prob)) if both else float("nan"),
            "brier": float(brier_score_loss(y, prob)) if y.size else float("nan"),
            "by_threshold": pd.DataFrame(rows)}
