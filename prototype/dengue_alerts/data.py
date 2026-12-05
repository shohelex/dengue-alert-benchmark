from pathlib import Path

import numpy as np
import pandas as pd

REPO_DIR = Path(__file__).resolve().parents[2]
SYMPTOMS = ["CEFALEIA", "MIALGIA", "ARTRALGIA", "DOR_RETRO", "EXANTEMA", "NAUSEA", "VOMITO", "ANOREXIA",
            "DIARREIA", "SANGRAMENTO", "DOR_ABDOM", "LETARGIA", "DOR_COSTAS", "CONJUNTVIT", "PETEQUIA_N",
            "TOSSE", "CORIZA"]
WARNING_SIGNS = ["DOR_ABDOM_INTENSA", "VOMITO_PERSIST", "SANGRAMENTO_MUCOSA", "LETARGIA_INTENSA"]


def read_table(run_dir, name, columns=None):
    run_dir = Path(run_dir)
    single = run_dir / f"{name}.parquet"
    if single.exists():
        return pd.read_parquet(single, columns=columns)
    files = sorted((run_dir / name).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"{name} not found in {run_dir}")
    return pd.concat([pd.read_parquet(f, columns=columns) for f in files], ignore_index=True)


def load_run(run_dir, with_truth=True):
    rep = read_table(run_dir, "reports")
    out = {"reports": rep,
           "official": read_table(run_dir, "official_daily"),
           "cells": pd.read_csv(Path(run_dir) / "cells.csv")}
    if with_truth:
        out["truth"] = read_table(run_dir, "ground_truth",
                                  ["report_id", "true_condition", "is_fake", "sybil_campaign"])
        out["latent"] = read_table(run_dir, "latent_cell_week")
    return out


def load_weather(cities=None):
    path = REPO_DIR / "data" / "raw" / "weather" / "nasa_power_daily_cities.csv"
    w = pd.read_csv(path)
    w["date"] = pd.to_datetime(w["date"])
    w["city"] = (w["city"].str.lower().str.replace(" ", "_")
                 .replace({"chittagong": "chattogram", "comilla": "cumilla", "barisal": "barishal"}))
    for c in ("T2M", "PRECTOTCORR", "RH2M"):
        w.loc[w[c] <= -900, c] = np.nan
    if cities is not None:
        w = w[w["city"].isin(cities)]
    return w


def monthly_weather(w):
    m = (w.groupby(["city", pd.Grouper(key="date", freq="MS")])
         .agg(t_mean=("T2M", "mean"), rain_mm=("PRECTOTCORR", "sum"), rh=("RH2M", "mean"))
         .reset_index().rename(columns={"date": "month"}))
    return m
