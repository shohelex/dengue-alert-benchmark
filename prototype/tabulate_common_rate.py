from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parent / "outputs" / "final"
OUT = ROOT / "common_rate"
DATASETS = {"large": 1, "large_s20261021": 1, "large_s20261022": 1, "renewal": 2, "renewal_s7002": 2, "renewal_s7003": 2}
RULES = ["ears_c3", "rate_per_100k", "fixed_count_7d", "fixed_count_14d", "iedcr_500m_14d", "nea_150m_14d", "rt_growth"]
OWN = {"iedcr_500m_14d": 3.0, "nea_150m_14d": 2.0}
DESIGNS = ["fed_central", "fed_federated_fisher", "fed_federated_stouffer", "fed_largest_site", "fed_secagg_dp", "fed_local_dp"]
RATES = (0.5, 1.0, 2.0)
PLANNED = {1: ("denguesim", "sim1", "large"), 2: ("renewal", "sim2", "renewal")}


def pooled(v):
    v = np.asarray(v, float)
    h = student.ppf(.975, len(v) - 1) * v.std(ddof=1) / len(v) ** .5 if len(v) > 1 else np.nan
    return {"diff": v.mean(), "lo": v.mean() - h, "hi": v.mean() + h, "slower": int((v > 0).sum()), "faster": int((v < 0).sum()), "cities": len(v)}


def curve(d, x, cols):
    g = d.groupby(x)[cols].mean()
    return g.index.to_numpy(), {c: g[c].to_numpy() for c in cols}


def common(a, b, rate):
    lo, hi = max(a[0].min(), b[0].min()), min(a[0].max(), b[0].max())
    return None if lo > hi else min(max(rate, lo), hi)


def at(cv, f, col):
    return float(np.interp(f, cv[0], cv[1][col]))


def compare(curves, rule, reference, rate, col, cities):
    diff, rates = {}, []
    for c in cities:
        a, b = curves[rule, c], curves[reference, c]
        f = common(a, b, rate)
        if f is not None:
            diff[c] = at(a, f, col) - at(b, f, col)
            rates.append(f)
    return diff, rates


def write(rows, name):
    pd.DataFrame(rows).to_csv(OUT / name, index=False, float_format="%.6f")


def common_rate():
    main, main_city, privacy, by_city = [], [], [], []
    for ds, sim in DATASETS.items():
        d = pd.read_csv(ROOT / "posthoc_laptop" / "amoc" / ds / "amoc_by_city.csv")
        x, y = "false_alarms_per_cell_year", "mean_delay_penalised"
        cv = {k: curve(g, x, [y]) for k, g in d.groupby(["rule", "city"])}
        cities = sorted(d[d.rule == "ears_c1"].city.unique())
        for rate in RATES:
            for rule in RULES:
                v, f = compare(cv, rule, "ears_c1", rate, y, cities)
                main.append({"simulator": sim, "dataset": ds, "setting": f"rate {rate:g}", "rule": rule, **pooled(list(v.values())),
                             "cities_off_rate": int(np.sum(np.abs(np.array(f) - rate) > 1e-9)), "mean_rate": np.mean(f)})
                main_city += [{"simulator": sim, "dataset": ds, "setting": f"rate {rate:g}", "rule": rule, "city": c, "diff": q} for c, q in v.items()]
            for rule in DESIGNS if "fed_central_z" in set(d.rule) else ():
                v, f = compare(cv, rule, "fed_central_z", rate, y, sorted(d[d.rule == "fed_central_z"].city.unique()))
                privacy.append({"simulator": sim, "dataset": ds, "setting": f"rate {rate:g}", "design": rule, **pooled(list(v.values())),
                                "city_min": min(v.values()), "city_max": max(v.values()),
                                "cities_off_rate": int(np.sum(np.abs(np.array(f) - rate) > 1e-9)), "mean_rate": np.mean(f)})
                by_city += [{"simulator": sim, "dataset": ds, "setting": f"rate {rate:g}", "design": rule, "city": c, "diff": q} for c, q in v.items()]
        for rule, count in OWN.items():
            v, short = [], 0
            for c in cities:
                o = d[(d.rule == rule) & (d.city == c) & np.isclose(d.threshold, count)].iloc[0]
                b = cv["ears_c1", c]
                short += o[x] > b[0].max()
                v.append(o[y] - at(b, o[x], y))
            main.append({"simulator": sim, "dataset": ds, "setting": "own count", "rule": rule, **pooled(v), "cities_off_rate": int(short)})
            main_city += [{"simulator": sim, "dataset": ds, "setting": "own count", "rule": rule, "city": c, "diff": q} for c, q in zip(cities, v)]
    write(main, "common_rate.csv")
    write(main_city, "common_rate_by_city.csv")
    write(privacy, "privacy_common_rate.csv")
    write(by_city, "privacy_common_rate_by_city.csv")


