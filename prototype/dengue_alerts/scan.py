import h3
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.special import xlogy


def _prepare(counts, max_rings, max_weeks):
    if int(max_weeks) < 1 or int(max_rings) < 0:
        raise ValueError("need max_weeks >= 1 and max_rings >= 0")
    df = counts[["h3_cell", "week", "count"]].dropna(subset=["h3_cell", "week"])
    cells = pd.Index(pd.unique(df["h3_cell"]))
    weeks = pd.Index(pd.unique(df["week"])).sort_values()
    n = (df.pivot_table(index="h3_cell", columns="week", values="count", aggfunc="sum", fill_value=0)
         .reindex(index=cells, columns=weeks, fill_value=0).to_numpy())
    n = np.rint(n).astype(np.int64)
    if (n < 0).any():
        raise ValueError("counts must be non-negative")
    max_weeks = int(min(max_weeks, len(weeks)))
    idx = {c: i for i, c in enumerate(cells)}
    seen, rows, cols, zones = set(), [], [], []
    for i, c in enumerate(cells):
        for r in range(max_rings + 1):
            members = tuple(sorted(idx[x] for x in h3.grid_disk(c, r) if x in idx))
            if members in seen:
                continue
            seen.add(members)
            rows.extend([len(zones)] * len(members))
            cols.extend(members)
            zones.append((i, r, members))
    m = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(zones), len(cells)))
    return cells, weeks, n, m, zones, max_weeks


def _recent(n_recent):
    return np.cumsum(n_recent, axis=1).astype(float)


def _llr(obs, exp, total):
    with np.errstate(divide="ignore", invalid="ignore"):
        rest = total - obs
        llr = xlogy(obs, obs / exp) + xlogy(rest, rest / (total - exp))
    return np.where((obs > exp) & np.isfinite(llr), llr, 0.0)


def _null_max(n, m, max_weeks, n_perm, rng):
    total = n.sum()
    n_cell = n.sum(axis=1)
    n_week_recent = n[:, ::-1][:, :max_weeks].sum(axis=0)
    exp = np.outer(m @ n_cell, np.cumsum(n_week_recent)) / total
    out = np.empty(n_perm)
    for b in range(n_perm):
        remaining = n_cell.copy()
        x = np.empty((n.shape[0], max_weeks), np.int64)
        for k in range(max_weeks):
            draw = rng.multivariate_hypergeometric(remaining, int(n_week_recent[k]))
            x[:, k] = draw
            remaining -= draw
        out[b] = _llr(m @ _recent(x), exp, total).max()
    return out


def _scan(counts, max_rings, max_weeks, n_perm, seed):
    cells, weeks, n, m, zones, max_weeks = _prepare(counts, max_rings, max_weeks)
    total = n.sum()
    if total == 0:
        raise ValueError("no cases to scan")
    n_cell = n.sum(axis=1)
    recent = n[:, ::-1][:, :max_weeks]
    obs = m @ _recent(recent)
    exp = np.outer(m @ n_cell, np.cumsum(recent.sum(axis=0))) / total
    llr = _llr(obs, exp, total)
    null = _null_max(n, m, max_weeks, n_perm, np.random.default_rng(seed)) if n_perm > 0 else np.empty(0)
    return cells, weeks, zones, obs, exp, llr, null


def _describe(cells, weeks, zones, obs, exp, llr, null, z, w):
    i, r, members = zones[z]
    stat = float(llr[z, w])
    p = float((1 + (null >= stat).sum()) / (null.size + 1)) if null.size else float("nan")
    return {
        "cells": [cells[j] for j in members],
        "centre": cells[i],
        "rings": int(r),
        "start_week": weeks[len(weeks) - 1 - w],
        "end_week": weeks[-1],
        "observed": float(obs[z, w]),
        "expected": float(exp[z, w]),
        "llr": stat,
        "p_value": p,
    }


def space_time_permutation_scan(counts, max_rings=2, max_weeks=4, n_perm=99, seed=0):
    cells, weeks, zones, obs, exp, llr, null = _scan(counts, max_rings, max_weeks, n_perm, seed)
    z, w = np.unravel_index(np.argmax(llr), llr.shape)
    return _describe(cells, weeks, zones, obs, exp, llr, null, z, w)


def top_clusters(counts, k=5, max_rings=2, max_weeks=4, n_perm=99, seed=0, min_llr=0.0):
    cells, weeks, zones, obs, exp, llr, null = _scan(counts, max_rings, max_weeks, n_perm, seed)
    best_w = llr.argmax(axis=1)
    best = llr[np.arange(llr.shape[0]), best_w]
    used, out = set(), []
    for z in np.argsort(-best, kind="stable"):
        if len(out) >= k or best[z] <= min_llr:
            break
        members = set(zones[z][2])
        if members & used:
            continue
        used |= members
        out.append(_describe(cells, weeks, zones, obs, exp, llr, null, z, best_w[z]))
    return out
