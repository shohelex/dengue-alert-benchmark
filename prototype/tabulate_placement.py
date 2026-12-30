import numpy as np
import pandas as pd

import tabulate_common_rate as cr

CLUSTER = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50]
PLANNED = {"ears_c1": np.arange(0.5, 6.01, 0.5), "fixed_count_7d": np.arange(1, 31.), "fixed_count_14d": np.arange(1, 41.),
           "iedcr_500m_14d": np.array(CLUSTER, float), "nea_150m_14d": np.array(CLUSTER, float)}
Y = ["delay", "detected"]


def main():
    R = pd.read_csv(cr.OUT / "placement_curves.csv.gz")
    A = pd.read_csv(cr.OUT / "replay_curves.csv.gz")
    A = A[(A.rule != "ears_c1") | (A.sd_floor == 0.2)]
    m = R[R.placement == "spread"].merge(A, on=["simulator", "city", "rule", "threshold"], suffixes=("", "_replay"))
    assert len(m) == (R.placement == "spread").sum()
    for c in ("false_alarms", "delay", "detected"):
        assert np.allclose(m[c], m[c + "_replay"], atol=1e-6), c
    rows = []
    for sim, (_, key, _) in cr.PLANNED.items():
        for placement, d in R[R.simulator == key].groupby("placement", sort=False):
            cities = sorted(d.city.unique())
            cv = {k: cr.curve(g, "false_alarms", Y) for k, g in d.groupby(["rule", "city"])}
            best = {}
            for rule, grid in PLANNED.items():
                g = d[(d.rule == rule) & np.isclose(d.threshold.to_numpy()[:, None], grid).any(1) & (d.false_alarms <= 1)]
                best[rule] = g.sort_values("delay").groupby("city").first()
            for rule in list(PLANNED)[1:]:
                both = [c for c in cities if c in best["ears_c1"].index and c in best[rule].index]
                a, b = best[rule].loc[both], best["ears_c1"].loc[both]
                rows.append({"simulator": sim, "placement": placement, "comparison": "ceiling 1", "rule": rule, **cr.pooled(a.delay - b.delay),
                             "rate": a.false_alarms.mean(), "rate_ears_c1": b.false_alarms.mean(), "detected": a.detected.mean(), "detected_ears_c1": b.detected.mean()})
                v, f = cr.compare(cv, rule, "ears_c1", 1.0, "delay", cities)
                rows.append({"simulator": sim, "placement": placement, "comparison": "rate 1", "rule": rule, **cr.pooled(list(v.values())),
                             "rate": np.mean(f), "rate_ears_c1": np.mean(f), "detected": np.mean([cr.at(cv[rule, c], q, "detected") for c, q in zip(v, f)]),
                             "detected_ears_c1": np.mean([cr.at(cv["ears_c1", c], q, "detected") for c, q in zip(v, f)])})
                if rule in cr.OWN:
                    o = d[(d.rule == rule) & np.isclose(d.threshold, cr.OWN[rule])].set_index("city").loc[cities]
                    f = {c: min(max(o.false_alarms[c], cv["ears_c1", c][0].min()), cv["ears_c1", c][0].max()) for c in cities}
                    rows.append({"simulator": sim, "placement": placement, "comparison": "own count", "rule": rule,
                                 **cr.pooled([o.delay[c] - cr.at(cv["ears_c1", c], f[c], "delay") for c in cities]), "rate": o.false_alarms.mean(),
                                 "rate_ears_c1": np.mean(list(f.values())), "detected": o.detected.mean(),
                                 "detected_ears_c1": np.mean([cr.at(cv["ears_c1", c], f[c], "detected") for c in cities])})
    out = pd.DataFrame(rows)
    out.to_csv(cr.OUT / "placement.csv", index=False, float_format="%.6f")
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
