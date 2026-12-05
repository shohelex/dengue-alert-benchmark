import numpy as np
import pandas as pd

AGE_GROUPS = ["0-4", "5-14", "15-29", "30-44", "45-59", "60+"]
AGE_BOUNDS = {"0-4": (0, 4), "5-14": (5, 14), "15-29": (15, 29), "30-44": (30, 44), "45-59": (45, 59)}
SEVERITY = np.array(["none", "warning_signs", "severe"])


def draw_age(groups, rng):
    age = np.empty(groups.size, dtype=np.int16)
    for g, (lo, hi) in AGE_BOUNDS.items():
        sel = groups == g
        age[sel] = rng.integers(lo, hi + 1, size=sel.sum())
    sel = groups == "60+"
    age[sel] = np.minimum(60 + rng.exponential(9.0, size=sel.sum()).astype(int), 98)
    return age


def draw_categorical(prob_dict, size, rng):
    keys = list(prob_dict)
    p = np.array([prob_dict[k] for k in keys], dtype=float)
    return np.array(keys, dtype=object)[rng.choice(len(keys), size=size, p=p / p.sum())]


def illness_day(mean, size, rng, max_day=7):
    return np.clip(1 + rng.poisson(max(mean - 1, 0.01), size=size), 1, max_day)


def test_positive(is_dengue, day, params, rng):
    rdt = params("care_and_testing.test_sensitivity_profile") == "rdt_kikuti2019"
    ns1 = params("care_and_testing.ns1_sensitivity_rdt_kikuti2019" if rdt
                 else "care_and_testing.ns1_sensitivity_by_illness_day")
    igm = params("care_and_testing.igm_sensitivity_rdt_kikuti2019" if rdt
                 else "care_and_testing.igm_sensitivity_by_illness_day")
    d = np.clip(day, 1, 7)
    use_ns1 = d <= 4
    combo = rng.random(d.size) < params("care_and_testing.p_combo_test")
    test_type = np.where(combo, "NS1+IgM", np.where(use_ns1, "NS1", "IgM"))
    sens_ns1 = np.array([ns1[int(x)] for x in d])
    sens_igm = np.array([igm[int(x)] for x in d])
    spec_ns1 = params("care_and_testing.ns1_specificity")
    spec_igm = params("care_and_testing.igm_specificity")
    p_ns1 = np.where(is_dengue, sens_ns1, 1 - spec_ns1)
    p_igm = np.where(is_dengue, sens_igm, 1 - spec_igm)
    pos_ns1 = rng.random(d.size) < p_ns1
    pos_igm = rng.random(d.size) < p_igm
    positive = np.where(combo, pos_ns1 | pos_igm, np.where(use_ns1, pos_ns1, pos_igm))
    return test_type, positive


def dengue_patients(out, geo, model, dates, params, year_factor, rng):
    p_sym = params("transmission.symptomatic_fraction")
    loc = rng.binomial(out["new_local"].astype(np.int64), p_sym)
    imp = rng.binomial(out["new_imp"].astype(np.int64), p_sym)
    cell_l, day_l = np.nonzero(loc)
    cell_i, day_i = np.nonzero(imp)
    cell = np.concatenate([np.repeat(cell_l, loc[cell_l, day_l]), np.repeat(cell_i, imp[cell_i, day_i])])
    inf_day = np.concatenate([np.repeat(day_l, loc[cell_l, day_l]), np.repeat(day_i, imp[cell_i, day_i])])
    imported = np.concatenate([np.zeros(loc.sum(), bool), np.ones(imp.sum(), bool)])
    n = cell.size
    p = {"cell": cell, "inf_day": inf_day, "imported": imported}

    p["age_group"] = draw_categorical(params("clinical.case_age_distribution"), n, rng)
    p["age"] = draw_age(p["age_group"], rng)
    p["sex"] = np.where(rng.random(n) < params("clinical.male_share_dengue_cases"), "M", "F")
    sev = params("clinical.severity_given_symptomatic_dengue")
    mult = params("clinical.severity_age_multiplier")
    m = np.array([mult[g] for g in p["age_group"]])
    u = rng.random(n)
    p_sev, p_ws = np.clip(sev["severe"] * m, 0, 0.5), sev["warning_signs"]
    p["severity"] = np.where(u < p_sev, "severe", np.where(u < p_sev + p_ws, "warning_signs", "none"))

    inc = rng.lognormal(np.log(params("transmission.intrinsic_incubation_mean_days")), 0.25, n)
    p["onset_day"] = inf_day + np.round(inc).astype(int)
    dv = params("clinical.defervescence_day_probs")
    p["deferv_day"] = draw_categorical(dv, n, rng).astype(int)

    care = params("care_and_testing.p_seek_care_dengue") * year_factor
    care_boost = np.where(p["severity"] == "none", 1.0, 1.25)
    p["seeks_care"] = rng.random(n) < np.clip(care * care_boost, 0, 0.98)
    p["test_day"] = illness_day(params("care_and_testing.test_day_mean_dengue"), n, rng)
    p["tested"] = p["seeks_care"] & (rng.random(n) < params("care_and_testing.p_tested_given_care_dengue"))
    p["test_type"], pos = test_positive(np.ones(n, bool), p["test_day"], params, rng)
    p["test_positive"] = p["tested"] & pos
    p_admit = params("care_and_testing.p_admit")
    pa = np.select([p["severity"] == "severe", p["severity"] == "warning_signs"],
                   [p_admit["severe"], p_admit["warning_signs"]], p_admit["no_warning_signs"])
    eligible = p["test_positive"] | (p["seeks_care"] & (p["severity"] == "severe"))
    p["admitted"] = eligible & (rng.random(n) < pa)
    adm_lag = np.where(p["severity"] == "none", p["test_day"], np.maximum(p["deferv_day"] - 1, p["test_day"]))
    p["admit_day"] = p["onset_day"] + adm_lag - 1 + rng.integers(0, 2, n)
    p["dghs_reported"] = p["admitted"] & (rng.random(n) < params("care_and_testing.p_dghs_reports_admission"))
    p["died"] = p["admitted"] & (p["severity"] == "severe") & (
        rng.random(n) < params("care_and_testing.cfr_admitted_severe"))
    p["death_day"] = p["admit_day"] + rng.integers(1, 8, n)
    return pd.DataFrame(p)


