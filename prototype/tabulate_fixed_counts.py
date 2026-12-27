import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aggregate_benchmark as ab

OWN_COUNT = {"iedcr_500m_14d": 3.0, "nea_150m_14d": 2.0}
METRICS = ["mean_delay_penalised", "sensitivity", "ppv", "false_alarms_per_cell_year"]


def pooled(per_seed, ref, rule):
    pairs = ab.paired_vs_reference(pd.concat([ref, per_seed], ignore_index=True), reference={"main": "ears_c1"})
    pairs = pairs[pairs["rule"] == rule].set_index("city")
    city = per_seed.groupby("city")[METRICS].mean()
    city["seeds"] = per_seed.groupby("city")["seed"].nunique()
    city = city.join(pairs[["diff_mean", "diff_mcse", "diff_n"]])
    lo, hi = city["diff_mean"] - 1.96 * city["diff_mcse"], city["diff_mean"] + 1.96 * city["diff_mcse"]
    mcse = float(np.sqrt((city["diff_mcse"] ** 2).sum()) / len(city))
    total = {**{m: float(city[m].mean()) for m in METRICS}, "diff_mean": float(city["diff_mean"].mean()), "diff_mcse": mcse,
             "diff_lo": float(city["diff_mean"].mean() - 1.96 * mcse), "diff_hi": float(city["diff_mean"].mean() + 1.96 * mcse),
             "cities": int(len(city)), "cities_slower": int((lo > 0).sum()), "cities_faster": int((hi < 0).sum()),
             "cities_above_ceiling": int((city["false_alarms_per_cell_year"] > 1.0).sum()),
             "false_alarms_min": float(city["false_alarms_per_cell_year"].min()),
             "false_alarms_max": float(city["false_alarms_per_cell_year"].max())}
    return city.reset_index(), total


def reference_at_rule_rate(amoc, rule, count):
    rows = []
    for city, g in amoc[amoc["rule"] == "ears_c1"].groupby("city"):
        own = amoc[(amoc["city"] == city) & (amoc["rule"] == rule) & np.isclose(amoc["threshold"], count)]
        seeds = np.sort(g["seed"].unique())
        halves = (seeds[::2], seeds[1::2])
        for train_s, test_s in (halves, halves[::-1]):
            target = float(own[own["seed"].isin(train_s)]["false_alarms_per_cell_year"].mean())
            thr = ab._choose(g[g["seed"].isin(train_s)], target)
            if np.isfinite(thr):
                rows.append(g[g["seed"].isin(test_s) & np.isclose(g["threshold"], thr)])
    return pd.concat(rows, ignore_index=True) if rows else amoc.iloc[0:0]


def main():
    root = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    rows, cities = [], []
    for gen in ("denguesim", "renewal"):
        _, amoc = ab.load(root / gen)
        amoc = amoc[amoc["family"] == "main"]
        cf = ab.cross_fitted_per_seed(amoc)
        ref = cf[cf["rule"] == "ears_c1"]
        for rule, count in OWN_COUNT.items():
            own = amoc[(amoc["rule"] == rule) & np.isclose(amoc["threshold"], count)]
            at_rate = reference_at_rule_rate(amoc, rule, count)
            for setting, per_seed, reference in (
                    ("count tuned to the ceiling, against EARS C1 at the ceiling", cf[cf["rule"] == rule], ref),
                    (f"own count ({count:g}), against EARS C1 at the ceiling", own, ref),
                    (f"own count ({count:g}), against EARS C1 at the rule's own false-alarm rate", own, at_rate)):
                per_seed = per_seed[per_seed["city"].isin(reference["city"].unique())]
                city, total = pooled(per_seed, reference, rule)
                r = reference.groupby("city")[METRICS].mean()
                k = reference.groupby("city")["threshold"].agg(["min", "max"])
                rows.append({"generator": gen, "rule": rule, "setting": setting, **total,
                             **{f"reference_{m}": float(r[m].mean()) for m in METRICS},
                             "reference_threshold_min": float(k["min"].min()), "reference_threshold_max": float(k["max"].max())})
                cities.append(city.join(r.add_prefix("reference_"), on="city").assign(generator=gen, rule=rule, setting=setting))
    table = pd.DataFrame(rows)
    pd.set_option("display.width", 320)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_colwidth", 80)
    show = ["generator", "rule", "setting", "cities", "mean_delay_penalised", "sensitivity", "ppv", "false_alarms_per_cell_year",
            "false_alarms_min", "false_alarms_max", "cities_above_ceiling"]
    print(table[show].round(3).to_string(index=False))
    show = ["generator", "rule", "setting", "diff_mean", "diff_lo", "diff_hi", "cities_slower", "cities_faster",
            "reference_mean_delay_penalised", "reference_sensitivity", "reference_ppv", "reference_false_alarms_per_cell_year",
            "reference_threshold_min", "reference_threshold_max"]
    print(table[show].round(3).to_string(index=False))
    if out:
        table.to_csv(out, index=False)
        pd.concat(cities, ignore_index=True).to_csv(out.with_name(out.stem + "_by_city.csv"), index=False)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
