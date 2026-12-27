import argparse
from pathlib import Path

import pandas as pd

DATASETS = {
    "simulator 1": {0.0: "large_gradient_x0", 0.5: "large_gradient_x0.5", 1.0: "large", 2.0: "large_gradient_x2"},
    "simulator 2": {0.0: "renewal_gradient_x0", 0.5: "renewal_gradient_x0.5", 1.0: "renewal", 2.0: "renewal_gradient_x2"},
}
FIXED = ["ears_c1", "ears_c1_k5", "rt_growth_q99", "fixed_count_10", "iedcr_500m_14d"]
MATCHED = ["ears_c1", "rt_growth", "fixed_count_7d", "iedcr_500m_14d"]


def load(folder):
    gap = pd.read_csv(folder / "gap_low_minus_high.csv").set_index("rule")
    by = pd.read_csv(folder / "by_ses_tertile.csv").set_index(["rule", "ses"])
    return gap, by


def rows_for(root, onset):
    out = []
    for sim, runs in DATASETS.items():
        for mult, data in runs.items():
            base = root / f"equity_{data}_{onset}"
            if not base.exists():
                continue
            for kind, folder, rules in (("as audited", base, FIXED), ("one false-alarm rate", base / "matched", MATCHED)):
                gap, by = load(folder)
                thr = pd.read_csv(folder / "thresholds.csv") if (folder / "thresholds.csv").exists() else None
                for rule in rules:
                    g = gap.loc[rule]
                    row = {"simulator": sim, "audit": kind, "rule": rule, "gradient_multiplier": mult, "dataset": data,
                           "epidemics_low": int(by.loc[(rule, "low"), "epidemics"]),
                           "epidemics_high": int(by.loc[(rule, "high"), "epidemics"]),
                           "detected_low": g["detected_low"], "detected_high": g["detected_high"],
                           "gap": g["gap_low_minus_high"], "se_cell_year": g["gap_se_cell_year"],
                           "lo": g["gap_low_minus_high"] - 1.96 * g["gap_se_cell_year"],
                           "hi": g["gap_low_minus_high"] + 1.96 * g["gap_se_cell_year"],
                           "year_clusters": int(g["year_clusters"]),
                           **{f"false_alarms_{t}": by.loc[(rule, t), "pre_onset_false_alarms_per_cell_year"]
                              for t in ("low", "middle", "high")},
                           "reports_per_true_case_low": by.loc[(rule, "low"), "reports_per_true_case"],
                           "reports_per_true_case_high": by.loc[(rule, "high"), "reports_per_true_case"]}
                    if thr is not None:
                        t = thr[thr["rule"] == rule]
                        row.update({"threshold_min": t["threshold"].min(), "threshold_max": t["threshold"].max(),
                                    "achieved_rate_min": t["pre_onset_false_alarms_per_cell_year"].min(),
                                    "achieved_rate_max": t["pre_onset_false_alarms_per_cell_year"].max(),
                                    "cities_at_grid_end": int(t["at_grid_end"].sum())})
                    out.append(row)
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--onset", default="threshold", choices=["threshold", "changepoint"])
    a = ap.parse_args()
    root = Path(a.root)
    df = rows_for(root, a.onset)
    if df.empty:
        raise SystemExit(f"no audits found under {root}")
    name = "gradient_sweep.csv" if a.onset == "threshold" else f"gradient_sweep_{a.onset}.csv"
    df.to_csv(root / name, index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 400)
    for (sim, kind), g in df.groupby(["simulator", "audit"], sort=False):
        print(f"\n== {sim}, {kind} (onset: {a.onset}); gap = poorest third minus richest third, percentage points")
        for rule, r in g.groupby("rule", sort=False):
            print(f"  {rule}")
            for x in r.itertuples():
                extra = ""
                if kind != "as audited":
                    extra = (f" | threshold {x.threshold_min:g}-{x.threshold_max:g}, achieved rate "
                             f"{x.achieved_rate_min:.2f}-{x.achieved_rate_max:.2f}, cities at grid end {x.cities_at_grid_end}")
                print(f"    x{x.gradient_multiplier:<3g} detected low {100 * x.detected_low:5.1f}%  high {100 * x.detected_high:5.1f}%  "
                      f"gap {100 * x.gap:+6.1f} [{100 * x.lo:+6.1f}, {100 * x.hi:+6.1f}]  "
                      f"false alarms low/middle/high {x.false_alarms_low:.2f}/{x.false_alarms_middle:.2f}/{x.false_alarms_high:.2f}{extra}")
    print(f"\nwrote {root / name}")


if __name__ == "__main__":
    main()
