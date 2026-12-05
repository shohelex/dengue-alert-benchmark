import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from dengue_alerts import content_flags as cf
from dengue_alerts.data import SYMPTOMS, WARNING_SIGNS

PREV = {"CEFALEIA": 0.8, "MIALGIA": 0.75, "ARTRALGIA": 0.5, "DOR_RETRO": 0.35, "EXANTEMA": 0.2,
        "NAUSEA": 0.4, "VOMITO": 0.25, "ANOREXIA": 0.3, "DIARREIA": 0.1, "SANGRAMENTO": 0.05,
        "DOR_ABDOM": 0.15, "LETARGIA": 0.2, "DOR_COSTAS": 0.2, "CONJUNTVIT": 0.05, "PETEQUIA_N": 0.05,
        "TOSSE": 0.1, "CORIZA": 0.1}


def _reports(rng, n_gen=400, n_fake=80, n_fac=40):
    n = n_gen + n_fake + n_fac
    fake = np.r_[np.zeros(n_gen, bool), np.ones(n_fake, bool), np.zeros(n_fac, bool)]
    fac = np.r_[np.zeros(n_gen + n_fake, bool), np.ones(n_fac, bool)]
    t0 = pd.Timestamp("2023-07-01")
    sub = t0 + pd.to_timedelta(rng.uniform(0, 30, n), unit="D")
    rep = pd.DataFrame({
        "report_id": [f"R{i:05d}" for i in range(n)],
        "submitted_at": sub.floor("s"),
        "stream": np.where(fac, "facility", "citizen"),
        "reporter_type": np.where(fac, "patient_staff_assisted", "citizen_self_case"),
        "account_id": [f"U{i:05d}" for i in range(n)],
    })
    for s in SYMPTOMS:
        p = np.where(fake, 0.5, PREV[s])
        rep[s] = rng.random(n) < p
    allyes = fake & (rng.random(n) < 0.25)
    for s in SYMPTOMS:
        rep.loc[allyes, s] = True
    for w in WARNING_SIGNS:
        rep[w] = rng.random(n) < np.where(fake, 0.15, 0.03)
    rep["age"] = rng.integers(5, 70, n).astype(float)
    rep["sex"] = np.where(rng.random(n) < 0.5, "M", "F")
    rep["pregnant"] = np.where(rep["sex"] == "F", "no", "not_applicable")
    rep["temp_max_c"] = np.where(rng.random(n) < 0.4, np.round(rng.normal(38.8, 0.5, n), 1), np.nan)
    rep["illness_day"] = rng.integers(1, 6, n)
    rep["onset_date"] = (rep["submitted_at"].dt.normalize()
                         - pd.to_timedelta(rep["illness_day"] - 1, unit="D")).dt.strftime("%Y-%m-%d")
    src = np.where(fac, "address_geocode", np.where(rng.random(n) < 0.6, "gps", "map_pick"))
    typical = pd.Series(src).map({"gps": 25, "map_pick": 90, "address_geocode": 180}).to_numpy()
    acc = np.round(np.abs(rng.normal(typical, typical * 0.3)))
    acc = np.where(fake, rng.integers(5, 120, n), acc)
    rep["location_source"] = src
    rep["location_accuracy_m"] = acc.astype(int)
    rep["lat"] = np.round(23.7 + rng.normal(0, 0.02, n), 6)
    rep["lon"] = np.round(90.4 + rng.normal(0, 0.02, n), 6)
    with_diary = (~fake) & (~fac) & (rng.random(n) < 0.9)
    diary = pd.DataFrame({"report_id": rep.loc[with_diary, "report_id"],
                          "diary_day": 1,
                          "submitted_at": rep.loc[with_diary, "submitted_at"] + pd.Timedelta(days=1)})
    return rep, diary, fake


