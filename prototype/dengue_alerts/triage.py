import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from .data import SYMPTOMS, WARNING_SIGNS

AGE_GROUPS = ["0-4", "5-14", "15-29", "30-44", "45-59", "60+"]


def features(rep):
    X = pd.DataFrame(index=rep.index)
    for s in SYMPTOMS + WARNING_SIGNS:
        X[s] = rep[s].astype(float)
    X["illness_day"] = rep["illness_day"].astype(float)
    for g in AGE_GROUPS[1:]:
        X[f"age_{g}"] = (rep["age_group"] == g).astype(float)
    X["male"] = (rep["sex"] == "M").astype(float)
    X["travel_14d"] = rep["travel_14d"].astype(float)
    month = rep["submitted_at"].dt.month
    X["moy_sin"] = np.sin(2 * np.pi * month / 12)
    X["moy_cos"] = np.cos(2 * np.pi * month / 12)
    return X


def calibration(y, p):
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    m = LogisticRegression(C=1e6, max_iter=1000).fit(lp.reshape(-1, 1), y)
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def metrics(y, p):
    if len(np.unique(y)) < 2:
        return {"n": int(len(y))}
    ci, cs = calibration(y, p)
    return {"n": int(len(y)), "prevalence": float(np.mean(y)), "auroc": float(roc_auc_score(y, p)),
            "auprc": float(average_precision_score(y, p)), "brier": float(brier_score_loss(y, p)),
            "calibration_intercept": ci, "calibration_slope": cs}


def points_score(model, columns, scale=4):
    coef = pd.Series(model.coef_[0], index=columns)
    return (coef / coef.abs().max() * scale).round().astype(int).sort_values(ascending=False)


def train_and_evaluate(rep, truth=None, test_year=None, rng_seed=0):
    fac = rep[(rep["stream"] == "facility") & rep["test_result"].isin(["positive", "negative"])].copy()
    y = (fac["test_result"] == "positive").astype(int).to_numpy()
    X = features(fac)
    years = fac["submitted_at"].dt.year
    if test_year is None or (years == test_year).sum() == 0 or (years < test_year).sum() == 0:
        rng = np.random.default_rng(rng_seed)
        test_mask = rng.random(len(fac)) < 0.3
        split = "random 70/30"
    else:
        test_mask = (years == test_year).to_numpy()
        split = f"temporal: train < {test_year}, test = {test_year}"
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(X[~test_mask], y[~test_mask])
    gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=0).fit(X[~test_mask], y[~test_mask])
    res = {"split": split,
           "logistic": metrics(y[test_mask], lr.predict_proba(X[test_mask])[:, 1]),
           "gradient_boosting": metrics(y[test_mask], gb.predict_proba(X[test_mask])[:, 1])}
    if truth is not None:
        cit = rep[(rep["case_status"] == "suspected")].merge(
            truth[["report_id", "true_condition", "is_fake"]], on="report_id")
        cit = cit[~cit["is_fake"]]
        if len(cit):
            yc = (cit["true_condition"] == "dengue").astype(int).to_numpy()
            res["citizen_transfer_logistic"] = metrics(yc, lr.predict_proba(features(cit))[:, 1])
            res["citizen_transfer_gradient_boosting"] = metrics(yc, gb.predict_proba(features(cit))[:, 1])
    res["points"] = points_score(lr, X.columns).to_dict()
    return res, lr, gb
