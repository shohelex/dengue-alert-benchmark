import h3
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit

from .geo import METRES_PER_DEG_LAT
from .people import assign_facility, draw_age, draw_categorical, test_positive

SYMPTOMS = ["CEFALEIA", "MIALGIA", "ARTRALGIA", "DOR_RETRO", "EXANTEMA", "NAUSEA", "VOMITO",
            "ANOREXIA", "DIARREIA", "SANGRAMENTO", "DOR_ABDOM", "LETARGIA", "DOR_COSTAS",
            "CONJUNTVIT", "PETEQUIA_N", "TOSSE", "CORIZA"]
WARNING_SIGNS = ["DOR_ABDOM_INTENSA", "VOMITO_PERSIST", "SANGRAMENTO_MUCOSA", "LETARGIA_INTENSA"]
WS_PROB = {"severe": [0.60, 0.45, 0.35, 0.70], "warning_signs": [0.40, 0.30, 0.20, 0.50],
           "none": [0.03, 0.02, 0.005, 0.05]}
BREEDING_TYPES = {"water_storage_container": 0.28, "construction_site": 0.16, "rooftop_tub_or_garden": 0.14,
                  "discarded_tyre": 0.12, "blocked_drain": 0.12, "plastic_waste": 0.10, "flower_vase_or_tray": 0.08}


def hex_ids(prefix, keys):
    keys = np.asarray(keys, dtype=np.uint64)
    mixed = (keys * np.uint64(0x9E3779B97F4A7C15)) ^ (keys >> np.uint64(29))
    mixed = mixed & np.uint64((1 << 44) - 1)
    return np.array([f"{prefix}{int(x):011x}" for x in mixed], dtype=object)


def smartphone_probability(ses, female, share, ses_log_or, female_log_or):
    x = ses_log_or * np.asarray(ses, float) + female_log_or * np.asarray(female, float)
    if not np.any(x):
        return np.full(x.shape, float(share))
    a = brentq(lambda a: expit(a + x).mean() - share, -40.0, 40.0)
    return expit(a + x)


def jitter(lat, lon, metres, rng):
    metres = np.broadcast_to(np.asarray(metres, dtype=float), np.shape(lat))
    dlat = rng.standard_normal(np.shape(lat)) * metres / METRES_PER_DEG_LAT
    dlon = rng.standard_normal(np.shape(lat)) * metres / (METRES_PER_DEG_LAT * np.cos(np.radians(lat)))
    return lat + dlat, lon + dlon


def draw_symptoms(condition, age_group, ill_day, params, rng):
    prev = params("clinical.symptom_prevalence")
    ofi_mult = params("clinical.ofi_symptom_multipliers")
    age_mult = params("clinical.dengue_age_symptom_multiplier")
    rash_late = params("clinical.rash_late_multiplier")
    n = len(condition)
    is_d = condition == "dengue"
    z = rng.standard_normal(n)
    out = {}
    for s in SYMPTOMS:
        p = np.where(is_d, prev[s]["dengue"], prev[s]["ofi"]).astype(float)
        for typ, mults in ofi_mult.items():
            if s in mults:
                p = np.where(condition == typ, p * mults[s], p)
        if s in age_mult:
            m = pd.Series(age_group).map(age_mult[s]).fillna(1.0).to_numpy()
            p = np.where(is_d, p * m, p)
        if s == "EXANTEMA":
            p = np.where(is_d & (ill_day >= 4), p * rash_late, p)
        p = np.clip(p, 0.002, 0.97)
        logit = np.log(p / (1 - p)) + 0.5 * z
        out[s] = rng.random(n) < 1 / (1 + np.exp(-logit))
    return out


def self_report_noise(flags, selfrep, params, rng):
    fp, fn = params("reporting.self_report_false_positive"), params("reporting.self_report_false_negative")
    miss = params("reporting.self_report_rash_bleeding_miss")
    for s, v in flags.items():
        f_n = miss if s in ("EXANTEMA", "SANGRAMENTO", "PETEQUIA_N") else fn
        u = rng.random(v.size)
        flip = selfrep & np.where(v, u < f_n, u < fp)
        flags[s] = v ^ flip
    return flags


def warning_signs(severity, ill_day, deferv, rng):
    out = {}
    in_win = (ill_day >= deferv - 1) & (ill_day <= deferv + 1)
    for k, name in enumerate(WARNING_SIGNS):
        base = pd.Series(severity).map({s: v[k] for s, v in WS_PROB.items()}).to_numpy()
        p = np.where(in_win | (severity == "none"), base, base * 0.25)
        out[name] = rng.random(severity.size) < p
    return out


