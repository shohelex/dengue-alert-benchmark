import argparse
import json
import sys
import time
from pathlib import Path

import h3
import numpy as np
import pandas as pd
import yaml
from scipy import stats

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw" / "dengue"
WEEKS = 52
DHAKA = ("dhaka_north", "dhaka_south")
DISTRICT_OF = {"gazipur": "Gazipur", "narayanganj": "Narayanganj", "chattogram": "Chattogram", "cumilla": "Cumilla",
               "khulna": "Khulna", "rajshahi": "Rajshahi", "sylhet": "Sylhet", "barishal": "Barishal",
               "rangpur": "Rangpur", "mymensingh": "Mymensingh"}


def serial_interval(mean_days, sd_days, max_weeks=6):
    shape, scale = (mean_days / sd_days) ** 2, sd_days ** 2 / mean_days
    w = np.diff(stats.gamma.cdf(np.arange(max_weeks + 1) * 7.0 + 3.5, shape, scale=scale))
    return w / w.sum()


def radiation_matrix(pop, lat, lon, stay_home):
    pop = np.asarray(pop, float)
    n = pop.size
    if n == 1:
        return np.ones((1, 1))
    x = np.asarray(lon, float) * 111.32 * np.cos(np.radians(np.mean(lat)))
    y = np.asarray(lat, float) * 110.57
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    T = np.zeros((n, n))
    for i in range(n):
        order = np.argsort(d[i], kind="stable")
        order = order[order != i]
        s = np.concatenate([[0.0], np.cumsum(pop[order])[:-1]])
        T[i, order] = pop[i] * pop[order] / ((pop[i] + s) * (pop[i] + pop[order] + s))
    T /= np.maximum(T.sum(axis=1, keepdims=True), 1e-12)
    return stay_home * np.eye(n) + (1.0 - stay_home) * T


def seasonal(week, peak_week, amplitude):
    return 1.0 + amplitude * np.cos(2.0 * np.pi * (week - peak_week) / WEEKS)


def smooth_ses(lat, lon, rng, k=7):
    n = len(lat)
    z = rng.standard_normal(n)
    xy = np.column_stack([lat, lon])
    d = ((xy[:, None, :] - xy[None, :, :]) ** 2).sum(axis=2)
    nn = np.argsort(d, axis=1)[:, :min(k, n)]
    s = z[nn].mean(axis=1)
    return (s - s.mean()) / (s.std() + 1e-12)


def serotype_mix(cfg, year):
    return np.asarray(cfg["import_serotype_mix"][year], float)


def city_targets(cfg, cities):
    annual = pd.read_csv(RAW / "dghs_annual_cases_deaths.csv").set_index("year")["cases"]
    panel = pd.read_csv(RAW / "epist_shield_district_daily.csv.gz")
    panel = panel[panel["date"].str[:4].isin(["2022", "2023", "2025"])]
    by_unit = panel.groupby("unit")["new_admissions"].sum()
    share = by_unit / by_unit.sum()
    pop = pd.read_csv(RAW / "epist_shield_v2.0.0" / "district_population.csv").set_index("District")["Population"]
    city_pop = cities.groupby("city")["pop"].sum()
    dhaka_pop = city_pop[list(DHAKA)].sum()
    s = {c: share["DhakaCity"] * city_pop[c] / dhaka_pop for c in DHAKA}
    for c, d in DISTRICT_OF.items():
        s[c] = share[d] * min(1.0, city_pop[c] / pop[d])
    return {(c, y): max(1, int(round(annual[y] * s[c]))) for c in s for y in cfg["years"]}


