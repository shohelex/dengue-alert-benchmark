import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aggregate_benchmark as ab

CEILINGS = (0.25, 0.5, 1.0, 2.0)
REFERENCES = {"main": "ears_c1", "federated": "fed_central_z"}
METRICS = ["false_alarms_per_cell_year", "mean_delay_penalised", "mean_delay", "sensitivity", "ppv"]


def load_counts(root):
    rows = []
    for f in sorted(Path(root).glob("seed_*/*/alert_counts.csv")):
        seed = int(f.parent.parent.name.split("_")[1])
        rows.append(pd.read_csv(f).assign(seed=seed, city=f.parent.name))
    c = pd.concat(rows, ignore_index=True)
    c["family"] = c["stream"].map({"all": "main", "facility": "federated"})
    return c


def pool_pairs(d):
    mean = d["diff_mean"].mean()
    mcse = np.sqrt((d["diff_mcse"] ** 2).sum()) / len(d)
    lo, hi = d["diff_mean"] - 1.96 * d["diff_mcse"], d["diff_mean"] + 1.96 * d["diff_mcse"]
    return {"diff_mean": mean, "diff_mcse": mcse, "diff_lo": mean - 1.96 * mcse, "diff_hi": mean + 1.96 * mcse,
            "pair_cities": len(d), "cities_slower": int((lo > 0).sum()), "cities_faster": int((hi < 0).sum())}


def main():
    root, cells_csv, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    _, amoc = ab.load(root)
    n_cities = amoc["city"].nunique()
    seeds = amoc.groupby(["family", "city"])["seed"].nunique()
    assert seeds.min() == seeds.max(), "cities with different numbers of seeds"

    by_city = amoc.groupby(["family", "city", "rule", "threshold"])[METRICS].mean().reset_index()
    by_city["seeds"] = amoc.groupby(["family", "city", "rule", "threshold"])["seed"].nunique().to_numpy()
    by_city.to_csv(out / "amoc_by_city.csv", index=False)
    pooled = by_city.groupby(["family", "rule", "threshold"]).agg(
        **{m: (m, "mean") for m in METRICS}, cities=("city", "nunique")).reset_index()
    pooled[pooled["cities"] == n_cities].to_csv(out / "amoc_pooled.csv", index=False)

    counts = load_counts(root)
    pop = pd.read_csv(cells_csv).groupby("city")["pop"].sum()
    key = ["family", "seed", "city", "rule", "threshold"]
    for frame in (amoc, counts):
        frame["thr_key"] = frame["threshold"].round(10)
    assert not counts.duplicated(["family", "seed", "city", "rule", "thr_key"]).any()

    rows_city, rows, work_city, work = [], [], [], []
    for t in CEILINGS:
        cf = ab.cross_fitted(amoc, t).assign(ceiling=t)
        pairs = pd.concat([ab.paired_cross_fitted(amoc, reference={fam: ref}, target=t)
                           for fam, ref in REFERENCES.items()], ignore_index=True)
        cfc = cf.merge(pairs[["family", "city", "rule", "reference", "diff_mean", "diff_sd", "diff_mcse", "diff_n"]],
                       on=["family", "city", "rule"], how="left")
        rows_city.append(cfc)
        for (fam, rule), g in cf.groupby(["family", "rule"]):
            g = g.dropna(subset=["mean_delay_penalised_mean"])
            row = {"ceiling": t, "family": fam, "rule": rule, "cities": len(g),
                   **{f"{m}": g[f"{m}_mean"].mean() for m in ("mean_delay_penalised", "sensitivity",
                                                                  "false_alarms_per_cell_year", "ppv")}}
            p = pairs[(pairs["family"] == fam) & (pairs["rule"] == rule)]
            if len(p):
                row |= {"reference": REFERENCES[fam], **pool_pairs(p)}
            rows.append(row)
        per_seed = ab.cross_fitted_per_seed(amoc, t)
        per_seed["thr_key"] = per_seed["threshold"].round(10)
        m = per_seed.merge(counts[["family", "seed", "city", "rule", "thr_key", "alerts", "alerts_outside_outbreaks"]],
                           on=["family", "seed", "city", "rule", "thr_key"], how="left", validate="one_to_one")
        assert m["alerts"].notna().all(), "cross-fitted rows without alert counts"
        m["per_1000_month"] = m["alerts"] / 12 / (m["city"].map(pop) / 1000)
        m["outside_per_1000_month"] = m["alerts_outside_outbreaks"] / 12 / (m["city"].map(pop) / 1000)
        m["per_city_week"] = m["alerts"] / 52
        wc = m.groupby(["family", "city", "rule"])[["per_1000_month", "outside_per_1000_month", "per_city_week"]].mean()
        wc = wc.reset_index().assign(ceiling=t, seeds=m.groupby(["family", "city", "rule"])["seed"].nunique().to_numpy())
        work_city.append(wc)
        for (fam, rule), g in wc.groupby(["family", "rule"]):
            work.append({"ceiling": t, "family": fam, "rule": rule, "cities": len(g),
                         **{f"{c}_{s}": getattr(g[c], s)() for c in ("per_1000_month", "outside_per_1000_month",
                                                                     "per_city_week") for s in ("mean", "min", "max")}})
    pd.concat(rows_city, ignore_index=True).to_csv(out / "ceilings_by_city.csv", index=False)
    pd.DataFrame(rows).to_csv(out / "ceilings.csv", index=False)
    pd.concat(work_city, ignore_index=True).to_csv(out / "workload_by_city.csv", index=False)
    pd.DataFrame(work).to_csv(out / "workload.csv", index=False)
    print(f"{amoc['seed'].nunique()} seeds, {n_cities} cities -> {out}", flush=True)


if __name__ == "__main__":
    main()
