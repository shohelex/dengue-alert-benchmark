import argparse
import heapq
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CITIES = ["dhaka_north", "dhaka_south", "gazipur", "narayanganj", "chattogram", "cumilla", "khulna", "rajshahi",
          "sylhet", "barishal", "rangpur", "mymensingh"]
SEEDS = range(1001, 1101)
GENERATORS = {"denguesim": "large", "renewal": "renewal"}


def families():
    out = []
    for gen, data in GENERATORS.items():
        out.append(("A_main_eps1.5", gen, data, "--epsilon 1.5", 1.0))
        for eps in ("0.5", "5"):
            out.append((f"B_budget_eps{eps}", gen, data, f"--epsilon {eps} --only-federated", 0.15))
        for m in ("saturation", "drift", "delay"):
            out.append((f"C_misspec_{m}", gen, data, f"--epsilon 1.5 --misspec {m}", 1.0))
    out.append(("D_leakage_2019_2023", "denguesim", "large_2019_2023", "--epsilon 1.5", 1.0))
    return out


def jobs(cells_per_city):
    rows = []
    for fam, gen, data, extra, factor in families():
        for seed in SEEDS:
            for city in CITIES:
                out = f"runs/{fam}/{gen}/seed_{seed}"
                cmd = (f"python -I prototype/run_benchmark.py ~/dengue_alerts_data/{data} ~/{out} --cities {city} --seed {seed} "
                       f"--thin --cells-per-outbreak 5 {extra} --status 'final: {fam}, {gen}'")
                rows.append((factor * (50 + cells_per_city[city]), f"{out}/manifest_{city}.json",
                             f"{out}/logs/{city}.log", cmd))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--workers", nargs="+", required=True, help="name:slots")
    a = ap.parse_args()
    cells = pd.read_csv(ROOT / "data" / "synthetic" / "large" / "cells.csv").groupby("city").size().to_dict()
    workers = [(w.split(":")[0], int(w.split(":")[1])) for w in a.workers]
    heap = [(0.0, i) for i in range(len(workers))]
    assigned = {name: [] for name, _ in workers}
    load = [0.0] * len(workers)
    for cost, marker, log, cmd in sorted(jobs(cells), key=lambda r: -r[0]):
        _, i = heapq.heappop(heap)
        assigned[workers[i][0]].append(f"{marker}\t{log}\t{cmd}")
        load[i] += cost
        heapq.heappush(heap, (load[i] / workers[i][1], i))
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for (name, slots), i in zip(workers, range(len(workers))):
        (out / f"jobs_{name}.txt").write_text("\n".join(assigned[name]) + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: {len(assigned[name])} jobs, {slots} slots, load per slot {load[i] / slots:,.0f}")


if __name__ == "__main__":
    main()