def random_alarms():
    areas = pd.read_csv(OUT / "outbreak_areas.csv")
    fixed = pd.read_csv(ROOT / "A_main_eps1.5" / "fixed_counts_by_city.csv")
    rows = []
    for sim, (gen, key, _) in PLANNED.items():
        cf = pd.read_csv(ROOT / "A_main_eps1.5" / gen / "cross_fitted.csv")
        cf = cf[cf.family == "main"].rename(columns=lambda c: c.replace("_mean", "") if c.endswith("_mean") else c)
        own = fixed[(fixed.generator == gen) & fixed.setting.str.contains("own count") & fixed.setting.str.contains("own false-alarm rate")]
        sets = [("tuned", r, cf[cf.rule == r]) for r in ["ears_c1"] + RULES] + [("own count", r, own[own.rule == r]) for r in OWN]
        for setting, rule, g in sets:
            g = g.dropna(subset=["mean_delay_penalised"]).set_index("city")
            sens, delay = {}, {}
            for c, f in g.false_alarms_per_cell_year.items():
                a = areas[(areas.simulator == key) & (areas.city == c)]
                quiet = (1 - min(f / 52, 1)) ** a.cells.to_numpy()
                missed = quiet ** a.weeks.to_numpy()
                wait = np.where(quiet < 1, quiet * (1 - missed) / np.maximum(1 - quiet, 1e-15), a.weeks)
                sens[c], delay[c] = np.average(1 - missed, weights=a.outbreaks), np.average(wait, weights=a.outbreaks)
            s, w = pd.Series(sens), pd.Series(delay)
            rows.append({"simulator": sim, "setting": setting, "rule": rule, "cities": len(g), "false_alarms": g.false_alarms_per_cell_year.mean(),
                         "sensitivity": g.sensitivity.mean(), "sensitivity_random": s.mean(), "cities_below": int((g.sensitivity < s).sum()),
                         "delay": g.mean_delay_penalised.mean(), "delay_random": w.mean(), "cities_later": int((g.mean_delay_penalised > w).sum())})
    write(rows, "random_alarms.csv")


def strict_side(d, x, cols):
    g = d.sort_values("threshold", ascending=False)
    r = g[x].to_numpy()
    new = np.r_[True, r[1:] > np.maximum.accumulate(r)[:-1]]
    return r[new], {c: g[c].to_numpy()[new] for c in cols}


def runs():
    R = pd.read_csv(OUT / "replay_curves.csv.gz")
    R["key"] = R.rule + R.sd_floor.map(lambda v: "" if np.isnan(v) else f"|{v:g}")
    rows = []
    for sim, (_, key, _) in PLANNED.items():
        d = R[R.simulator == key]
        cities = sorted(d.city.unique())
        for fa in ("false_alarm_runs", "false_alarm_runs_excl_a", "false_alarm_runs_excl_b", "false_alarm_runs_excl_c"):
            cv = {k: strict_side(g, fa, ["delay", "false_alarms"]) for k, g in d.groupby(["key", "city"])}
            for rate in RATES:
                for floor in (0.2, 0.5, 1.0):
                    ref = f"ears_c1|{floor:g}"
                    for rule in RULES[:-1]:
                        k = f"{rule}|{floor:g}" if rule == "ears_c3" else rule
                        v, f = compare(cv, k, ref, rate, "delay", cities)
                        weeks = [np.mean([at(cv[q, c], x, "false_alarms") for c, x in zip(v, f)]) for q in (k, ref)]
                        rows.append({"simulator": sim, "setting": f"rate {rate:g}", "false_alarms": fa, "sd_floor": floor, "rule": rule,
                                     **pooled(list(v.values())), "cities_off_rate": int(np.sum(np.abs(np.array(f) - rate) > 1e-9)),
                                     "mean_rate": np.mean(f), "alert_weeks_rule": weeks[0], "alert_weeks_ears_c1": weeks[1]})
    write(rows, "runs_common_rate.csv")


def rate_rule():
    R = pd.read_csv(OUT / "replay_curves.csv.gz")
    planned = {"ears_c1": np.arange(0.5, 6.01, 0.5), "rate_per_100k": np.array([1, 2, 5, 10, 20, 50, 100, 200, 500.])}
    rows = []
    for sim, (_, key, _) in PLANNED.items():
        d = R[(R.simulator == key) & ((R.rule != "ears_c1") | (R.sd_floor == 0.2))]
        cities = sorted(d.city.unique())
        for rule in ("rate_per_100k", "rate_known_population"):
            cv = {k: curve(g, "false_alarms", ["delay"]) for k, g in d[d.rule.isin(("ears_c1", rule))].groupby(["rule", "city"])}
            for rate in RATES:
                v, f = compare(cv, rule, "ears_c1", rate, "delay", cities)
                rows.append({"simulator": sim, "setting": f"rate {rate:g}", "rule": rule, **pooled(list(v.values())), "mean_rate": np.mean(f)})
            best = {}
            for r, grid in (("ears_c1", planned["ears_c1"]), (rule, planned["rate_per_100k"])):
                g = d[(d.rule == r) & np.isclose(d.threshold.to_numpy()[:, None], grid).any(1) & (d.false_alarms <= 1)]
                best[r] = g.sort_values("delay").groupby("city").first()
            both = [c for c in cities if c in best["ears_c1"].index and c in best[rule].index]
            if rule == "rate_per_100k":
                planned_cities = both
            for setting, cs in (("ceiling 1", both), ("ceiling 1, cities of the planned comparison", [c for c in both if c in planned_cities])):
                rows.append({"simulator": sim, "setting": setting, "rule": rule, "mean_rate": best[rule].false_alarms[cs].mean(),
                             **pooled(best[rule].delay[cs] - best["ears_c1"].delay[cs])})
    write(rows, "rate_known_population.csv")