def simulate_year(state, R, mix, cfg, rng, import_extra=None):
    M, N = state["M"], state["N"]
    w = state["w"]
    S, hist = state["S"].copy(), state["hist"].copy()
    n_s, n_c = S.shape
    inf = np.zeros((n_s, n_c, WEEKS))
    sec = np.zeros((n_c, WEEKS))
    k = cfg["offspring_dispersion"]
    for t in range(WEEKS):
        pressure = (hist[:, :, :len(w)] * w[None, None, :]).sum(axis=2) @ M.T
        mean = R * seasonal(t, cfg["peak_week"], cfg["seasonal_amplitude"]) * pressure * (S / N)
        imports = cfg["imports_per_week"] * state["pop_share"] * mix[:, None]
        if import_extra is not None:
            imports = imports + import_extra[t][:, None] * state["pop_share"]
        if rng is None:
            new = np.minimum(mean + imports, S)
        else:
            new = np.minimum(rng.poisson(rng.gamma(k, np.maximum(mean + imports, 1e-9) / k)), S.astype(int))
        S = S - new
        sec[:, t] = 1.0 - np.prod(S / N, axis=0)
        inf[:, :, t] = new
        hist = np.concatenate([new[:, :, None], hist[:, :, :-1]], axis=2)
    return inf, sec, S, hist


def observed_admissions(inf, sec, cfg):
    per_cell = inf.sum(axis=0)
    p_sym = cfg["p_symptomatic_primary"] * (1 - sec) + cfg["p_symptomatic_secondary"] * sec
    p_adm = cfg["p_admit_primary"] * (1 - sec) + cfg["p_admit_secondary"] * sec
    return float((per_cell * p_sym * p_adm * cfg["p_dghs_reported"]).sum())


def calibrate_year(state, year, target, cfg, import_extra=None):
    mix = serotype_mix(cfg, year)
    lo, hi = np.log(cfg["R_bounds"][0]), np.log(cfg["R_bounds"][1])
    for _ in range(cfg["calibration_iterations"]):
        mid = 0.5 * (lo + hi)
        inf, sec, _, _ = simulate_year(state, float(np.exp(mid)), mix, cfg, None, import_extra)
        if observed_admissions(inf, sec, cfg) < target:
            lo = mid
        else:
            hi = mid
    return float(np.exp(0.5 * (lo + hi)))


def closest_stochastic_run(state, R, year, target, cfg, base_seed, import_extra=None):
    mix = serotype_mix(cfg, year)
    best = None
    for i, m in enumerate(cfg["stochastic_R_multipliers"]):
        out = simulate_year(state, R * m, mix, cfg, np.random.default_rng([base_seed, i]), import_extra)
        err = abs(np.log(max(observed_admissions(out[0], out[1], cfg), 1.0) / target))
        if best is None or err < best[0]:
            best = (err, R * m, out)
    return (best[1], *best[2])


