import numpy as np
import pandas as pd

import tabulate_common_rate as cr
from tabulate_placement import CLUSTER

RATES = np.array([1, 2, 5, 10, 20, 50, 100, 200, 500], float)
PLANNED = {"ears_c1": np.arange(0.5, 6.01, 0.5), "ears_c3": np.arange(0.5, 8.01, 0.5), "rate_per_100k": RATES,
           "fixed_count_7d": np.arange(1, 31.), "fixed_count_14d": np.arange(1, 41.), "fixed_count_7d_rolling": np.arange(1, 31.),
           "fixed_count_14d_rolling": np.arange(1, 41.), "iedcr_500m_14d": np.array(CLUSTER, float), "nea_150m_14d": np.array(CLUSTER, float)}
Y = ["delay", "detected"]


def main():
    R = pd.read_csv(cr.OUT / "outbreak_design_curves.csv.gz")
    A = pd.read_csv(cr.OUT / "replay_curves.csv.gz")
    A = A[~A.rule.str.startswith("ears") | (A.sd_floor == 0.2)]
    m = R[(R.centre == "cells") & (R.placement == "spread")].merge(A, on=["simulator", "city", "rule", "threshold"], suffixes=("", "_replay"))
    assert set(m.rule) == {"ears_c1", "ears_c3", "rate_per_100k", "fixed_count_7d", "fixed_count_14d", "iedcr_500m_14d", "nea_150m_14d"}
    for c in ("false_alarms", "delay", "detected"):
        assert np.allclose(m[c], m[c + "_replay"], rtol=1e-4, atol=1e-5), c
    print(len(m), "points of the planned combination equal the replay")
    rows = []
    for sim, (_, key, _) in cr.PLANNED.items():
        for (centre, placement), d in R[R.simulator == key].groupby(["centre", "placement"], sort=False):
            for baseline in ("season", "full"):
                name = {r: r + "_full" if baseline == "full" and r.startswith("ears") else r for r in PLANNED}
                cities = sorted(d.city.unique())
                cv = {(r, c): cr.curve(g, "false_alarms", Y) for r, n in name.items() for c, g in d[d.rule == n].groupby("city")}
                best = {}
                for r, grid in PLANNED.items():
                    g = d[(d.rule == name[r]) & np.isclose(d.threshold.to_numpy()[:, None], grid).any(1) & (d.false_alarms <= 1)]
                    best[r] = g.sort_values("delay").groupby("city").first()
                head = {"simulator": sim, "centre": centre, "placement": placement, "baseline": baseline}
                for r in list(PLANNED)[1:]:
                    both = [c for c in cities if c in best["ears_c1"].index and c in best[r].index]
                    a, b = best[r].loc[both], best["ears_c1"].loc[both]
                    rows.append({**head, "comparison": "ceiling 1", "rule": r, **cr.pooled(a.delay - b.delay), "rate": a.false_alarms.mean(),
                                 "rate_ears_c1": b.false_alarms.mean(), "detected": a.detected.mean(), "detected_ears_c1": b.detected.mean()})
                    v, f = cr.compare(cv, r, "ears_c1", 1.0, "delay", cities)
                    rows.append({**head, "comparison": "rate 1", "rule": r, **cr.pooled(list(v.values())), "rate": np.mean(f), "rate_ears_c1": np.mean(f),
                                 "detected": np.mean([cr.at(cv[r, c], q, "detected") for c, q in zip(v, f)]),
                                 "detected_ears_c1": np.mean([cr.at(cv["ears_c1", c], q, "detected") for c, q in zip(v, f)])})
                    if r in cr.OWN:
                        o = d[(d.rule == r) & np.isclose(d.threshold, cr.OWN[r])].set_index("city").loc[cities]
                        f = {c: min(max(o.false_alarms[c], cv["ears_c1", c][0].min()), cv["ears_c1", c][0].max()) for c in cities}
                        rows.append({**head, "comparison": "own count", "rule": r, **cr.pooled([o.delay[c] - cr.at(cv["ears_c1", c], f[c], "delay") for c in cities]),
                                     "rate": o.false_alarms.mean(), "rate_ears_c1": np.mean(list(f.values())), "detected": o.detected.mean(),
                                     "detected_ears_c1": np.mean([cr.at(cv["ears_c1", c], f[c], "detected") for c in cities])})
    out = pd.DataFrame(rows)
    out.to_csv(cr.OUT / "outbreak_design.csv", index=False, float_format="%.6f")
    out["x"] = [f"{a:+.2f} [{b:+.2f},{c:+.2f}] {s}/{q}" for a, b, c, s, q in zip(out["diff"], out.lo, out.hi, out.slower, out.faster)]
    for r in list(PLANNED)[1:]:
        print(f"\n{r}")
        print(out[out.rule == r].pivot(index=["simulator", "comparison", "baseline"], columns=["centre", "placement"], values="x")[
            [(c, p) for c in ("cells", "residents", "epidemics") for p in ("spread", "within_200m")]].to_string())


if __name__ == "__main__":
    main()
