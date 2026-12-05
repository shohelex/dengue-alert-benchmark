import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from dengue_alerts import sinan, triage


def _sinan_frame(n=600, seed=0):
    rng = np.random.default_rng(seed)
    classi = rng.choice([5, 10, 11, 12, 13, 8], size=n, p=[0.4, 0.35, 0.1, 0.03, 0.07, 0.05])
    crit = rng.choice([1, 2, 3], size=n, p=[0.7, 0.25, 0.05])
    dengue = np.isin(classi, [10, 11, 12])
    df = pd.DataFrame({"CLASSI_FIN": classi, "CRITERIO": crit})
    base = {"MIALGIA": (0.85, 0.55), "EXANTEMA": (0.45, 0.10), "DOR_RETRO": (0.40, 0.15),
            "CEFALEIA": (0.85, 0.75), "ARTRALGIA": (0.40, 0.30), "LEUCOPENIA": (0.30, 0.05)}
    for s in sinan.SINAN_SIGNS:
        pd_, pn = base.get(s, (0.3, 0.3))
        df[s] = np.where(rng.random(n) < np.where(dengue, pd_, pn), 1, 2)
    df["FEBRE"] = 1
    df.loc[rng.random(n) < 0.05, "VOMITO"] = 9
    df["CS_SEXO"] = rng.choice(["M", "F", "I"], size=n, p=[0.48, 0.5, 0.02])
    years = rng.integers(1, 90, size=n)
    df["NU_IDADE_N"] = 4000 + years
    df.loc[:4, "NU_IDADE_N"] = [3006, 2010, 1005, 9999, 4150]
    onset = pd.Timestamp("2024-03-01") + pd.to_timedelta(rng.integers(0, 90, n), unit="D")
    delay = rng.integers(0, 12, n)
    df["DT_SIN_PRI"] = onset.strftime("%Y-%m-%d")
    df["DT_NOTIFIC"] = (onset + pd.to_timedelta(delay, unit="D")).strftime("%Y-%m-%d")
    df.loc[5, "DT_NOTIFIC"] = "2023-01-01"
    df["CS_GESTANT"] = rng.choice([1, 5, 6, 9], size=n)
    df["HOSPITALIZ"] = np.where(dengue & (rng.random(n) < 0.3), 1, 2)
    df["ID_MN_RESI"] = 355030
    df["COMUNINF"] = np.where(rng.random(n) < 0.1, 330455, 355030)
    df["ALRM_ABDOM"] = np.where(classi == 11, 1, np.nan)
    df["GRAV_PULSO"] = np.where(classi == 12, 1, np.nan)
    df["RESUL_NS1"] = np.where(dengue, 1, 2)
    return df


def test_age_decoding():
    a = sinan.age_years(pd.Series(["4025", "3006", "2365", "1012", "0025", "5010", None]))
    assert a.iloc[0] == 25 and a.iloc[1] == 0.5 and abs(a.iloc[2] - 365 / 365.25) < 1e-9
    assert a.iloc[3] < 0.01 and a.iloc[4:].isna().all()
    assert list(sinan.age_group(pd.Series([0.5, 5, 29.9, 30, 61]))) == ["0-4", "5-14", "15-29", "30-44", "60+"]


def test_read_zip_and_chunks(tmp_path):
    df = _sinan_frame()
    df["NOT_NEEDED"] = "x"
    csv_path = tmp_path / "DENGBR24.csv"
    df.to_csv(csv_path, index=False, sep=";")
    zpath = tmp_path / "DENGBR24.csv.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.write(csv_path, "DENGBR24.csv")
    full = sinan.read_sinan(zpath, lab_only=False)
    assert len(full) == len(df) and "NOT_NEEDED" not in full and "ALRM_ABDOM" not in full
    assert isinstance(full["CLASSI_FIN"].iloc[0], str)
    lab = sinan.read_sinan(zpath, chunksize=97)
    keep = (df["CRITERIO"] == 1) & df["CLASSI_FIN"].isin([5, 10, 11, 12])
    assert len(lab) == keep.sum()
    assert len(sinan.read_sinan(csv_path, nrows=50, lab_only=False)) == 50


