import sys, heapq, csv, collections
cells_csv, out_dir, workers = sys.argv[1], sys.argv[2], sys.argv[3:]
CITIES = ["dhaka_north", "dhaka_south", "gazipur", "narayanganj", "chattogram", "cumilla", "khulna", "rajshahi",
          "sylhet", "barishal", "rangpur", "mymensingh"]
n = collections.Counter(r["city"] for r in csv.DictReader(open(cells_csv)))
assert sorted(n) == sorted(CITIES)
jobs = []
for data in ("large", "large_ofi0.1453"):
    for s in range(1001, 1101):
        for c in CITIES:
            out = f"dengue_alerts_posthoc/runs/A_main_eps1.5/{data}/seed_{s}"
            cmd = (f"$PY -I prototype/run_benchmark_counted.py ~/dengue_alerts_posthoc/data/{data} ~/{out} --cities {c} --seed {s} "
                   f"--thin --cells-per-outbreak 5 --epsilon 1.5 --status 'post hoc (design item 7): A_main_eps1.5, {data} (university VM 2026-12-27)'")
            jobs.append((50 + n[c], s, CITIES.index(c), data, f"{out}/manifest_{c}.json\t{out}/logs/{c}.log\t{cmd}"))
assert len(jobs) == 2400 and len({j[4] for j in jobs}) == 2400
w = []
for spec in workers:
    name, slots, *d = spec.split(":"); w.append((name, int(slots), float(d[0]) if d else 0.0))
mean_cost = sum(j[0] for j in jobs) / len(jobs)
heap = [(delay / 1.5 * mean_cost, i) for i, (_, slots, delay) in enumerate(w)]
heap = [(load, i) for load, i in heap]; heapq.heapify(heap)
lists = collections.defaultdict(list)
for j in sorted(jobs, key=lambda j: -j[0]):
    load, i = heapq.heappop(heap); lists[i].append(j); heapq.heappush(heap, (load + j[0] / w[i][1], i))
for i, (name, slots, delay) in enumerate(w):
    js = sorted(lists[i], key=lambda j: (j[1], j[3], -j[0]))
    open(f"{out_dir}/jobs7_{name}.txt", "w").write("".join(j[4] + "\n" for j in js))
    print(name, slots, "slots, delay", delay, "min:", len(js), "jobs, work per slot", round(sum(j[0] for j in js) / slots / mean_cost * 1.5 + delay), "min")
assert sum(len(v) for v in lists.values()) == 2400
