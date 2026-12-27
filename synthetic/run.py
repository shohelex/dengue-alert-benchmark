import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from denguesim import __version__
from denguesim.config import OUT_ROOT, RAW_DIR, REPO_DIR, load_all
from denguesim.geo import (Geography, facility_choice, load_boundaries, load_census_population,
                           load_facilities, load_population_points, normalise_city)
from denguesim.people import (citizen_probability, dengue_patients, facility_participation_share,
                              official_counts, ofi_streams)
from denguesim.streams import StreamBuilder, hex_ids
from denguesim.transmission import SeasonModel
from denguesim.weather import city_drivers, load_weather


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def national_series(cities_cfg):
    alloc = cities_cfg["allocation"]
    cases = {int(k): v for k, v in alloc["national_cases_fallback"].items()}
    deaths = {int(k): v for k, v in alloc["national_deaths_fallback"].items()}
    share = {int(k): v for k, v in alloc["dhaka_city_share_fallback"].items()}
    path = RAW_DIR / "dengue" / "dghs_annual_cases_deaths.csv"
    source = "fallback values in configs/cities.yaml"
    if path.exists():
        df = pd.read_csv(path)
        df.columns = [c.lower() for c in df.columns]
        for _, r in df.iterrows():
            try:
                y = int(r["year"])
            except (ValueError, TypeError):
                continue
            if pd.notna(r.get("cases")):
                cases[y] = float(r["cases"])
            if pd.notna(r.get("deaths")):
                deaths[y] = float(r["deaths"])
            if "dhaka_share" in df.columns and pd.notna(r.get("dhaka_share")):
                v = float(r["dhaka_share"])
                share[y] = v / 100 if v > 1 else v
        source = str(path)
    return cases, deaths, share, source


def monthly_curve(year):
    path = RAW_DIR / "dengue" / "opendengue_bangladesh.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    cols = {c.lower(): c for c in df.columns}
    start = cols.get("calendar_start_date") or cols.get("start_date")
    val = cols.get("dengue_total") or cols.get("cases")
    if not start or not val:
        return None
    if "t_res" in cols:
        df = df[df[cols["t_res"]].astype(str).str.lower() == "month"]
    if "extract" in cols and (df[cols["extract"]] == "national").any():
        df = df[df[cols["extract"]] == "national"]
    df = df[[start, val]].dropna()
    df[start] = pd.to_datetime(df[start], errors="coerce")
    df = df[df[start].dt.year == year]
    m = df.groupby(df[start].dt.month)[val].sum().reindex(range(1, 13), fill_value=0).to_numpy(float)
    if m.sum() <= 0 or (m > 0).sum() < 6:
        return None
    return np.maximum(m, m.max() * 0.03)


def month_shares(year, cities_cfg):
    fb = {int(k): np.asarray(v, float) for k, v in cities_cfg["allocation"]["national_monthly_fallback"].items()}
    if year in fb:
        return fb[year] / fb[year].sum(), "DGHS year-end releases (verified)"
    od = monthly_curve(year)
    if od is not None:
        return od / od.sum(), "OpenDengue"
    recent = [fb[y] / fb[y].sum() for y in (2022, 2023, 2024) if y in fb]
    m = np.mean(recent, axis=0)
    return m / m.sum(), "mean 2022-2024 shape"


def city_targets(keys, year, cities_cfg, census, nat_cases, dhaka_share):
    alloc = cities_cfg["allocation"]
    pops = {k: census.get(k, cities_cfg["cities"][k]["population_fallback"]) for k in cities_cfg["cities"]}
    dhaka_pop = pops["dhaka_north"] + pops["dhaka_south"]
    total = nat_cases[year]
    share = dhaka_share.get(year, 0.4)
    outside_pop = alloc["bangladesh_population"] - dhaka_pop
    out = {}
    for k in keys:
        if k in ("dhaka_north", "dhaka_south"):
            out[k] = total * share * pops[k] / dhaka_pop
        else:
            w = pops[k] * alloc["urban_relative_risk"] / outside_pop
            mult = alloc.get("city_year_multiplier", {}).get(k, {}).get(year, 1.0)
            out[k] = total * (1 - share) * w * mult
    return out


