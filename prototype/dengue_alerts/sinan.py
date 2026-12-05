import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .data import SYMPTOMS, WARNING_SIGNS
from .triage import AGE_GROUPS, metrics

SINAN_SIGNS = ["FEBRE", "MIALGIA", "CEFALEIA", "EXANTEMA", "VOMITO", "NAUSEA", "DOR_COSTAS", "CONJUNTVIT",
               "ARTRITE", "ARTRALGIA", "PETEQUIA_N", "LEUCOPENIA", "LACO", "DOR_RETRO"]
SYMPTOM_MAP = {s: s for s in SYMPTOMS if s in SINAN_SIGNS}
SINAN_ONLY = [s for s in SINAN_SIGNS if s not in SYMPTOM_MAP]
DENGUE_CLASSES = (10, 11, 12)
DISCARDED = 5
LAB_CRITERION = 1
COLUMNS = (SINAN_SIGNS + ["CLASSI_FIN", "CRITERIO", "CS_SEXO", "NU_IDADE_N", "CS_GESTANT", "DT_SIN_PRI",
                          "DT_NOTIFIC", "HOSPITALIZ", "ID_MN_RESI", "COMUNINF", "SG_UF_NOT", "NU_ANO"])
LEAKAGE_PREFIXES = ("ALRM_", "GRAV_", "RESUL_", "DT_ALRM", "DT_GRAV")
NON_PREDICTORS = ["CLASSI_FIN", "CRITERIO", "HOSPITALIZ", "EVOLUCAO", "SOROTIPO", "DT_ENCERRA", "DT_OBITO"]
MAX_ILLNESS_DAY = 7


def _sniff_sep(path, encoding):
    path = Path(path)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if not n.endswith("/"))
            with z.open(name) as f:
                head = f.readline().decode(encoding)
    else:
        with open(path, encoding=encoding, newline="") as f:
            head = f.readline()
    try:
        return csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _codes(s):
    return pd.to_numeric(s, errors="coerce")


def _colname(c):
    c = str(c).strip().strip('"')
    for bom in ("﻿", "ï»¿"):
        c = c[len(bom):] if c.startswith(bom) else c
    return c.strip().strip('"').upper()


def _municipality(s):
    return _codes(s).round().astype("Int64").astype("string").str[:6]


def _validation_rows(df):
    cf, cr = _codes(df["CLASSI_FIN"]), _codes(df["CRITERIO"])
    return (cr == LAB_CRITERION) & (cf.isin(DENGUE_CLASSES) | (cf == DISCARDED))


def read_sinan(path, nrows=None, chunksize=None, lab_only=True, encoding="latin-1", columns=COLUMNS):
    wanted = {c.upper() for c in columns}
    sep = _sniff_sep(path, encoding)
    kw = dict(sep=sep, dtype=str, encoding=encoding, nrows=nrows, compression="infer",
              usecols=lambda c: _colname(c) in wanted, keep_default_na=True)
    if Path(path).suffix.lower() == ".zip":
        kw["compression"] = "zip"

    def tidy(d):
        d = d.rename(columns=_colname)
        d = d.apply(lambda s: s.str.strip())
        return d[_validation_rows(d)] if lab_only and {"CLASSI_FIN", "CRITERIO"} <= set(d) else d

    if chunksize is None:
        return tidy(pd.read_csv(path, **kw)).reset_index(drop=True)
    parts = [tidy(c) for c in pd.read_csv(path, chunksize=chunksize, **kw)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=sorted(wanted))


def age_years(nu_idade_n):
    v = _codes(nu_idade_n)
    unit, value = v // 1000, v % 1000
    per_year = unit.map({1: 24 * 365.25, 2: 365.25, 3: 12.0, 4: 1.0})
    age = value / per_year
    return age.where((v >= 1000) & (v < 5000) & (age <= 120))


def age_group(age):
    return pd.cut(age, [0, 5, 15, 30, 45, 60, np.inf], right=False, labels=AGE_GROUPS).astype(object)


def reduced_columns(info, drop_season=True):
    drop = set(info["missing_features"]) | (set(info["season_features"]) if drop_season else set())
    return [c for c in info["columns"] if c not in drop]