def test_individual_signals():
    rng = np.random.default_rng(1)
    rep, diary, fake = _reports(rng, n_gen=30, n_fake=0, n_fac=2)
    i = rep.index
    rep.loc[i[0], ["sex", "pregnant"]] = ["M", "yes"]
    rep.loc[i[1], ["sex", "pregnant", "age"]] = ["F", "yes", 62.0]
    rep.loc[i[2], "temp_max_c"] = 43.5
    rep.loc[i[3], SYMPTOMS] = True
    rep.loc[i[4], SYMPTOMS] = False
    rep.loc[i[4], cf.DENGUE_TYPICAL + cf.RESPIRATORY] = True
    rep.loc[i[5], ["location_source", "location_accuracy_m"]] = ["gps", 110]
    rep.loc[i[6], ["location_source", "location_accuracy_m"]] = ["map_pick", 8]
    rep.loc[i[7], ["lat", "lon"]] = [23.7, 90.4]
    dup = rep.loc[[i[8]]].copy()
    dup["report_id"] = "RDUP"
    dup["submitted_at"] = dup["submitted_at"] + pd.Timedelta(hours=2)
    rep = pd.concat([rep, dup], ignore_index=True)
    diary = diary[diary["report_id"] != rep.loc[9, "report_id"]]
    rep.loc[9, "submitted_at"] = pd.Timestamp("2023-06-20")
    rep.loc[9, "onset_date"] = "2023-06-20"
    rep.loc[9, "illness_day"] = 1
    fac = rep.index[rep["stream"] == "facility"][0]
    rep.loc[fac, "temp_max_c"] = 44.0

    f = cf.content_features(rep, diary=diary)
    assert list(f.index) == list(rep.index)
    assert set(cf.FEATURES) <= set(f.columns)
    assert f.loc[0, "pregnant_implausible"] == 1 and f.loc[0, "value_violations"] >= 1
    assert f.loc[1, "pregnant_implausible"] == 1
    assert f.loc[2, "temp_out_of_range"] == 1
    assert f.loc[3, "all_symptoms"] == 1 and f.loc[3, "symptom_share"] == 1
    assert f.loc[4, "dengue_and_respiratory_maxed"] == 1 and f.loc[4, "all_symptoms"] == 0
    assert f.loc[5, "accuracy_implausible"] == 1 and f.loc[6, "accuracy_implausible"] == 1
    assert f.loc[7, "coarse_coordinates"] == 1
    assert f.loc[8, "exact_duplicate"] == 1 and f.loc[len(rep) - 1, "exact_duplicate"] == 1
    assert f.loc[8, "near_duplicates"] >= 1
    assert f.loc[9, "no_diary"] == 1
    assert (f.loc[fac, cf.FEATURES] == 0).all()
    assert f.loc[3, "symptom_atypicality"] > f.loc[10:20, "symptom_atypicality"].median()
    assert cf.rule_flag(f)[[0, 2, 3, 5, 9]].all() and not cf.rule_flag(f)[fac]
    assert (cf.content_features(rep)["no_diary"] == 0).all()


def test_near_duplicates_need_same_account_and_window():
    rng = np.random.default_rng(2)
    rep, _, _ = _reports(rng, n_gen=4, n_fake=0, n_fac=0)
    rep[SYMPTOMS + WARNING_SIGNS] = False
    rep.loc[:, "CEFALEIA"] = True
    rep["account_id"] = ["A", "A", "A", "B"]
    rep["submitted_at"] = pd.to_datetime(["2023-07-01", "2023-07-03", "2023-08-30", "2023-07-02"])
    rep.loc[1, "MIALGIA"] = True
    f = cf.content_features(rep, dup_window_days=7, dup_max_diff=2)
    assert f["near_duplicates"].tolist() == [1, 1, 0, 0]
    assert f["exact_duplicate"].sum() == 0