def test_features_match_triage_and_no_leakage():
    df = _sinan_frame().astype(str)
    X, y, info = sinan.to_model_features(df)
    rep = pd.DataFrame({**{s: [0] for s in sinan.SYMPTOMS + sinan.WARNING_SIGNS}, "illness_day": [1],
                        "age_group": ["0-4"], "sex": ["F"], "travel_14d": [0],
                        "submitted_at": [pd.Timestamp("2024-01-01")]})
    assert list(X.columns) == list(triage.features(rep).columns) == info["columns"]
    assert not any(c.startswith(("ALRM_", "GRAV_", "RESUL_")) or c in ("HOSPITALIZ", "CLASSI_FIN") for c in X)
    raw = _sinan_frame()
    keep = (raw["CRITERIO"] == 1) & raw["CLASSI_FIN"].isin([5, 10, 11, 12])
    assert info["n_lab_dengue_or_discarded"] == keep.sum()
    assert len(X) == len(y) == info["n"] <= keep.sum()
    assert set(y.unique()) == {0, 1}
    for s in ["TOSSE", "CORIZA", "ANOREXIA", "DOR_ABDOM", "travel_14d"] + sinan.WARNING_SIGNS:
        assert s in info["missing_features"] and (X[s] == 0).all()
    assert "EXANTEMA" not in info["missing_features"] and X["EXANTEMA"].sum() > 0
    assert X["illness_day"].between(1, 7).all()
    assert info["unrecorded_share"]["VOMITO"] > 0
    assert "LEUCOPENIA" in info["sinan_only_prevalence"]
    red = sinan.reduced_columns(info)
    assert "EXANTEMA" in red and "TOSSE" not in red and "moy_sin" not in red


def test_travel_proxy():
    X, _, info = sinan.to_model_features(_sinan_frame().astype(str), travel_proxy=True)
    assert "travel_14d" not in info["missing_features"] and 0 < X["travel_14d"].mean() < 0.3


def test_external_validation_of_reduced_model():
    X, y, info = sinan.to_model_features(_sinan_frame(n=1500, seed=1).astype(str))
    Xt, yt, _ = sinan.to_model_features(_sinan_frame(n=1500, seed=2).astype(str))
    cols = sinan.reduced_columns(info)
    model = LogisticRegression(max_iter=1000).fit(Xt[cols], yt)
    res = sinan.external_validation(model, X, y, n_boot=50)
    for k in ["auroc", "auprc", "brier", "calibration_intercept", "calibration_slope", "observed_expected"]:
        assert k in res and np.isfinite(res[k])
    assert res["auroc"] > 0.7 and res["auroc_ci"][0] < res["auroc"] < res["auroc_ci"][1]
    flat = sinan.external_validation(lambda Z: np.full(len(Z), 0.5), X, y)
    assert flat["auroc"] == pytest.approx(0.5)
    with pytest.raises(KeyError):
        sinan.external_validation(model, X.drop(columns="EXANTEMA"), y)


def test_edge_cases(tmp_path):
    df = _sinan_frame()
    p = tmp_path / "bom.csv"
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        df[["CLASSI_FIN"] + [c for c in df if c != "CLASSI_FIN"]].to_csv(f, index=False)
    assert "CLASSI_FIN" in sinan.read_sinan(p, lab_only=False)
    h = tmp_path / "empty.csv"
    df.iloc[:0].to_csv(h, index=False)
    assert len(sinan.read_sinan(h)) == 0 and len(sinan.read_sinan(h, chunksize=10)) == 0
    num = df.copy()
    num["COMUNINF"] = np.where(np.arange(len(num)) % 2, np.nan, 3304557)
    num["ID_MN_RESI"] = 330455
    num["CS_SEXO"] = np.nan
    X, y, info = sinan.to_model_features(num, travel_proxy=True)
    assert X["travel_14d"].sum() == 0 and X["male"].sum() == 0 and not X.isna().any().any()
    X0, y0, info0 = sinan.to_model_features(df.astype(str).iloc[:0])
    assert len(X0) == 0 and info0["n"] == 0 and info0["prevalence"] is None
    model = LogisticRegression(max_iter=1000).fit(X, y)
    assert sinan.external_validation(model, X0, y0)["n"] == 0
    one = sinan.external_validation(model, X[y == 1], y[y == 1], n_boot=5)
    assert "auroc" not in one and one["n"] == int((y == 1).sum())