def official_counts(pat, geo, dates, params, rng):
    delay = params("care_and_testing.dghs_report_delay_days_max")
    rep = pat[pat["dghs_reported"]]
    day = rep["admit_day"].to_numpy() + rng.integers(0, delay + 1, len(rep))
    city = geo.city_of_cell[rep["cell"].to_numpy()]
    d = pd.DataFrame({"city_key": city, "day": day, "admissions": 1})
    dead = pat[pat["died"] & pat["dghs_reported"]]
    dd = pd.DataFrame({"city_key": geo.city_of_cell[dead["cell"].to_numpy()],
                       "day": dead["death_day"].to_numpy(), "deaths": 1})
    T = len(dates)
    adm = d[(d["day"] >= 0) & (d["day"] < T)].groupby(["city_key", "day"])["admissions"].sum()
    dth = dd[(dd["day"] >= 0) & (dd["day"] < T)].groupby(["city_key", "day"])["deaths"].sum()
    idx = pd.MultiIndex.from_product([geo.city_keys, range(T)], names=["city_key", "day"])
    out = pd.DataFrame({"admissions_reported": adm.reindex(idx, fill_value=0),
                        "deaths_reported": dth.reindex(idx, fill_value=0)}).reset_index()
    out["date"] = np.asarray(dates)[out["day"].to_numpy()]
    return out.drop(columns="day")


def citizen_probability(geo, params):
    effort = np.exp(params("reporting.citizen_effort_ses_coefficient") * geo.ses)
    effort /= np.average(effort, weights=geo.pop)
    uptake = params("reporting.citizen_uptake") * effort
    p = np.clip(uptake * params("reporting.citizen_household_multiplier"), 0, 1)
    return p * params("reporting.citizen_report_given_ill"), uptake


def facility_participation_share(geo, fac, fac_choice):
    part = fac["participates"].to_numpy()
    return np.array([float((p * part[ids]).sum()) for ids, p in (fac_choice[i] for i in range(geo.n))])


def assign_facility(cells, fac_choice, rng):
    out = np.empty(cells.size, dtype=np.int64)
    for i in np.unique(cells):
        sel = np.where(cells == i)[0]
        ids, p = fac_choice[i]
        out[sel] = rng.choice(ids, size=sel.size, p=p)
    return out


def ofi_streams(geo, dates, params, part_share, p_cit, dengue_intensity, year_factor, rng):
    types = params("clinical.ofi_types")
    months = np.array([d.month for d in dates])
    names = list(types)
    season = np.ones((len(names), len(dates)))
    for k, name in enumerate(names):
        peak = types[name]["season_peak_months"]
        if peak:
            season[k] = np.where(np.isin(months, peak), 1.5, 0.75)
    share = np.array([types[nm]["share"] for nm in names])[:, None] * season
    daily_rate = params("clinical.ofi_incidence_per_person_year") / 365.0 * share.sum(axis=0) / share.sum(axis=0).mean()
    p_test = (params("care_and_testing.p_tested_given_care_ofi_base")
              + params("care_and_testing.p_tested_given_care_ofi_season_boost") * dengue_intensity)
    base = geo.pop[:, None] * daily_rate[None, :]
    lam_fac = (base * params("care_and_testing.p_seek_care_ofi") * year_factor * p_test
               * part_share[:, None] * params("reporting.patient_consent"))
    lam_cit = base * p_cit[:, None]
    frames = []
    for stream, lam in (("facility", lam_fac), ("citizen", lam_cit)):
        counts = rng.poisson(lam)
        cell, day = np.nonzero(counts)
        k = counts[cell, day]
        cell, day = np.repeat(cell, k), np.repeat(day, k)
        probs = share[:, day].T
        probs /= probs.sum(axis=1, keepdims=True)
        cum = probs.cumsum(axis=1)
        ti = (rng.random(cell.size)[:, None] > cum).sum(axis=1)
        frames.append(pd.DataFrame({"cell": cell, "contact_day": day,
                                    "condition": np.array(names, dtype=object)[np.minimum(ti, len(names) - 1)],
                                    "stream": stream}))
    ofi = pd.concat(frames, ignore_index=True)
    n = len(ofi)
    ofi["age_group"] = draw_categorical(params("clinical.ofi_age_distribution"), n, rng)
    ofi["age"] = draw_age(ofi["age_group"].to_numpy(), rng)
    ofi["sex"] = np.where(rng.random(n) < params("clinical.male_share_ofi"), "M", "F")
    lo = np.array([types[c]["fever_days"][0] for c in ofi["condition"]])
    hi = np.array([types[c]["fever_days"][1] for c in ofi["condition"]])
    ofi["fever_days"] = rng.integers(lo, hi + 1)
    ofi["contact_illness_day"] = np.where(ofi["stream"] == "facility",
                                          illness_day(3.0, n, rng), illness_day(2.2, n, rng))
    ofi["onset_day"] = ofi["contact_day"] - ofi["contact_illness_day"] + 1
    return ofi
