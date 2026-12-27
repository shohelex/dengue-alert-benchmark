# Runs of design items 7 and 8 on the university VMs (27 December 2026)

The designs are items 7 and 8 of `../README.md`; what was run, when, and what failed is in
`prototype/outputs/final/posthoc_laptop/RUN_LOG.md`. These are the scripts that ran them, kept so that the runs can be
checked and repeated. Host names, addresses and keys are not part of this folder.

| File | What it does |
|---|---|
| `gen_sim1.sh` | On a VM: regenerate the first simulator's planned dataset (`large`) and item 7's (`large_ofi0.1453`). |
| `gen8_sim1.sh` | On a VM: generate item 8's first-simulator datasets (`large_s20261021`, `large_s20261022`). |
| `make_jobs_item7.py`, `make_jobs_item8.py` | Write the job lists (family A, 1,200 jobs per dataset) and deal them to the VMs. |
| `worker_vm.sh` | On a VM: run a job list in parallel; a job is skipped when its manifest exists, waits for free memory, and is listed in `failed/` when it fails. |
| `jobs8_lists.txt` | Line counts and MD5 of item 8's seven job lists as run, after the rebalancing of 19:54-19:55, and the check that together they hold each of the 7,200 jobs once. |

Each job runs `prototype/run_benchmark_counted.py` with the planned arguments of family A. The outputs were aggregated
on the laptop with `prototype/aggregate_benchmark.py` and `prototype/tabulate_amoc.py` into
`prototype/outputs/final/posthoc_laptop/` (`sim1_large*`, `rep_*`, `amoc/*`).