def eid_travel_boost(dates_of_contact, eid_dates):
    eid = pd.to_datetime(pd.Series(eid_dates)).to_numpy()
    d = pd.to_datetime(dates_of_contact).to_numpy()
    diff = (d[:, None] - eid[None, :]).astype("timedelta64[D]").astype(int)
    return ((diff >= 0) & (diff <= 14)).any(axis=1)


class StreamBuilder:
    def __init__(self, geo, fac, fac_choice, dates, params, cities_cfg, year, group, rng):
        self.geo, self.fac, self.fac_choice = geo, fac, fac_choice
        self.dates = pd.DatetimeIndex(dates)
        self.params, self.cities_cfg = params, cities_cfg
        self.year, self.group, self.rng = year, group, rng
        self.res = params("geography.h3_resolution")
        dest = cities_cfg["travel_destinations"]
        self.dest_names = np.array(list(dest), dtype=object)
        self.dest_p = np.array(list(dest.values()), dtype=float)
        self.dest_p /= self.dest_p.sum()

    def date_of(self, day):
        day = np.asarray(day)
        start = self.dates[0]
        return (start + pd.to_timedelta(day, unit="D")).normalize()

    def contacts(self, pat, ofi, phi, p_cit):
        rng, P = self.rng, self.params
        T = len(self.dates)
        tested = pat.index[pat["tested"].to_numpy()]
        fidx = assign_facility(pat.loc[tested, "cell"].to_numpy(), self.fac_choice, rng)
        keep = self.fac["participates"].to_numpy()[fidx] & (rng.random(tested.size) < P("reporting.patient_consent"))
        dfac = pat.loc[tested[keep]].copy()
        dfac["facility_idx"] = fidx[keep]
        dfac["stream"] = "facility"
        dfac["contact_illness_day"] = dfac["test_day"]
        cit = rng.random(len(pat)) < p_cit[pat["cell"].to_numpy()]
        dcit = pat.loc[cit].copy()
        dcit["facility_idx"] = -1
        dcit["stream"] = "citizen"
        dcit["contact_illness_day"] = np.clip(1 + rng.poisson(1.2, len(dcit)), 1, 7)
        d = pd.concat([dfac, dcit])
        d["person_key"] = d.index.to_numpy()
        d["condition"] = "dengue"
        d["contact_day"] = d["onset_day"] + d["contact_illness_day"] - 1
        d["fever_days"] = d["deferv_day"] - 1
        d["test_positive_obs"] = np.where(d["stream"] == "facility", d["test_positive"], False)

        o = ofi.copy()
        o["person_key"] = -(np.arange(len(o)) + 1)
        o["severity"] = "none"
        o["imported"] = False
        o["inf_day"] = -1
        o["deferv_day"] = o["fever_days"] + 1
        o["contact_illness_day"] = o["contact_illness_day"]
        part = self.fac["participates"].to_numpy()
        fsel = (o["stream"] == "facility").to_numpy()
        fid = np.full(len(o), -1)
        cells = o.loc[fsel, "cell"].to_numpy()
        out = np.empty(cells.size, dtype=np.int64)
        for i in np.unique(cells):
            sel = np.where(cells == i)[0]
            ids, p = self.fac_choice[i]
            w = p * part[ids]
            out[sel] = rng.choice(ids, size=sel.size, p=w / w.sum()) if w.sum() > 0 else -1
        fid[fsel] = out
        o["facility_idx"] = fid
        o = o[(o["stream"] == "citizen") | (o["facility_idx"] >= 0)].copy()
        o["test_type"], pos = test_positive(np.zeros(len(o), bool), o["contact_illness_day"].to_numpy(), P, rng)
        o["test_positive_obs"] = np.where(o["stream"] == "facility", pos, False)
        o["tested"] = o["stream"] == "facility"
        o["admitted"] = (o["stream"] == "facility") & (rng.random(len(o)) < 0.04)
        o["test_day"] = o["contact_illness_day"]
        cols = ["person_key", "condition", "stream", "cell", "contact_day", "contact_illness_day", "onset_day",
                "age_group", "age", "sex", "severity", "deferv_day", "fever_days", "imported", "inf_day",
                "facility_idx", "tested", "test_type", "test_positive_obs", "admitted", "test_day"]
        c = pd.concat([d[cols], o[cols]], ignore_index=True)
        c = c[(c["contact_day"] >= 0) & (c["contact_day"] < T)].reset_index(drop=True)
        self._phi = phi
        return c

    def locate(self, c):
        rng, P, geo = self.rng, self.params, self.geo
        n = len(c)
        home_cell = c["cell"].to_numpy()
        age = c["age"].to_numpy()
        commuter_p = np.select([(age >= 15) & (age <= 64), (age >= 5) & (age <= 14)],
                               [P("geography.commuter_share_adult"), P("geography.commuter_share_child")], 0.1)
        commuter = rng.random(n) < commuter_p
        day_cell = np.where(commuter, geo.sample_day_cells(home_cell, rng), home_cell)
        inf_cell = np.full(n, -1)
        site = np.full(n, "none", dtype=object)
        is_local = (c["condition"] == "dengue").to_numpy() & ~c["imported"].to_numpy()
        M = geo.exposure_matrix(P)
        idx = np.where(is_local)[0]
        pairs = pd.DataFrame({"i": home_cell[idx], "t": c["inf_day"].to_numpy()[idx], "r": idx})
        for (i, t), grp in pairs.groupby(["i", "t"]):
            lo, hi = M.indptr[i], M.indptr[i + 1]
            cols = M.indices[lo:hi]
            w = M.data[lo:hi] * self._phi[cols, t]
            pick = rng.choice(cols, size=len(grp), p=w / w.sum()) if w.sum() > 0 else np.full(len(grp), i)
            inf_cell[grp["r"].to_numpy()] = pick
        site[is_local] = np.where(inf_cell[is_local] == home_cell[is_local], "home", "day_location")
        moved = is_local & (inf_cell != home_cell)
        day_cell = np.where(moved, inf_cell, day_cell)
        commuter = commuter | moved
        site[c["imported"].to_numpy()] = "travel"
        hlat, hlon = geo.sample_points(home_cell, rng)
        dlat, dlon = geo.sample_points(day_cell, rng)
        dlat, dlon = np.where(commuter, dlat, hlat), np.where(commuter, dlon, hlon)
        ilat = np.where(site == "home", hlat, np.where(site == "day_location", dlat, np.nan))
        ilon = np.where(site == "home", hlon, np.where(site == "day_location", dlon, np.nan))
        c["home_lat"], c["home_lon"], c["day_lat"], c["day_lon"] = hlat, hlon, dlat, dlon
        c["inf_site"], c["inf_lat"], c["inf_lon"] = site, ilat, ilon
        c["commuter"] = commuter
        return c

    def case_reports(self, c, p_uptake):
        rng, P, geo = self.rng, self.params, self.geo
        n = len(c)
        stream = c["stream"].to_numpy()
        fac_rec = stream == "facility"
        p_smart = smartphone_probability(geo.ses[c["cell"].to_numpy()], c["sex"].to_numpy() == "F",
                                         P("reporting.smartphone_share_patients"),
                                         P("reporting.smartphone_ses_log_odds_ratio"),
                                         P("reporting.smartphone_female_log_odds_ratio"))
        smart = rng.random(n) < p_smart
        complete = rng.random(n) < P("reporting.patient_self_completion")
        reporter = np.where(fac_rec, np.where(smart & complete, "patient_self", "patient_staff_assisted"),
                            np.where((c["age"].to_numpy() < 15) | (rng.random(n) < 0.35),
                                     "citizen_household_case", "citizen_self_case"))
        contact_date = self.date_of(c["contact_day"].to_numpy())
        staff_delay = np.round(rng.exponential(P("reporting.staff_entry_delay_days")["mean"], n)).astype(int)
        self_delay = rng.integers(1, 4, n)
        cit_delay = np.round(rng.exponential(0.4, n)).astype(int)
        delay = np.where(reporter == "patient_staff_assisted", staff_delay,
                         np.where(reporter == "patient_self", self_delay, cit_delay))
        hour = np.where(np.char.startswith(reporter.astype(str), "patient_staff"),
                        rng.uniform(9, 21, n), np.clip(rng.normal(17.5, 4.0, n), 6.5, 23.9))
        submitted = contact_date + pd.to_timedelta(delay, unit="D") + pd.to_timedelta(hour * 3600, unit="s")
        submitted = pd.DatetimeIndex(submitted).floor("s")

        group = np.where(np.char.startswith(reporter.astype(str), "patient"), "patient", "citizen_case")
        choice = P("reporting.reported_location_choice")
        loc_type = np.empty(n, dtype=object)
        for g in ("patient", "citizen_case"):
            sel = group == g
            loc_type[sel] = draw_categorical(choice[g], sel.sum(), rng)
        loc_type[reporter == "patient_staff_assisted"] = "home"
        site = c["inf_site"].to_numpy()
        hlat, hlon = c["home_lat"].to_numpy(), c["home_lon"].to_numpy()
        dlat, dlon = c["day_lat"].to_numpy(), c["day_lon"].to_numpy()
        recall_ok = rng.random(n) < P("reporting.infection_site_recall_accuracy")
        guess_day = rng.random(n) < 0.5
        s_lat = np.where((site == "home") | (site == "day_location"),
                         np.where(recall_ok, c["inf_lat"].to_numpy(), np.where(guess_day, dlat, hlat)),
                         np.where(guess_day, dlat, hlat))
        s_lon = np.where((site == "home") | (site == "day_location"),
                         np.where(recall_ok, c["inf_lon"].to_numpy(), np.where(guess_day, dlon, hlon)),
                         np.where(guess_day, dlon, hlon))
        lat = np.select([loc_type == "home", loc_type == "workplace_school"], [hlat, dlat], s_lat)
        lon = np.select([loc_type == "home", loc_type == "workplace_school"], [hlon, dlon], s_lon)
        noise = P("reporting.gps_noise_m")
        src = np.where(reporter == "patient_staff_assisted", "address_geocode",
                       np.where(rng.random(n) < 0.6, "gps", "map_pick"))
        sd = pd.Series(src).map(noise).to_numpy()
        lat, lon = jitter(lat, lon, sd, rng)
        acc = np.round(np.abs(rng.normal(sd, sd * 0.3))).astype(int)

        cond = c["condition"].to_numpy()
        ill = c["contact_illness_day"].to_numpy()
        sev = c["severity"].to_numpy()
        sym = draw_symptoms(cond, c["age_group"].to_numpy(), ill, P, rng)
        selfrep = reporter != "patient_staff_assisted"
        sym = self_report_noise(sym, selfrep, P, rng)
        ws = warning_signs(sev, ill, c["deferv_day"].to_numpy(), rng)
        thermo = (~selfrep) | (rng.random(n) < P("reporting.thermometer_share"))
        tmean = np.where(cond == "dengue", P("clinical.fever_temp_mean_c")["dengue"], P("clinical.fever_temp_mean_c")["ofi"])
        febrile_now = ill < c["deferv_day"].to_numpy()
        temp = np.where(febrile_now, rng.normal(tmean, 0.5), rng.normal(37.2, 0.4))
        temp = np.where(thermo, np.round(np.clip(temp, 36.0, 41.0), 1), np.nan)
        reported_fever = np.where(selfrep & (rng.random(n) < 0.02), False, True)

        sex = c["sex"].to_numpy()
        age = c["age"].to_numpy()
        preg_ok = (sex == "F") & (age >= 15) & (age <= 49)
        pregnant = preg_ok & (rng.random(n) < P("clinical.pregnancy_point_prevalence_women_15_49"))
        trimester = np.where(pregnant, rng.choice([1, 2, 3], n, p=[0.3, 0.35, 0.35]), 0)
        eid = eid_travel_boost(contact_date, self.cities_cfg["eid_dates"])
        p_travel = P("clinical.travel_14d_base") + P("clinical.travel_14d_eid_boost") * eid
        imported = c["imported"].to_numpy()
        travel = imported | (rng.random(n) < p_travel)
        dest = np.where(travel, self.dest_names[rng.choice(self.dest_names.size, n, p=self.dest_p)], "")
        travel_rep = np.where(selfrep & (rng.random(n) < 0.1), ~travel, travel)
        dest = np.where(travel_rep & (dest == ""), self.dest_names[rng.choice(self.dest_names.size, n, p=self.dest_p)], dest)
        dest = np.where(travel_rep, dest, "")

        test_status = np.where(fac_rec, np.where(c["test_positive_obs"].to_numpy(), "positive", "negative"), "")
        case_status = np.where(fac_rec, np.where(test_status == "positive", "confirmed", "discarded"), "suspected")
        prior_test = (~fac_rec) & c["tested"].to_numpy() & (c["test_day"].to_numpy() < ill)
        self_test = np.where(prior_test, np.where(rng.random(n) < 0.8, "positive", "negative"), "not_tested")
        self_test = np.where(fac_rec, "", self_test)
        test_date = np.where(fac_rec, (self.date_of(c["onset_day"].to_numpy() + c["test_day"].to_numpy() - 1)).strftime("%Y-%m-%d"), "")

        cell = c["cell"].to_numpy()
        fid = c["facility_idx"].to_numpy()
        fac_ids = np.where(fid >= 0, self.fac["facility_id"].to_numpy()[np.maximum(fid, 0)], "")
        staff_no = rng.integers(0, 4, n)
        acc_key = np.where(reporter == "patient_staff_assisted",
                           (np.maximum(fid, 0).astype(np.int64) * 7 + staff_no) + 10 ** 9,
                           np.where(reporter == "patient_self",
                                    rng.integers(10 ** 10, 10 ** 12, n),
                                    self._citizen_account_keys(cell, c["contact_day"].to_numpy(), p_uptake)))
        prefix = np.where(reporter == "patient_staff_assisted", "S", np.where(reporter == "patient_self", "P", "U"))
        account = np.array([p + h for p, h in zip(prefix, hex_ids("", acc_key))], dtype=object)
        created = self._account_created(reporter, acc_key, submitted, rng)
        device = hex_ids("D", acc_key * 31 + 7)

        reported_onset = self.date_of(c["onset_day"].to_numpy() + np.where(
            selfrep & (rng.random(n) < 0.2), rng.choice([-1, 1], n), 0))

        rep = pd.DataFrame({
            "submitted_at": submitted,
            "stream": stream,
            "reporter_type": reporter,
            "account_id": account,
            "account_created_at": created,
            "device_id": device,
            "facility_id": fac_ids,
            "city": geo.city_of_cell[cell],
            "lat": np.round(lat, 6), "lon": np.round(lon, 6),
            "location_type": loc_type,
            "location_source": src,
            "location_accuracy_m": acc,
            "onset_date": reported_onset.strftime("%Y-%m-%d"),
            "illness_day": ill,
            "case_status": case_status,
            "test_type": np.where(fac_rec, c["test_type"].to_numpy(), ""),
            "test_result": test_status,
            "test_date": test_date,
            "self_reported_test": self_test,
            "FEBRE": reported_fever,
            **sym, **ws,
            "temp_max_c": temp,
            "age": age,
            "age_group": c["age_group"].to_numpy(),
            "sex": sex,
            "pregnant": np.where(sex == "F", np.where(pregnant, "yes", "no"), "not_applicable"),
            "trimester": trimester,
            "travel_14d": travel_rep,
            "travel_destination": dest,
            "admitted": np.where(fac_rec, c["admitted"].to_numpy(), False),
            "breeding_site_type": "",
            "photo_attached": False,
        })
        truth = pd.DataFrame({
            "person_key": c["person_key"].to_numpy(),
            "is_fake": False, "sybil_campaign": "",
            "true_condition": cond, "true_severity": sev,
            "true_infection_date": np.where(cond == "dengue", self.date_of(np.maximum(c["inf_day"].to_numpy(), 0)).strftime("%Y-%m-%d"), ""),
            "true_infection_site": c["inf_site"].to_numpy(),
            "true_infection_lat": c["inf_lat"].to_numpy(), "true_infection_lon": c["inf_lon"].to_numpy(),
            "true_home_lat": c["home_lat"].to_numpy(), "true_home_lon": c["home_lon"].to_numpy(),
            "true_day_lat": c["day_lat"].to_numpy(), "true_day_lon": c["day_lon"].to_numpy(),
            "true_onset_date": self.date_of(c["onset_day"].to_numpy()).strftime("%Y-%m-%d"),
            "true_defervescence_day": np.where(cond == "dengue", c["deferv_day"].to_numpy(), 0),
            "true_fever_days": c["fever_days"].to_numpy(),
            "true_travel_14d": travel,
            "true_pregnant": pregnant,
            "referral_need": ((cond == "dengue") & ((sev != "none") | pregnant | (age < 1) | (age >= 65))),
            "true_larvae_present": False,
            "has_smartphone": smart,
        })
        diary_meta = pd.DataFrame({"cond": cond, "sev": sev, "ill": ill, "deferv": c["deferv_day"].to_numpy(),
                                   "fever_days": c["fever_days"].to_numpy(), "reporter": reporter,
                                   "thermo": thermo, "tmean": tmean, "submitted": submitted})
        return rep, truth, diary_meta

    def _citizen_account_keys(self, cell, day, p_uptake):
        n_acc = np.maximum(1, np.round(self.geo.pop * p_uptake)).astype(np.int64)
        F = self.enrol_cdf[np.clip(day, 0, len(self.enrol_cdf) - 1)]
        k = np.maximum(1, np.floor(n_acc[cell] * F)).astype(np.int64)
        idx = (self.rng.random(cell.size) * k).astype(np.int64)
        return (self.year * 10 ** 7 + cell.astype(np.int64)) * 10 ** 5 + idx

    def _account_created(self, reporter, keys, submitted, rng):
        n = reporter.size
        year_start = self.dates[0]
        T = len(self.enrol_cdf)
        created = np.empty(n, dtype="datetime64[s]")
        cit = np.char.startswith(reporter.astype(str), "citizen")
        if cit.any():
            idx = (keys[cit] % 10 ** 5).astype(np.int64)
            cell = ((keys[cit] // 10 ** 5) % 10 ** 7).astype(np.int64)
            n_acc = np.maximum(1, np.round(self.geo.pop[cell] * self.p_uptake[cell])).astype(np.int64)
            frac = (idx + 0.5) / n_acc
            day = np.searchsorted(self.enrol_cdf, frac, side="left")
            pre = day == 0
            day = np.clip(day, 0, T - 1)
            secs = ((keys[cit] * 2654435761) % 86400).astype(np.int64)
            base = (year_start + pd.to_timedelta(day, unit="D") + pd.to_timedelta(secs, unit="s")).to_numpy()
            prior = (year_start - pd.to_timedelta(((keys[cit] * 40503) % 700) + 1, unit="D")).to_numpy()
            created[cit] = np.where(pre, prior, base).astype("datetime64[s]")
        pat = reporter == "patient_self"
        created[pat] = (submitted[pat] - pd.to_timedelta(rng.uniform(0.5, 3, pat.sum()) * 86400, unit="s")).to_numpy()
        staff = reporter == "patient_staff_assisted"
        created[staff] = (pd.Timestamp("2018-01-01") + pd.to_timedelta((keys[staff] * 7919) % 500, unit="D")).to_numpy()
        sub = submitted.to_numpy().astype("datetime64[s]")
        created = np.minimum(created, sub - np.timedelta64(60, "s"))
        return pd.DatetimeIndex(created)

    def set_enrolment(self, dengue_intensity_group, p_uptake):
        cum = np.cumsum(dengue_intensity_group + 1e-9)
        self.enrol_cdf = 0.3 + 0.7 * cum / cum[-1]
        self.p_uptake = p_uptake

    def diary(self, rep_ids, meta):
        rng, P = self.rng, self.params
        n = len(meta)
        if n == 0:
            return pd.DataFrame()
        days = np.arange(1, 8)
        reporter = meta["reporter"].to_numpy()
        p1 = np.where(reporter == "patient_staff_assisted", P("reporting.diary_response_staff_assisted"),
                      P("reporting.diary_response_day1"))
        decay = P("reporting.diary_daily_decay")
        resp = np.zeros((n, 7), bool)
        alive = np.ones(n, bool)
        for k in range(7):
            r = alive & (rng.random(n) < p1 * (1 - decay) ** k)
            resp[:, k] = r
            alive = alive & (r | (rng.random(n) < 0.5))
        rows, cols = np.nonzero(resp)
        ill = meta["ill"].to_numpy()[rows] + days[cols]
        cond = meta["cond"].to_numpy()[rows]
        deferv = meta["deferv"].to_numpy()[rows]
        fever_days = meta["fever_days"].to_numpy()[rows]
        fever = np.where(cond == "dengue", ill < deferv, ill <= fever_days)
        thermo = meta["thermo"].to_numpy()[rows]
        tmean = meta["tmean"].to_numpy()[rows]
        temp = np.where(fever, rng.normal(tmean - 0.15 * (ill - 1).clip(0, 4), 0.45), rng.normal(36.9, 0.3))
        temp = np.where(thermo, np.round(np.clip(temp, 35.8, 41.0), 1), np.nan)
        ws = warning_signs(meta["sev"].to_numpy()[rows], ill, deferv, rng)
        submitted = pd.DatetimeIndex(meta["submitted"].to_numpy()[rows]).normalize()
        hour = np.clip(rng.normal(19.0, 2.5, rows.size), 6.0, 23.9)
        when = submitted + pd.to_timedelta(days[cols], unit="D") + pd.to_timedelta(hour * 3600, unit="s")
        better = (~fever) & ~np.any(np.stack(list(ws.values())), axis=0)
        return pd.DataFrame({
            "report_id": np.asarray(rep_ids)[rows],
            "diary_day": days[cols],
            "submitted_at": pd.DatetimeIndex(when).floor("s"),
            "illness_day": ill,
            "fever": fever,
            "temp_max_c": temp,
            **ws,
            "feeling_better": better,
        })

    def breeding_reports(self, mosq, p_uptake):
        rng, geo = self.rng, self.geo
        n_acc = np.maximum(1, np.round(geo.pop * p_uptake))
        rate = self.params("reporting.breeding_reports_per_citizen_per_week") / 7.0
        rel = mosq / max(mosq.mean(), 1e-12)
        lam = n_acc[:, None] * self.enrol_cdf[None, :] * rate * np.clip(rel, 0.05, 6.0)
        counts = rng.poisson(lam)
        cell, day = np.nonzero(counts)
        k = counts[cell, day]
        cell, day = np.repeat(cell, k), np.repeat(day, k)
        m = cell.size
        lat, lon = geo.sample_points(cell, rng)
        src = np.where(rng.random(m) < 0.7, "gps", "map_pick")
        sd = pd.Series(src).map(self.params("reporting.gps_noise_m")).to_numpy()
        lat, lon = jitter(lat, lon, sd, rng)
        hour = np.clip(rng.normal(12.0, 3.5, m), 6.0, 22.0)
        submitted = pd.DatetimeIndex(self.date_of(day) + pd.to_timedelta(hour * 3600, unit="s")).floor("s")
        keys = self._citizen_account_keys(cell, day, p_uptake)
        larvae = rng.random(m) < np.clip(0.15 + 0.35 * np.clip(rel[cell, day], 0, 2), 0, 0.9)
        rep = pd.DataFrame({
            "submitted_at": submitted, "stream": "citizen", "reporter_type": "citizen_breeding_site",
            "account_id": hex_ids("U", keys), "account_created_at": self._account_created(
                np.full(m, "citizen_breeding_site"), keys, submitted, rng),
            "device_id": hex_ids("D", keys * 31 + 7), "facility_id": "",
            "city": geo.city_of_cell[cell], "lat": np.round(lat, 6), "lon": np.round(lon, 6),
            "location_type": "breeding_site", "location_source": src,
            "location_accuracy_m": np.round(np.abs(rng.normal(sd, sd * 0.3))).astype(int),
            "breeding_site_type": draw_categorical(BREEDING_TYPES, m, rng),
            "photo_attached": rng.random(m) < 0.7,
        })
        truth = pd.DataFrame({"person_key": 0, "is_fake": False, "sybil_campaign": "",
                              "true_condition": "none", "true_larvae_present": larvae})
        return rep, truth

    def fake_reports(self, n_genuine_by_city, dengue_intensity_city, p_uptake):
        rng, P, geo = self.rng, self.params, self.geo
        reps, truths = [], []
        share = P("adversary.spam_share_of_citizen_reports")
        T = len(self.dates)
        for city, n_gen in n_genuine_by_city.items():
            cells = np.where(geo.city_of_cell == city)[0]
            if cells.size == 0:
                continue
            m = rng.poisson(share / (1 - share) * n_gen)
            w_day = 0.5 / T + 0.5 * dengue_intensity_city[city] / (dengue_intensity_city[city].sum() + 1e-12)
            day = rng.choice(T, size=m, p=w_day / w_day.sum())
            cell = rng.choice(cells, size=m, p=geo.pop[cells] / geo.pop[cells].sum())
            throwaway = rng.random(m) < 0.5
            keys = np.where(throwaway, rng.integers(10 ** 12, 10 ** 13, m),
                            self._citizen_account_keys(cell, day, p_uptake))
            r, t = self._fake_rows(cell, day, keys, throwaway, "", rng)
            reps.append(r)
            truths.append(t)
            for k in range(rng.poisson(P("adversary.sybil_campaigns_per_city_year"))):
                lo_n, hi_n = P("adversary.sybil_accounts")
                n_acc = rng.integers(lo_n, hi_n + 1)
                d0 = int(rng.integers(min(150, T - 1), max(151, min(320, T))))
                dur = int(rng.integers(P("adversary.sybil_duration_days")[0], P("adversary.sybil_duration_days")[1] + 1))
                center = rng.choice(cells, p=geo.pop[cells] / geo.pop[cells].sum())
                n_rep = n_acc + rng.binomial(n_acc, 0.3)
                acc = rng.integers(0, n_acc, n_rep)
                day = np.clip(d0 + rng.integers(0, dur, n_rep), 0, T - 1)
                camp = f"SYB-{self.year}-{city[:3].upper()}-{k + 1}"
                keys = 10 ** 13 + (abs(hash_str(camp)) % 10 ** 6) * 1000 + acc
                r, t = self._fake_rows(np.full(n_rep, center), day, keys, np.ones(n_rep, bool), camp, rng,
                                       radius=P("adversary.sybil_radius_m"), n_devices=int(rng.integers(1, 4)))
                reps.append(r)
                truths.append(t)
        if not reps:
            return pd.DataFrame(), pd.DataFrame()
        return pd.concat(reps, ignore_index=True), pd.concat(truths, ignore_index=True)

    def _fake_rows(self, cell, day, keys, new_account, campaign, rng, radius=None, n_devices=None):
        geo = self.geo
        m = cell.size
        lat, lon = geo.sample_points(cell, rng)
        if radius:
            r = radius * np.sqrt(rng.random(m))
            th = rng.uniform(0, 2 * np.pi, m)
            lat = lat + r * np.sin(th) / METRES_PER_DEG_LAT
            lon = lon + r * np.cos(th) / (METRES_PER_DEG_LAT * np.cos(np.radians(lat)))
            hour = np.clip(rng.normal(rng.uniform(10, 22), 1.0, m), 0, 23.9)
            template = rng.random(len(SYMPTOMS)) < 0.5
            sym = {s: np.where(rng.random(m) < 0.1, ~template[j], template[j]) for j, s in enumerate(SYMPTOMS)}
        else:
            hour = rng.uniform(0, 24, m)
            allyes = rng.random(m) < 0.2
            sym = {s: allyes | (rng.random(m) < 0.5) for s in SYMPTOMS}
        submitted = pd.DatetimeIndex(self.date_of(day) + pd.to_timedelta(hour * 3600, unit="s")).floor("s")
        created = np.array((submitted - pd.to_timedelta(rng.uniform(0.02, 3, m) * 86400, unit="s")).to_numpy(),
                           dtype="datetime64[s]")
        old = ~new_account
        if old.any():
            created[old] = self._account_created(np.full(old.sum(), "citizen_self_case"), keys[old],
                                                 submitted[old], rng).to_numpy()
        if n_devices:
            dev_keys = 10 ** 14 + (hash_str(campaign) % 10 ** 6) * 10 + (keys % n_devices)
        else:
            dev_keys = keys * 31 + 7
        age_group = draw_categorical({"15-29": 0.5, "30-44": 0.3, "45-59": 0.15, "60+": 0.05}, m, rng)
        ws = {w: rng.random(m) < 0.15 for w in WARNING_SIGNS}
        sex = np.where(rng.random(m) < 0.6, "M", "F")
        ill = rng.integers(1, 6, m)
        rep = pd.DataFrame({
            "submitted_at": submitted, "stream": "citizen",
            "reporter_type": np.where(rng.random(m) < 0.8, "citizen_self_case", "citizen_household_case"),
            "account_id": hex_ids("U", keys), "account_created_at": pd.DatetimeIndex(created).floor("s"),
            "device_id": hex_ids("D", dev_keys), "facility_id": "",
            "city": geo.city_of_cell[cell], "lat": np.round(lat, 6), "lon": np.round(lon, 6),
            "location_type": "home", "location_source": np.where(rng.random(m) < 0.5, "gps", "map_pick"),
            "location_accuracy_m": rng.integers(5, 120, m),
            "onset_date": self.date_of(day - ill + 1).strftime("%Y-%m-%d"),
            "illness_day": ill, "case_status": "suspected", "test_type": "", "test_result": "", "test_date": "",
            "self_reported_test": np.where(rng.random(m) < 0.15, "positive", "not_tested"),
            "FEBRE": True, **sym, **ws,
            "temp_max_c": np.where(rng.random(m) < 0.4, np.round(rng.uniform(37.5, 40.5, m), 1), np.nan),
            "age": draw_age(age_group, rng), "age_group": age_group, "sex": sex,
            "pregnant": np.where(sex == "F", np.where(rng.random(m) < 0.05, "yes", "no"), "not_applicable"),
            "trimester": 0, "travel_14d": rng.random(m) < 0.2, "travel_destination": "",
            "admitted": False, "breeding_site_type": "", "photo_attached": False,
        })
        truth = pd.DataFrame({"person_key": 0, "is_fake": True, "sybil_campaign": campaign,
                              "true_condition": "none", "true_larvae_present": False}, index=range(m))
        return rep, truth


def hash_str(s):
    h = 1469598103934665603
    for ch in s.encode():
        h = ((h ^ ch) * 1099511628211) % (1 << 61)
    return h