def to_model_features(df, travel_proxy=False):
    for c in df.columns:
        if c.upper().startswith(LEAKAGE_PREFIXES):
            df = df.drop(columns=c)
    need = ["CLASSI_FIN", "CRITERIO", "NU_IDADE_N", "DT_SIN_PRI", "DT_NOTIFIC"]
    absent = [c for c in need if c not in df]
    if absent:
        raise KeyError(f"SINAN columns missing: {absent}")
    info = {"n_input": int(len(df))}
    d = df[_validation_rows(df)].copy()
    info["n_lab_dengue_or_discarded"] = int(len(d))
    y = _codes(d["CLASSI_FIN"]).isin(DENGUE_CLASSES).astype(int)
    info["label_counts"] = {str(k): int(v) for k, v in _codes(d["CLASSI_FIN"]).value_counts().sort_index().items()}

    age = age_years(d["NU_IDADE_N"])
    onset = pd.to_datetime(d["DT_SIN_PRI"], errors="coerce")
    notif = pd.to_datetime(d["DT_NOTIFIC"], errors="coerce")
    day = (notif - onset).dt.days + 1
    ok = age.notna() & day.notna() & (day >= 1)
    info["dropped_bad_age"] = int(age.isna().sum())
    info["dropped_bad_dates"] = int((age.notna() & ~(day.notna() & (day >= 1))).sum())
    info["illness_day_clipped"] = int((ok & (day > MAX_ILLNESS_DAY)).sum())
    d, y, age, day, notif = d[ok], y[ok], age[ok], day[ok], notif[ok]

    X = pd.DataFrame(index=d.index)
    missing, unrecorded = [], {}
    for s in SYMPTOMS + WARNING_SIGNS:
        src = SYMPTOM_MAP.get(s)
        if src is None or src not in d:
            X[s] = 0.0
            missing.append(s)
        else:
            code = _codes(d[src])
            X[s] = (code == 1).astype(float)
            unrecorded[s] = float((~code.isin([1, 2])).mean()) if len(d) else 0.0
    X["illness_day"] = day.clip(upper=MAX_ILLNESS_DAY).astype(float)
    groups = age_group(age)
    for g in AGE_GROUPS[1:]:
        X[f"age_{g}"] = (groups == g).astype(float)
    sex = d["CS_SEXO"].astype(str).str.strip().str.upper() if "CS_SEXO" in d else pd.Series("I", index=d.index)
    X["male"] = (sex == "M").astype(float)
    if travel_proxy and {"COMUNINF", "ID_MN_RESI"} <= set(d):
        inf, res = _municipality(d["COMUNINF"]), _municipality(d["ID_MN_RESI"])
        X["travel_14d"] = (inf.notna() & res.notna() & (inf != res)).fillna(False).astype(float)
    else:
        X["travel_14d"] = 0.0
        missing.append("travel_14d")
    month = notif.dt.month
    X["moy_sin"] = np.sin(2 * np.pi * month / 12)
    X["moy_cos"] = np.cos(2 * np.pi * month / 12)

    assert not set(X.columns) & set(NON_PREDICTORS)
    yv = y.to_numpy()
    extra = {}
    for s in SINAN_ONLY:
        if s in d:
            yes = (_codes(d[s]) == 1).to_numpy()
            extra[s] = {"dengue": float(yes[yv == 1].mean()) if (yv == 1).any() else None,
                        "discarded": float(yes[yv == 0].mean()) if (yv == 0).any() else None}
    pregnant = _codes(d["CS_GESTANT"]).isin([1, 2, 3, 4]) if "CS_GESTANT" in d else pd.Series(False, index=d.index)
    info.update({
        "n": int(len(X)), "prevalence": float(yv.mean()) if len(yv) else None,
        "columns": list(X.columns), "missing_features": missing, "symptom_map": dict(SYMPTOM_MAP),
        "unrecorded_share": unrecorded, "sinan_only_prevalence": extra,
        "season_features": ["moy_sin", "moy_cos"], "season_mismatch": True,
        "n_pregnant": int(pregnant.sum()),
        "excluded_predictors": "ALRM_*, GRAV_*, RESUL_*, CLASSI_FIN, CRITERIO, HOSPITALIZ, EVOLUCAO"})
    return X.reset_index(drop=True), pd.Series(yv, name="dengue"), info


def _predict(model, X):
    cols = getattr(model, "feature_names_in_", None)
    if cols is not None:
        absent = [c for c in cols if c not in X]
        if absent:
            raise KeyError(f"model features not in X: {absent}")
        X = X[list(cols)]
    if hasattr(model, "predict_proba"):
        return np.asarray(model.predict_proba(X))[:, 1]
    return np.asarray(model(X), dtype=float)


def external_validation(model, X, y, n_boot=0, seed=0):
    y = np.asarray(y).astype(int)
    if len(y) == 0:
        return {"n": 0, "mean_predicted": None, "observed_expected": None}
    p = _predict(model, X)
    res = metrics(y, p)
    res["mean_predicted"] = float(p.mean()) if len(p) else None
    res["observed_expected"] = float(y.mean() / p.mean()) if len(p) and p.mean() > 0 else None
    if n_boot and "auroc" in res:
        rng = np.random.default_rng(seed)
        keys = ["auroc", "auprc", "brier", "calibration_intercept", "calibration_slope"]
        draws = {k: [] for k in keys}
        for _ in range(n_boot):
            i = rng.integers(0, len(y), len(y))
            if len(np.unique(y[i])) < 2:
                continue
            m = metrics(y[i], p[i])
            for k in keys:
                draws[k].append(m[k])
        for k in keys:
            if draws[k]:
                res[f"{k}_ci"] = [float(np.percentile(draws[k], 2.5)), float(np.percentile(draws[k], 97.5))]
    return res
