import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import numpy as np
import pandas as pd
import pytest

from dengue_alerts import scan

CENTRE = h3.latlng_to_cell(23.78, 90.40, 8)


def grid(rings=6):
    return sorted(h3.grid_disk(CENTRE, rings))


def background(cells, weeks, rng, lam=1.0):
    rate = lam * rng.gamma(2.0, 0.5, len(cells))
    y = rng.poisson(np.outer(rate, np.ones(weeks)))
    return pd.DataFrame({"h3_cell": np.repeat(cells, weeks), "week": np.tile(np.arange(weeks), len(cells)),
                         "count": y.ravel()})


def plant(df, cells, weeks, extra):
    df = df.copy()
    sel = df["h3_cell"].isin(cells) & df["week"].isin(weeks)
    df.loc[sel, "count"] += extra
    return df


def test_llr_matches_formula():
    obs, exp, total = np.array([10.0, 2.0]), np.array([4.0, 3.0]), 50.0
    llr = scan._llr(obs, exp, total)
    want = 10 * np.log(10 / 4) + 40 * np.log(40 / 46)
    assert np.isclose(llr[0], want)
    assert llr[1] == 0


def test_planted_cluster_is_found():
    rng = np.random.default_rng(1)
    cells = grid(6)
    df = background(cells, 30, rng)
    hot = sorted(h3.grid_disk(cells[40], 1))
    df = plant(df, hot, [27, 28, 29], 4)
    res = scan.space_time_permutation_scan(df, max_rings=2, max_weeks=4, n_perm=99, seed=0)
    assert res["p_value"] <= 0.05
    assert res["end_week"] == 29
    assert res["start_week"] in (26, 27, 28)
    assert len(set(res["cells"]) & set(hot)) >= 4
    assert res["observed"] > res["expected"]


def test_no_cluster_gives_large_p_values():
    ps = []
    for s in range(5):
        rng = np.random.default_rng(100 + s)
        df = background(grid(4), 20, rng)
        ps.append(scan.space_time_permutation_scan(df, max_rings=1, max_weeks=3, n_perm=49, seed=s)["p_value"])
    assert np.median(ps) > 0.2
    assert sum(p <= 0.05 for p in ps) <= 1


def test_p_value_is_reproducible_with_seed():
    df = background(grid(3), 12, np.random.default_rng(3))
    a = scan.space_time_permutation_scan(df, max_rings=1, n_perm=19, seed=7)
    b = scan.space_time_permutation_scan(df, max_rings=1, n_perm=19, seed=7)
    assert a == b
    assert 1 / 20 <= a["p_value"] <= 1


def test_top_clusters_do_not_overlap():
    rng = np.random.default_rng(2)
    cells = grid(6)
    df = background(cells, 26, rng)
    hot1 = sorted(h3.grid_disk(cells[10], 1))
    far = max(cells, key=lambda c: h3.grid_distance(c, cells[10]))
    hot2 = sorted(h3.grid_disk(far, 1))
    df = plant(plant(df, hot1, [24, 25], 5), hot2, [25], 6)
    out = scan.top_clusters(df, k=3, max_rings=1, max_weeks=3, n_perm=49, seed=0)
    assert 2 <= len(out) <= 3
    assert out[0]["llr"] >= out[1]["llr"]
    seen = set()
    for c in out:
        assert not (set(c["cells"]) & seen)
        seen |= set(c["cells"])
    found = [c for c in out[:2] if c["p_value"] <= 0.05]
    assert len(found) == 2
    assert {out[0]["centre"], out[1]["centre"]} & set(hot1)
    assert {out[0]["centre"], out[1]["centre"]} & set(hot2)


def test_edge_cases():
    cells = grid(2)
    df = background(cells, 8, np.random.default_rng(5))
    with pytest.raises(ValueError):
        scan.space_time_permutation_scan(df.iloc[:0], n_perm=9)
    with pytest.raises(ValueError):
        scan.space_time_permutation_scan(df.assign(count=0), n_perm=9)
    with pytest.raises(ValueError):
        scan.space_time_permutation_scan(df, max_weeks=0, n_perm=9)
    bad = pd.concat([df, pd.DataFrame({"h3_cell": [cells[0], None], "week": [np.nan, 3], "count": [9, 9]})])
    ref = scan.space_time_permutation_scan(df, max_rings=1, n_perm=9, seed=1)
    got = scan.space_time_permutation_scan(bad, max_rings=1, n_perm=9, seed=1)
    assert got == ref and got["end_week"] == 7
    one = scan.space_time_permutation_scan(df[df["week"] == 7], n_perm=9)
    assert one["llr"] == 0 and one["p_value"] == 1


def test_300_cells_52_weeks_runs_fast():
    rng = np.random.default_rng(4)
    cells = sorted(h3.grid_disk(CENTRE, 10))[:300]
    df = background(cells, 52, rng, lam=3.0)
    t0 = time.perf_counter()
    res = scan.space_time_permutation_scan(df, max_rings=2, max_weeks=4, n_perm=99, seed=0)
    assert time.perf_counter() - t0 < 30
    assert 0 < res["p_value"] <= 1
