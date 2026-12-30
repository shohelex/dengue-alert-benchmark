import sys
from pathlib import Path

import numpy as np
import pandas as pd

import tabulate_common_rate as cr

WEEKS = 7
KEEP = ["ears_c1", "ears_c2", "ears_c3", "historical_limits", "nb_percentile_90", "farrington_like", "noufaily_improved_farrington",
        "fixed_count_10", "iedcr_500m_14d", "nea_150m_14d"]


def main(runs):
    rows = []
    for ds, sim in (("large", 1), ("renewal", 2)):
        files = sorted((Path(runs) / ds).glob("seed_*/*/defaults.csv"))
        assert len(files) == 1200, (ds, len(files))
        d = pd.concat([pd.read_csv(f).query("size == 'all'").assign(city=f.parent.name) for f in files])
        d["delay"] = d.sensitivity * d.mean_delay.fillna(0) + (1 - d.sensitivity) * WEEKS
        m = d.groupby(["detector", "city"])[["sensitivity", "ppv", "false_alarms_per_cell_year", "delay"]].mean()
        a = pd.read_csv(cr.ROOT / "posthoc_laptop" / "amoc" / ds / "amoc_by_city.csv")
        c1 = {c: cr.curve(g, "false_alarms_per_cell_year", ["mean_delay_penalised"]) for c, g in a[a.rule == "ears_c1"].groupby("city")}
        for det in KEEP:
            g = m.loc[det]
            f = {c: min(max(v, c1[c][0].min()), c1[c][0].max()) for c, v in g.false_alarms_per_cell_year.items()}
            v = [g.delay[c] - cr.at(c1[c], f[c], "mean_delay_penalised") for c in g.index]
            rows.append({"simulator": sim, "detector": det, **g.mean().to_dict(), **cr.pooled(v),
                         "cities_off_rate": sum(abs(f[c] - g.false_alarms_per_cell_year[c]) > 1e-9 for c in g.index)})
    out = pd.DataFrame(rows)
    out.to_csv(cr.ROOT / "text_checks" / "default_detectors.csv", index=False, float_format="%.6f")
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1])
