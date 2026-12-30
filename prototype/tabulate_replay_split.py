import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dengue_alerts import realdata, replay

FINAL = HERE / "outputs" / "final"
K = {"hospital": 5.0, "all notifications": 4.0}


def main():
    c = replay.prepare_cases(realdata.recife_notifications(), 6)
    weeks, seasons = int(c.notified_day.max() // 7 + 60), replay.season_starts(list(range(2013, 2025)))
    on = replay.onsets(replay.weekly_counts(c.loc[c.dengue, "onset_day"], c.loc[c.dengue, "zone"], 6, weeks), seasons)
    on_all = {k: v for k, v in on.items() if k[0] < 6}
    on = {k: v for k, v in on_all.items() if v is not None}

    def score(x, day):
        z = replay.z_scores(replay.weekly_counts(x[day].astype(int), x.zone, 6, weeks), seasons)
        lags, rate = replay.score_stream({q: z[q] for q in on_all}, on_all)
        return pd.DataFrame(lags).loc[list(on)], pd.Series(rate)

    by_k, rate = score(c[c.hospital_day.notna()], "hospital_day")
    by_k_all, rate_all = score(c, "notified_day")
    hospital, notified = by_k[K["hospital"]], by_k_all[K["all notifications"]]
    seen = hospital <= replay.LATE
    d = pd.read_csv(FINAL / "side" / "replay" / "lead_detail.csv")
    detail = d[d.level == "zones"]
    d = detail[detail.comparator == "hospital"]
    d = d.assign(seen=[bool(seen[(u, s)]) for u, s in zip(d.unit, d.season)])
    rows = []
    for (scenario, p), g in d.groupby(["scenario", "participation"]):
        for name, x in (("all", g), ("hospital detected", g[g.seen]), ("hospital missed", g[~g.seen])):
            rows.append({"stream": scenario, "participation": p, "epidemics": name, "n": len(x), "lead_weeks": x.lead.mean(), "ahead": int((x.lead > 0).sum())})
    lead = hospital - notified
    for name, x in (("all", lead), ("hospital detected", lead[seen]), ("hospital missed", lead[~seen])):
        rows.append({"stream": "all notifications", "participation": 1.0, "epidemics": name, "n": len(x), "lead_weeks": x.mean(), "ahead": int((x > 0).sum()),
                     "missed_by_stream": int((notified[x.index] > replay.LATE).sum())})
    pd.DataFrame(rows).to_csv(FINAL / "common_rate" / "recife_split.csv", index=False, float_format="%.6f")
    planned = pd.read_csv(FINAL / "side" / "replay" / "lead_by_participation.csv")
    planned = planned[planned.level == "zones"]
    rows, curves, rng = [], [], np.random.default_rng(3001)
    for name, table, fa, chosen in (("hospital", by_k, rate, hospital), ("notified", by_k_all, rate_all, notified)):
        curves.append(pd.DataFrame({"comparator": name, "k": fa.index, "false_alarms_per_zone_year": fa.to_numpy(),
                                    "missed": (table > replay.LATE).sum().to_numpy(), "mean_lag_weeks": table.mean().to_numpy()}))
        for _, q in planned[planned.comparator == name].iterrows():
            f = q.false_alarms_per_unit_year
            k0 = max(k for k in fa.index if fa[k] >= f)
            k1 = min(k for k in fa.index if fa[k] <= f)
            w = 0.0 if fa[k0] == fa[k1] else (f - fa[k1]) / (fa[k0] - fa[k1])
            at_rate = w * table[k0] + (1 - w) * table[k1]
            g = detail[(detail.comparator == name) & (detail.scenario == q.scenario) & (detail.participation == q.participation)]
            assert abs(g.lead.mean() - q.lead_weeks) < 1e-9 and len(g) == q.epidemics
            shift = [at_rate[(u, s)] - chosen[(u, s)] for u, s in zip(g.unit, g.season)]
            mean, lo, hi = replay.bootstrap_mean(g.assign(lead=g.lead + shift), rng)
            rows.append({"comparator": name, "stream": q.scenario, "participation": q.participation, "false_alarms_per_zone_year": f,
                         "k_low": k0, "k_high": k1, "lead_planned": q.lead_weeks, "lead_common_rate": mean, "ci_low": lo, "ci_high": hi})
    pd.concat(curves).to_csv(FINAL / "common_rate" / "recife_comparator_curves.csv", index=False, float_format="%.6f")
    pd.DataFrame(rows).to_csv(FINAL / "common_rate" / "recife_common_rate.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    main()
