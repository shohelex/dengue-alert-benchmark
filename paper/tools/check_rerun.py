import sys
from pathlib import Path

import numpy as np
import pandas as pd

repo, root, arch = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo / "prototype"))
import aggregate_benchmark as ab

matched, amoc = ab.load(root)
n = matched.groupby("city")["seed"].nunique()
done = sorted(n[n == 100].index)
print("cities with all 100 seeds:", done, "| partial:", {c: int(k) for c, k in n.items() if k < 100})
matched, amoc = matched[matched["city"].isin(done)], amoc[amoc["city"].isin(done)]
tables = {
    "in_sample.csv": ab.in_sample(matched),
    "cross_fitted.csv": ab.cross_fitted(amoc, 1.0),
    "paired_vs_reference.csv": ab.paired_vs_reference(matched),
    "paired_vs_central_z.csv": ab.paired_vs_reference(matched, reference={"federated": "fed_central_z"}),
    "paired_cf_vs_reference.csv": ab.paired_cross_fitted(amoc, target=1.0),
    "paired_cf_vs_central_z.csv": ab.paired_cross_fitted(amoc, reference={"federated": "fed_central_z"}, target=1.0),
    "seeds_needed.csv": ab.seeds_needed(ab.in_sample(matched), 0.1),
}
all_ok = True
for name, mine in tables.items():
    a = pd.read_csv(arch / name)
    a = a[a["city"].isin(done)].reset_index(drop=True)
    tmp = root / f"_check_{name}"
    mine.to_csv(tmp, index=False)
    mine = pd.read_csv(tmp)
    tmp.unlink()
    keys = [c for c in ("family", "city", "rule", "reference") if c in a.columns]
    a = a.sort_values(keys).reset_index(drop=True)
    mine = mine.sort_values(keys).reset_index(drop=True)
    ok = list(a.columns) == list(mine.columns) and len(a) == len(mine)
    worst = 0.0
    if ok:
        for c in a.columns:
            if pd.api.types.is_numeric_dtype(a[c]) and pd.api.types.is_numeric_dtype(mine[c]):
                x, y = a[c].to_numpy(float), mine[c].to_numpy(float)
                same_nan = np.isnan(x) == np.isnan(y)
                ok &= bool(same_nan.all())
                f = ~np.isnan(x)
                if f.any():
                    rel = np.abs(x[f] - y[f]) / np.maximum(np.abs(x[f]), 1e-300)
                    worst = max(worst, float(np.where(x[f] == y[f], 0.0, rel).max()))
            else:
                ok &= bool((a[c].astype(str).to_numpy() == mine[c].astype(str).to_numpy()).all())
        ok &= worst < 1e-9
    all_ok &= ok
    print(f"{name}: {len(mine)} rows (archived {len(a)}), largest relative difference {worst:.2e}:", "MATCH" if ok else "MISMATCH")
print("ALL MATCH" if all_ok else "NOT ALL MATCH")
