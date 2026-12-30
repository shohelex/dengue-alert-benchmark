import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dengue_alerts import alerts, cellbench, realcheck, realdata

RULES = (("EARS C1, k = 3", 0, 3.0), ("EARS C1, k = 5.5", 0, 5.5), ("EARS C2", 2, 3.0), ("EARS C3", 2, 2.0))


def score(y, rule, lag):
    s = alerts._ears(y, lag, 3.0)
    if rule != "EARS C3":
        return s
    s = np.concatenate([[0, 0], np.maximum(s - 1, 0)])
    return s[2:] + s[1:-1] + s[:-2]


def audit(seasons, years, alarms, blind=0):
    n = np.zeros(4)
    for u, by in seasons.items():
        for y, a in by.items():
            if y in years:
                e = realcheck.evaluate_unit_season(alarms(u, y, a), realcheck.define_onset(a))
                n += [e["pre_onset_alarms"], max(e["pre_onset_weeks"] - blind, 0), e["epidemic"], bool(e["epidemic"] and e["detected"])]
    return {"false_alarms_per_year": 52 * n[0] / n[1], "epidemics": int(n[2]), "detected": 100 * n[3] / n[2]}


def main():
    r = realdata.recife_notifications().dropna(subset=["submitted_at"])
    r["week"] = cellbench._week_start(r.submitted_at).to_numpy()
    size = r.neighborhood.value_counts()
    units = sorted(size[size >= 200].index)
    grid = pd.MultiIndex.from_product([units, pd.date_range(r.week.min(), r.week.max(), freq="7D")], names=["unit", "week"])
    f = r[r.neighborhood.isin(units)].groupby(["neighborhood", "week"]).size().rename_axis(["unit", "week"]).reindex(grid, fill_value=0).astype(float).rename("value").reset_index()
    cut = lambda x: realcheck.season_arrays(x, start_month=9, max_missing=0)
    S, B = cut(f), realcheck.season_arrays(realcheck.weekly_estimate(realdata.epist_weekly(realdata.epist_district_daily())), start_month=1)
    rows = []
    for rule, lag, k in RULES:
        whole = cut(pd.concat([g.assign(value=score(g.value.to_numpy(), rule, lag)) for _, g in f.groupby("unit")]))
        plain = lambda u, y, a: score(a, rule, lag) > k
        for source, baseline, res in (("Recife neighbourhoods", "season", audit(S, range(2013, 2025), plain)),
                                      ("Recife neighbourhoods", "full", audit(S, range(2013, 2025), lambda u, y, a: whole[u][y] > k)),
                                      ("Districts", "season", audit(B, (2022, 2023, 2025), plain)),
                                      ("Districts", "blind weeks not at risk", audit(B, (2022, 2023, 2025), plain, lag + 7)),
                                      ("Districts 2025", "season", audit(B, (2025,), plain)),
                                      ("Districts 2025", "blind weeks not at risk", audit(B, (2025,), plain, lag + 7))):
            rows.append({"series": source, "rule": rule, "baseline": baseline, **res})
    d = pd.DataFrame(rows).sort_values(["series", "rule"], kind="stable")
    d.to_csv(Path(__file__).resolve().parent / "outputs" / "final" / "text_checks" / "realcheck_baseline.csv", index=False, float_format="%.4f")
    print(d.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