def test_fit_score_evaluate_out_of_sample():
    rng = np.random.default_rng(3)
    rep, diary, fake = _reports(rng)
    f = cf.content_features(rep, diary=diary)
    model = cf.fit_scorer(f, fake)
    assert set(model["coef_per_unit"].index) == set(cf.FEATURES)
    rep2, diary2, fake2 = _reports(np.random.default_rng(4))
    f2 = cf.content_features(rep2, diary=diary2, prevalence=model["prevalence"])
    p = cf.score(model, f2)
    assert p.shape == (len(rep2),) and np.all((p >= 0) & (p <= 1))
    assert np.all(p[~f2["citizen_case"].to_numpy()] == 0)
    res = cf.evaluate(p, fake2, mask=f2["citizen_case"])
    assert res["roc_auc"] > 0.9
    assert abs(res["mean_score"] - res["fake_share"]) < 0.08
    tab = res["by_threshold"]
    assert list(tab.columns) == ["threshold", "flagged", "precision", "recall", "false_flag_rate"]
    assert tab.loc[tab["threshold"] == 0.5, "precision"].iloc[0] > 0.7
    g = cf.content_features(rep, prevalence=model["prevalence"])
    m2 = cf.fit_scorer(g, fake)
    g2 = cf.content_features(rep2, prevalence=model["prevalence"])
    assert cf.evaluate(cf.score(m2, g2), fake2, mask=g2["citizen_case"])["roc_auc"] > 0.75


def test_fit_needs_both_classes():
    rng = np.random.default_rng(5)
    rep, _, fake = _reports(rng, n_gen=20, n_fake=0, n_fac=0)
    f = cf.content_features(rep)
    try:
        cf.fit_scorer(f, fake)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_blocked_duplicates_match_brute_force_and_skip_unknown_times():
    rng = np.random.default_rng(6)
    n = 1300
    rep = pd.DataFrame({"report_id": [f"R{i}" for i in range(n)], "stream": "citizen",
                        "reporter_type": "citizen_self_case", "account_id": np.where(rng.random(n) < 0.9, "A", "B"),
                        "submitted_at": pd.Timestamp("2023-07-01") + pd.to_timedelta(rng.uniform(0, 200, n), unit="D")})
    for s in SYMPTOMS + WARNING_SIGNS:
        rep[s] = rng.random(n) < 0.1
    rep.loc[[0, 1], "submitted_at"] = pd.NaT
    rep.loc[[0, 1], "account_id"] = "A"
    f = cf.content_features(rep)
    F = rep[SYMPTOMS + WARNING_SIGNS].to_numpy(float)
    t = rep["submitted_at"].to_numpy("datetime64[s]").astype("float64") / 86400.0
    t[:2] = np.nan
    same = rep["account_id"].to_numpy()[:, None] == rep["account_id"].to_numpy()[None, :]
    ham = F @ (1 - F).T + (1 - F) @ F.T
    close = (np.abs(t[:, None] - t[None, :]) <= 7) & same
    np.fill_diagonal(close, False)
    assert np.array_equal(f["near_duplicates"].to_numpy(), ((ham <= 2) & close).sum(1))
    assert f.loc[[0, 1], "near_duplicates"].sum() == 0


def test_string_and_tz_aware_times_and_unknown_labels():
    rng = np.random.default_rng(7)
    rep, diary, fake = _reports(rng, n_gen=60, n_fake=20, n_fac=5)
    base = cf.content_features(rep, diary=diary)
    as_str = rep.assign(submitted_at=rep["submitted_at"].astype(str))
    tz = rep.assign(submitted_at=rep["submitted_at"].dt.tz_localize("Asia/Dhaka"))
    dtz = diary.assign(submitted_at=diary["submitted_at"].dt.tz_localize("Asia/Dhaka"))
    pd.testing.assert_frame_equal(cf.content_features(as_str, diary=diary), base)
    pd.testing.assert_frame_equal(cf.content_features(tz, diary=dtz), base)
    lab = pd.Series(fake.astype(float))
    lab[: 30] = np.nan
    m = cf.fit_scorer(base, lab)
    known = base["citizen_case"].to_numpy() & lab.notna().to_numpy()
    assert m["train_fake_share"] == fake[known].mean()
    res = cf.evaluate(cf.score(m, base), lab, mask=base["citizen_case"])
    assert res["n"] == known.sum() and res["fake_share"] == fake[known].mean()
