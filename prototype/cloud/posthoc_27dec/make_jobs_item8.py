import sys, heapq, csv, collections
cells_csv, out_dir, workers = sys.argv[1], sys.argv[2], sys.argv[3:]
CITIES = ["dhaka_north", "dhaka_south", "gazipur", "narayanganj", "chattogram", "cumilla", "khulna", "rajshahi",
          "sylhet", "barishal", "rangpur", "mymensingh"]
n = collections.Counter(r["city"] for r in csv.DictReader(open(cells_csv)))
assert sorted(n) == sorted(CITIES)
PARTS = [("a", ["large_s20261021", "large_s20261022", "renewal_s7002", "renewal_s7003"]),
         ("b", ["renewal_s7002_ofi0.1239", "renewal_s7003_ofi0.1239"])]
w = [(s.split(":")[0], float(s.split(":")[1]), float(s.split(":")[2])) for s in workers]
mean_cost = 50 + sum(n.values()) / 12
heap = [(delay / 1.5 * mean_cost, i) for i, (_, slots, delay) in enumerate(w)]; heapq.heapify(heap)
lists = collections.defaultdict(list); total = 0
for part, datas in PARTS:
    jobs = []
    for data in datas:
        for s in range(1001, 1101):
            for c in CITIES:
                out = f"dengue_alerts_posthoc/runs/A_main_eps1.5/{data}/seed_{s}"
                cmd = (f"$PY -I prototype/run_benchmark_counted.py ~/dengue_alerts_posthoc/data/{data} ~/{out} --cities {c} --seed {s} "
                       f"--thin --cells-per-outbreak 5 --epsilon 1.5 --status 'post hoc (design item 8): A_main_eps1.5, {data} (university VM 2026-12-27)'")
                jobs.append((50 + n[c], s, CITIES.index(c), data, f"{out}/manifest_{c}.json\t{out}/logs/{c}.log\t{cmd}"))
    assert len(jobs) == 1200 * len(datas) and len({j[4] for j in jobs}) == len(jobs)
    total += len(jobs)
    part_lists = collections.defaultdict(list)
    for j in sorted(jobs, key=lambda j: -j[0]):
        load, i = heapq.heappop(heap); part_lists[i].append(j); heapq.heappush(heap, (load + j[0] / w[i][1], i))
    for i in part_lists: lists[i] += sorted(part_lists[i], key=lambda j: (j[1], j[3], -j[0]))
for i, (name, slots, delay) in enumerate(w):
    js = lists[i]
    open(f"{out_dir}/jobs8_{name}.txt", "w", newline="\n").write("".join(j[4] + "\n" for j in js))
    print(name, f"{slots:g} effective slots, delay {delay:g} min: {len(js)} jobs", collections.Counter(j[3] for j in js).most_common())
assert sum(len(v) for v in lists.values()) == total == 7200