def reporting_ratio(params, year_factor, rng):
    out = {"new_local": np.full((1, 1), 2_000_000 / params("transmission.symptomatic_fraction")),
           "new_imp": np.zeros((1, 1))}
    pat = dengue_patients(out, None, None, None, params, year_factor, rng)
    return float(pat["dghs_reported"].mean())


def city_intensity(pat, geo, T):
    on = pat["onset_day"].to_numpy()
    city_idx = np.searchsorted(geo.city_keys, geo.city_of_cell[pat["cell"].to_numpy()])
    m = np.zeros((len(geo.city_keys), T))
    ok = (on >= 0) & (on < T)
    np.add.at(m, (city_idx[ok], on[ok]), 1)
    kernel = np.ones(7) / 7
    sm = np.array([np.convolve(r, kernel, mode="same") for r in m])
    return sm / np.maximum(sm.max(axis=1, keepdims=True), 1e-9)


def latent_weekly(out, pat, geo, dates, year):
    T = len(dates)
    week = (np.arange(T) // 7)
    inf = (out["new_local"] + out["new_imp"]).astype(np.float64)
    nweek = week.max() + 1
    infw = np.zeros((geo.n, nweek))
    mosw = np.zeros((geo.n, nweek))
    for w in range(nweek):
        sel = week == w
        infw[:, w] = inf[:, sel].sum(axis=1)
        mosw[:, w] = out["mosq"][:, sel].mean(axis=1)
    sym = np.zeros((geo.n, nweek))
    on = pat["onset_day"].to_numpy()
    ok = (on >= 0) & (on < T)
    np.add.at(sym, (pat["cell"].to_numpy()[ok], week[on[ok]]), 1)
    cells = np.repeat(np.arange(geo.n), nweek)
    weeks = np.tile(np.arange(nweek), geo.n)
    return pd.DataFrame({
        "city": geo.city_of_cell[cells],
        "h3_cell": geo.cells["h3"].to_numpy()[cells],
        "week_start": (pd.Timestamp(dates[0]) + pd.to_timedelta(weeks * 7, unit="D")).strftime("%Y-%m-%d"),
        "population": np.round(geo.pop[cells]).astype(int),
        "ses_index": np.round(geo.ses[cells], 4),
        "true_new_infections": np.round(infw.ravel()).astype(int),
        "true_new_symptomatic_onsets": sym.ravel().astype(int),
        "mosquito_density_index": np.round(mosw.ravel(), 4),
    })


def main(config_path):
    t0 = time.time()
    params, cities_cfg, run = load_all(config_path)
    out_dir = OUT_ROOT / run.run_name
    parts_dir = out_dir / "_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    master = np.random.SeedSequence(run.seed)
    nat_cases, nat_deaths, dhaka_share, nat_source = national_series(cities_cfg)
    census = load_census_population()
    boundaries = load_boundaries()
    weather = load_weather(run.cities)
    groups = []
    for k in run.cities:
        g = cities_cfg["cities"][k]["group"]
        if g not in groups:
            groups.append(g)
    manifest = {"run_name": run.run_name, "seed": run.seed, "generator_version": __version__,
                "years": run.years, "cities": run.cities, "national_series_source": nat_source,
                "census_source": "data/raw/population (census table)" if census else "fallback in cities.yaml",
                "boundaries_available": sorted(boundaries), "groups": {}, "calibration": []}
    if run.param_overrides:
        manifest["param_overrides"] = run.param_overrides
    seq_groups = master.spawn(len(groups))
    only = [x for x in os.environ.get("DENGUESIM_ONLY_GROUPS", "").split(",") if x]
    for g, seq in zip(groups, seq_groups):
        if only and g not in only:
            continue
        keys = [k for k in run.cities if cities_cfg["cities"][k]["group"] == g]
        rng = np.random.default_rng(seq.spawn(1)[0])
        log(f"group {g}: {keys}")
        points = load_population_points(keys, boundaries, cities_cfg, rng)
        geo = Geography(points, census, cities_cfg, params, rng)
        fac = load_facilities(geo, cities_cfg, rng)
        fac["participates"] = rng.random(len(fac)) < params("reporting.facility_participation")
        fchoice = facility_choice(geo, fac, params)
        part_share = facility_participation_share(geo, fac, fchoice)
        p_cit, uptake = citizen_probability(geo, params)
        log(f"  {geo.n} cells, population {geo.pop.sum():,.0f}, {len(fac)} facilities "
            f"({int(fac['participates'].sum())} participating)")
        manifest["groups"][g] = {"cities": keys, "cells": int(geo.n), "population": float(geo.pop.sum()),
                                 "facilities": int(len(fac)), "participating": int(fac["participates"].sum())}
        geo.cells.assign(city=geo.city_of_cell).drop(columns="city_key").to_csv(
            parts_dir / f"cells_{g}.csv", index=False)
        fac.drop(columns="size_weight").to_csv(parts_dir / f"facilities_{g}.csv", index=False)
        (parts_dir / f"group_{g}.json").write_text(json.dumps(manifest["groups"][g]))

        for year, yseq in zip(run.years, seq.spawn(len(run.years) + 1)[1:]):
            yrng = np.random.default_rng(yseq)
            if year != run.years[0]:
                geo.evolve_risk(yrng, params)
            tag = f"{year}_{g}"
            calib_file = parts_dir / f"calib_{tag}.json"
            if (parts_dir / f"reports_{tag}.parquet").exists() and calib_file.exists():
                manifest["calibration"].extend(json.loads(calib_file.read_text()))
                log(f"  {year}: already generated, skipped")
                continue
            calib_start = len(manifest["calibration"])
            dates = pd.date_range(f"{year}-01-01", f"{year}-12-31")
            drivers = {k: city_drivers(weather[weather["city_key"] == k], dates, params) for k in geo.city_keys}
            model = SeasonModel(geo, drivers, params, dates)
            year_factor = params("care_and_testing.covid_care_factor_2020") if year == 2020 else 1.0
            kappa = reporting_ratio(params, year_factor, yrng)
            targets = city_targets(geo.city_keys, year, cities_cfg, census, nat_cases, dhaka_share)
            target_sym = np.array([targets[k] / kappa for k in geo.city_keys])
            shares, shape_source = month_shares(year, cities_cfg)
            curve = model.import_curve(shares)
            log(f"  {year}: targets (reported admissions) "
                + ", ".join(f"{k}={targets[k]:,.0f}" for k in geo.city_keys) + f"; monthly shape from {shape_source}")
            m0, g_month, init = model.calibrate_season(target_sym, shares, curve, run.calibration_iterations,
                                                       log=lambda s: None)
            tvec = np.array([targets[k] for k in geo.city_keys])
            lo, hi = m0 / 3, m0 * 3
            best = None
            for attempt in range(8):
                sim = model.run(m0, curve, yrng, g_month=g_month, init_rate=init)
                pat = dengue_patients(sim, geo, model, dates, params, year_factor, yrng)
                official = official_counts(pat, geo, dates, params, yrng)
                got = official.groupby("city_key")["admissions_reported"].sum()
                gvec = np.array([max(got.get(k, 0), 1) for k in geo.city_keys])
                err = np.abs(gvec / tvec - 1)
                if best is None or err.max() < best[0]:
                    best = (err.max(), m0.copy(), sim, pat, official, got)
                if err.max() < 0.08:
                    break
                lo = np.where(gvec < tvec, m0, lo)
                hi = np.where(gvec >= tvec, m0, hi)
                m0 = np.where(err < 0.08, m0, np.sqrt(lo * hi))
            _, m0, sim, pat, official, got = best
            for k in geo.city_keys:
                manifest["calibration"].append({"year": year, "city": k, "m0": float(m0[geo.city_keys.index(k)]),
                                                "target_reported": round(targets[k]),
                                                "simulated_reported": int(got.get(k, 0)),
                                                "symptomatic_infections": int((geo.city_of_cell[pat["cell"]] == k).sum()),
                                                "monthly_shape_source": shape_source,
                                                "g_month": [round(float(v), 3) for v in g_month]})
            log("  simulated reported admissions " + ", ".join(f"{k}={int(got.get(k, 0)):,}" for k in geo.city_keys)
                + f"; symptomatic infections {len(pat):,}")
            inten_city = city_intensity(pat, geo, len(dates))
            cidx = np.searchsorted(geo.city_keys, geo.city_of_cell)
            ofi = ofi_streams(geo, dates, params, part_share, p_cit, inten_city[cidx], year_factor, yrng)
            sb = StreamBuilder(geo, fac, fchoice, dates, params, cities_cfg, year, g, yrng)
            sb.set_enrolment(inten_city.mean(axis=0), uptake)
            contacts = sb.locate(sb.contacts(pat, ofi, sim["phi"], p_cit))
            rep, truth, meta = sb.case_reports(contacts, uptake)
            br, brt = sb.breeding_reports(sim["mosq"], uptake)
            n_gen = rep[rep["stream"] == "citizen"].groupby("city").size().to_dict()
            fk, fkt = sb.fake_reports(n_gen, {k: inten_city[i] for i, k in enumerate(geo.city_keys)}, uptake)
            n_case = len(rep)
            reps = pd.concat([rep, br, fk], ignore_index=True)
            truths = pd.concat([truth, brt, fkt], ignore_index=True)
            reps = reps[(reps["submitted_at"] >= dates[0]) & (reps["submitted_at"] < dates[-1] + pd.Timedelta(days=1))]
            truths = truths.loc[reps.index]
            keyspace = (year * 100 + groups.index(g)) * 10 ** 8 + np.arange(len(reps))
            reps.insert(0, "report_id", hex_ids("R", keyspace))
            truths.insert(0, "report_id", reps["report_id"].to_numpy())
            person = truths["person_key"].to_numpy()
            truths["person_id"] = np.where(person != 0, hex_ids("H", (year * 100 + groups.index(g)) * 10 ** 9
                                                             + np.abs(person) + (person < 0) * 5 * 10 ** 8), "")
            truths = truths.drop(columns="person_key")
            case_idx = reps.index[reps.index < n_case]
            diary = sb.diary(reps.loc[case_idx, "report_id"].to_numpy(), meta.loc[case_idx].reset_index(drop=True))
            latent = latent_weekly(sim, pat, geo, dates, year)
            official = official.rename(columns={"city_key": "city"})[["date", "city", "admissions_reported", "deaths_reported"]]
            tag = f"{year}_{g}"
            reps.sort_values("submitted_at").to_parquet(parts_dir / f"reports_{tag}.parquet", index=False)
            truths.to_parquet(parts_dir / f"truth_{tag}.parquet", index=False)
            diary.to_parquet(parts_dir / f"diary_{tag}.parquet", index=False)
            official.to_parquet(parts_dir / f"official_{tag}.parquet", index=False)
            latent.to_parquet(parts_dir / f"latent_{tag}.parquet", index=False)
            calib_file.write_text(json.dumps(manifest["calibration"][calib_start:]))
            log(f"  wrote {len(reps):,} reports ({n_case:,} case, {len(br):,} breeding, {len(fk):,} fake), "
                f"{len(diary):,} diary rows")
    if only:
        log(f"groups {only} done in {time.time() - t0:,.0f} s; run --combine when all groups are finished")
        return
    combine(out_dir, parts_dir, run, params, manifest)
    log(f"done in {time.time() - t0:,.0f} s")


def main_combine(config_path):
    params, cities_cfg, run = load_all(config_path)
    out_dir = OUT_ROOT / run.run_name
    parts_dir = out_dir / "_parts"
    _, _, _, nat_source = national_series(cities_cfg)
    census = load_census_population()
    manifest = {"run_name": run.run_name, "seed": run.seed, "generator_version": __version__,
                "years": run.years, "cities": run.cities, "national_series_source": nat_source,
                "census_source": "data/raw/population (census table)" if census else "fallback in cities.yaml",
                "boundaries_available": sorted(load_boundaries()), "groups": {}, "calibration": []}
    if run.param_overrides:
        manifest["param_overrides"] = run.param_overrides
    groups = list(dict.fromkeys(cities_cfg["cities"][k]["group"] for k in run.cities))
    missing = [f"{y}_{g}" for g in groups for y in run.years
               if not ((parts_dir / f"reports_{y}_{g}.parquet").exists() and (parts_dir / f"calib_{y}_{g}.json").exists())]
    if missing or any(not (parts_dir / f"group_{g}.json").exists() for g in groups):
        raise SystemExit(f"--combine: parts missing for {missing or 'group manifests'}; wait for all lanes to finish")
    for g in groups:
        manifest["groups"][g] = json.loads((parts_dir / f"group_{g}.json").read_text())
    for f in sorted(parts_dir.glob("calib_*.json")):
        manifest["calibration"].extend(json.loads(f.read_text()))
    combine(out_dir, parts_dir, run, params, manifest)
    log("combined")


def combine(out_dir, parts_dir, run, params, manifest):
    by_year = len(run.years) > 1
    counts = {}
    for table in ("reports", "truth", "diary", "official", "latent"):
        files = sorted(parts_dir.glob(f"{table}_*.parquet"))
        name = {"truth": "ground_truth", "official": "official_daily", "latent": "latent_cell_week"}.get(table, table)
        frames_by_year = {}
        for f in files:
            year = int(f.stem.split("_")[1])
            frames_by_year.setdefault(year, []).append(pd.read_parquet(f))
        total = 0
        for year, frames in sorted(frames_by_year.items()):
            df = pd.concat(frames, ignore_index=True)
            if "submitted_at" in df and table in ("reports", "diary"):
                df = df.sort_values("submitted_at", kind="stable")
            total += len(df)
            if by_year and table in ("reports", "truth", "diary", "latent"):
                (out_dir / name).mkdir(exist_ok=True)
                df.to_parquet(out_dir / name / f"{year}.parquet", index=False)
            else:
                frames_by_year[year] = df
        if not by_year or table == "official":
            df = pd.concat([frames_by_year[y] if isinstance(frames_by_year[y], pd.DataFrame)
                            else pd.concat(frames_by_year[y]) for y in sorted(frames_by_year)], ignore_index=True)
            df.to_parquet(out_dir / f"{name}.parquet", index=False)
            if run.output_csv:
                df.to_csv(out_dir / f"{name}.csv.gz", index=False, compression="gzip")
        counts[name] = total
    for table in ("cells", "facilities"):
        df = pd.concat([pd.read_csv(f) for f in sorted(parts_dir.glob(f"{table}_*.csv"))], ignore_index=True)
        df.to_csv(out_dir / f"{table}.csv", index=False)
        counts[table] = len(df)
    pd.DataFrame(params.flat_table()).to_csv(out_dir / "parameters_used.csv", index=False)
    manifest["row_counts"] = counts
    with open(out_dir / "run_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, default=str)
    for f in parts_dir.iterdir():
        f.unlink()
    parts_dir.rmdir()
    write_samples(out_dir)


def write_samples(out_dir, n=2000, seed=0):
    out_dir = Path(out_dir)

    def read(name):
        single = out_dir / f"{name}.parquet"
        if single.exists():
            return pd.read_parquet(single)
        files = sorted((out_dir / name).glob("*.parquet"))
        return pd.read_parquet(files[-1]) if files else pd.DataFrame()

    rep = read("reports")
    if rep.empty:
        return
    ids = set(rep["report_id"].sample(min(n, len(rep)), random_state=seed))
    (out_dir / "samples").mkdir(exist_ok=True)
    for name, df in (("reports", rep), ("ground_truth", read("ground_truth")), ("diary", read("diary"))):
        if not df.empty:
            df[df["report_id"].isin(ids)].to_csv(out_dir / "samples" / f"{name}_sample.csv", index=False)


if __name__ == "__main__":
    if sys.argv[1] == "--samples":
        write_samples(sys.argv[2])
    elif sys.argv[1] == "--combine":
        main_combine(sys.argv[2])
    else:
        main(sys.argv[1])