def report_rows(city, year, inf, sec, cells, ses, fac, cfg, rng, counter):
    n_c = cells.shape[0]
    per_cell = inf.sum(axis=0)
    p_sym = cfg["p_symptomatic_primary"] * (1 - sec) + cfg["p_symptomatic_secondary"] * sec
    sym = rng.binomial(per_cell.astype(int), np.clip(p_sym, 0, 1))
    effort = np.exp(cfg["citizen_ses_log_ratio"] * ses)
    effort = effort / np.average(effort, weights=cells["pop"].to_numpy())
    fever = cfg["ofi_per_person_year"] / WEEKS * cells["pop"].to_numpy()[:, None] * \
        seasonal(np.arange(WEEKS), cfg["ofi_peak_week"], cfg["ofi_amplitude"])[None, :]
    frames = []
    jan1 = pd.Timestamp(year, 1, 1)
    for condition, counts in (("dengue", sym), ("other_febrile", rng.poisson(fever))):
        fac_c = rng.binomial(counts, cfg["p_facility_record"])
        cit_c = rng.binomial(counts - fac_c, np.clip(cfg["p_citizen_report"] * effort, 0, 1)[:, None])
        for stream, c in (("facility", fac_c), ("citizen", cit_c)):
            idx = np.nonzero(c)
            n = c[idx].astype(int)
            cell_i = np.repeat(idx[0], n)
            week_i = np.repeat(idx[1], n)
            if cell_i.size:
                frames.append(pd.DataFrame({"cell_i": cell_i, "week": week_i, "stream": stream, "true_condition": condition}))
    d = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["cell_i", "week", "stream", "true_condition"])
    n = len(d)
    if n == 0:
        return d, d
    is_fac = (d["stream"] == "facility").to_numpy()
    dengue = (d["true_condition"] == "dengue").to_numpy()
    onset = pd.to_timedelta(d["week"].to_numpy() * 7 + rng.uniform(0, 7, n), unit="D")
    delay = np.where(is_fac, rng.gamma(2.0, cfg["facility_delay_days"] / 2.0, n), rng.exponential(cfg["citizen_delay_days"], n))
    submitted = jan1 + onset + pd.to_timedelta(delay, unit="D")
    positive = np.where(dengue, rng.random(n) < cfg["test_sensitivity"], rng.random(n) < 1 - cfg["test_specificity"])
    status = np.where(is_fac, np.where(positive, "confirmed", "discarded"), "suspected")
    smart = rng.random(n) < cfg["smartphone_share"]
    household = rng.random(n) < cfg["household_report_share"]
    rtype = np.where(is_fac, np.where(smart, "patient_self", "patient_staff_assisted"),
                     np.where(household, "citizen_household_case", "citizen_self_case"))
    fac_ids = np.array([""] * n, dtype=object)
    if len(fac) and is_fac.any():
        xy_c = cells[["lat", "lon"]].to_numpy()[d["cell_i"].to_numpy()[is_fac]]
        xy_f = fac[["lat", "lon"]].to_numpy()
        dist = np.hypot(xy_c[:, None, 0] - xy_f[None, :, 0], (xy_c[:, None, 1] - xy_f[None, :, 1]) * 0.92) * 111.0
        p = np.exp(-dist / cfg["facility_distance_km"])
        p /= p.sum(axis=1, keepdims=True)
        pick = (rng.random((p.shape[0], 1)) < p.cumsum(axis=1)).argmax(axis=1)
        fac_ids[is_fac] = fac["facility_id"].to_numpy()[pick]
    ids = np.char.add(f"N{year}", np.arange(counter, counter + n).astype(str))
    h3s = cells["h3"].to_numpy()[d["cell_i"].to_numpy()]
    lat, lon = points_in_cells(h3s, rng)
    rep = pd.DataFrame({"report_id": ids, "submitted_at": submitted, "stream": d["stream"].to_numpy(), "reporter_type": rtype,
                        "facility_id": fac_ids, "city": city, "lat": lat, "lon": lon, "case_status": status})
    truth = pd.DataFrame({"report_id": ids, "true_condition": d["true_condition"].to_numpy(), "is_fake": False})
    return rep, truth


def points_in_cells(h3s, rng):
    centres = {c: h3.cell_to_latlng(c) for c in pd.unique(h3s)}
    lat = np.array([centres[c][0] for c in h3s]) + rng.normal(0, 0.0025, len(h3s))
    lon = np.array([centres[c][1] for c in h3s]) + rng.normal(0, 0.0025, len(h3s))
    return lat, lon


def eid_export(cfg, dhaka_weekly, year):
    out = np.zeros((WEEKS, 4))
    for date in cfg["eid_dates"][year]:
        wk = (pd.Timestamp(date).day_of_year - 1) // 7
        for t in range(wk, min(wk + cfg["eid_weeks"], WEEKS)):
            out[t] += cfg["eid_export_share"] * dhaka_weekly[:, t]
    return out


SWEEP_STREAM = 10 ** 6