def replay():
    R = pd.read_csv(OUT / "replay_curves.csv.gz")
    R["key"] = R.rule + R.sd_floor.map(lambda v: "" if np.isnan(v) else f"|{v:g}")
    names = {"ears_c1": "ears_c1|0.2", "ears_c3": "ears_c3|0.2"}
    print("replay against the archived curves (largest difference of a mean over seeds; combinations that differ):")
    for sim, (_, key, ds) in PLANNED.items():
        d = pd.read_csv(ROOT / "posthoc_laptop" / "amoc" / ds / "amoc_by_city.csv")
        for rule in ["ears_c1"] + RULES[:-1]:
            m = d[d.rule == rule].assign(t=lambda q: q.threshold.round(4)).merge(
                R[(R.simulator == key) & (R.key == names.get(rule, rule))].assign(t=lambda q: q.threshold.round(4)), on=["city", "t"], how="left")
            assert m.delay.notna().all() and len(m) == (d.rule == rule).sum()
            e = np.array([(m.false_alarms_per_cell_year - m.false_alarms).abs(), (m.mean_delay_penalised - m.delay).abs()])
            print(f"  simulator {sim} {rule:16s} false alarms {e[0].max():.4f}, delay {e[1].max():.4f}; {int((e.max(0) > 1e-6).sum())} of {len(m)}")
            assert e.max() < (0.021 if rule in OWN else 1e-6), (sim, rule, e.max())
    step, rows, areas = [], [], []
    for sim, (_, key, _) in PLANNED.items():
        d = R[R.simulator == key]
        cities = sorted(d.city.unique())
        for floor in (0.2, 0.5, 1.0):
            g = d[d.key == f"ears_c1|{floor:g}"].groupby("threshold")[["false_alarms", "delay"]].mean()
            step += [{"simulator": sim, "sd_floor": floor, "k": k, **g.loc[k].to_dict()} for k in g.index if k <= 6]
        every = ["delay", "detected", "delay_without_outbreak", "detected_without_outbreak", "delay_caused", "detected_caused"]
        for fa in ("false_alarms", "false_alarms_excl_a", "false_alarms_excl_b", "false_alarms_excl_c"):
            cv = {k: curve(g, fa, every) for k, g in d.groupby(["key", "city"])}
            for floor in (0.2, 0.5, 1.0):
                ref = f"ears_c1|{floor:g}"
                for rule in RULES[:-1]:
                    k = f"{rule}|{floor:g}" if rule == "ears_c3" else rule
                    for col in ("delay", "delay_caused"):
                        v, f = compare(cv, k, ref, 1.0, col, cities)
                        rows.append({"simulator": sim, "setting": "rate 1", "false_alarms": fa, "sd_floor": floor, "measure": col, "rule": rule,
                                     **pooled(list(v.values())), "mean_rate": np.mean(f)})
            if fa == "false_alarms":
                for rule in ["ears_c1"] + RULES[:-1]:
                    k = names.get(rule, rule)
                    f = [common(cv[k, c], cv["ears_c1|0.2", c], 1.0) for c in cities]
                    areas.append({"simulator": sim, "setting": "rate 1", "rule": rule, "false_alarms": np.mean(f),
                                  **{m: np.mean([at(cv[k, c], q, m) for c, q in zip(cities, f)]) for m in every}})
            for rule, count in OWN.items():
                o = d[(d.key == rule) & np.isclose(d.threshold, count)].set_index("city").loc[cities]
                b = {c: cv["ears_c1|0.2", c] for c in cities}
                f = {c: min(max(o[fa][c], b[c][0].min()), b[c][0].max()) for c in cities}
                if fa == "false_alarms":
                    areas.append({"simulator": sim, "setting": "own count", "rule": rule, "false_alarms": o.false_alarms.mean(), **o[every].mean().to_dict()})
                    areas.append({"simulator": sim, "setting": f"rate of {rule} at its own count", "rule": "ears_c1", "false_alarms": np.mean(list(f.values())),
                                  **{m: np.mean([at(b[c], f[c], m) for c in cities]) for m in every}})
                for col in ("delay", "delay_caused"):
                    rows.append({"simulator": sim, "setting": "own count", "false_alarms": fa, "sd_floor": 0.2, "measure": col, "rule": rule,
                                 **pooled([o[col][c] - at(b[c], f[c], col) for c in cities]), "mean_rate": np.mean(list(f.values()))})
    write(step, "ears_c1_step.csv")
    write(rows, "replay_common_rate.csv")
    write(areas, "without_outbreaks.csv")


if __name__ == "__main__":
    common_rate()
    random_alarms()
    replay()
    runs()
    rate_rule()