def run(cfg, out_dir, seed):
    t0 = time.time()
    root = np.random.SeedSequence(seed)
    cells = pd.read_csv(REPO / cfg["cells_csv"])
    fac = pd.read_csv(REPO / cfg["facilities_csv"])
    fac = fac[fac["participates"]]
    targets = city_targets(cfg, cells)
    w = serial_interval(cfg["serial_interval_mean_days"], cfg["serial_interval_sd_days"])
    order = list(DHAKA) + [c for c in cfg["cities"] if c not in DHAKA]
    seqs = dict(zip(order, root.spawn(len(order))))
    reports, truths, latents, calib, counter = [], [], [], [], 0
    overrides = {k: float(cfg[f"{k}_override"]) for k in ("citizen_ses_log_ratio", "ofi_per_person_year")
                 if cfg.get(f"{k}_override") is not None}
    dhaka_weekly = {y: np.zeros((4, WEEKS)) for y in cfg["years"]}
    for city in order:
        cc = cells[cells["city"] == city].reset_index(drop=True)
        rng_city = np.random.default_rng(seqs[city].spawn(1)[0])
        N = np.maximum(cc["pop"].to_numpy(float), 1.0)
        ses = smooth_ses(cc["lat"].to_numpy(), cc["lon"].to_numpy(), rng_city)
        state = {"M": radiation_matrix(N, cc["lat"], cc["lon"], cfg["stay_home_share"]), "N": N, "w": w,
                 "pop_share": N / N.sum(), "S": np.floor(np.asarray(cfg["initial_susceptible"])[:, None] * N),
                 "hist": np.zeros((4, N.size, len(w)))}
        fc = fac[fac["city_key"] == city]
        for year in cfg["years"]:
            base_seed = int(rng_city.integers(2 ** 31))
            extra = None if city in DHAKA else eid_export(cfg, dhaka_weekly[year], year) * N.sum() / cfg["dhaka_population"]
            R = calibrate_year(state, year, targets[(city, year)], cfg, extra)
            R, inf, sec, S, hist = closest_stochastic_run(state, R, year, targets[(city, year)], cfg, base_seed, extra)
            state["S"], state["hist"] = S, hist
            if city in DHAKA:
                dhaka_weekly[year] += inf.sum(axis=1)
            rep, tr = report_rows(city, year, inf, sec, cc, ses, fc, cfg, rng_city, counter)
            if overrides:
                rep, tr = report_rows(city, year, inf, sec, cc, ses, fc, {**cfg, **overrides},
                                      np.random.default_rng([base_seed, SWEEP_STREAM]), counter)
            counter += len(rep)
            reports.append(rep)
            truths.append(tr)
            p_sym = cfg["p_symptomatic_primary"] * (1 - sec) + cfg["p_symptomatic_secondary"] * sec
            sym_exp = np.round(inf.sum(axis=0) * p_sym).astype(int)
            weeks = pd.Timestamp(year, 1, 1) + pd.to_timedelta(np.arange(WEEKS) * 7, unit="D")
            latents.append(pd.DataFrame({
                "city": city, "h3_cell": np.repeat(cc["h3"].to_numpy(), WEEKS),
                "week_start": np.tile(weeks.strftime("%Y-%m-%d"), N.size), "population": np.repeat(np.round(N).astype(int), WEEKS),
                "ses_index": np.repeat(np.round(ses, 4), WEEKS), "true_new_infections": inf.sum(axis=0).ravel().astype(int),
                "true_new_symptomatic_onsets": sym_exp.ravel()}))
            calib.append({"city": city, "year": year, "R": R, "target_reported": targets[(city, year)],
                          "simulated_reported": observed_admissions(inf, sec, cfg),
                          "serotype_share": (inf.sum(axis=(1, 2)) / max(inf.sum(), 1)).round(3).tolist()})
        print(time.strftime("%H:%M:%S"), city, "done", flush=True)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pd.concat(reports, ignore_index=True).to_parquet(out / "reports.parquet", index=False)
    pd.concat(truths, ignore_index=True).to_parquet(out / "ground_truth.parquet", index=False)
    pd.concat(latents, ignore_index=True).to_parquet(out / "latent_cell_week.parquet", index=False)
    cells[cells["city"].isin(cfg["cities"])].to_csv(out / "cells.csv", index=False)
    (out / "run_manifest.json").write_text(json.dumps({"generator": "renewalsim", "seed": seed, "config": cfg, "calibration": calib,
                                                       "seconds": round(time.time() - t0)}, indent=1, default=str), encoding="utf-8")
    return calib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("out_dir")
    ap.add_argument("--seed", type=int, default=7001)
    ap.add_argument("--citizen-ses-log-ratio", type=float, default=None,
                    help="sensitivity run: income gradient of citizen reports, with the epidemics of the run without it")
    ap.add_argument("--ofi-per-person-year", type=float, default=None,
                    help="sensitivity run: rate of other febrile illness that reaches care or an app, with the epidemics "
                         "of the run without it (post hoc, 26 December 2026)")
    a = ap.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    if a.citizen_ses_log_ratio is not None:
        cfg["citizen_ses_log_ratio_override"] = a.citizen_ses_log_ratio
    if a.ofi_per_person_year is not None:
        cfg["ofi_per_person_year_override"] = a.ofi_per_person_year
    run(cfg, a.out_dir, a.seed)


if __name__ == "__main__":
    sys.exit(main())
