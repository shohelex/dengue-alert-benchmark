# Final runs (analysis plan fixed before the runs)

Run on seven university VMs on 11 November 2026 with the code of commit `b1a682e` (every per-city manifest records it);
aggregated with the code of `912acfa`. Seeds 1001-1100, all twelve cities, both generators unless stated.

| Folder | What |
|---|---|
| `A_main_eps1.5/<generator>` | Main benchmark (RQ1; RQ4 at a season budget of 3) |
| `B_budget_eps0.5`, `B_budget_eps5` | Privacy budgets 1 and 10 per season, facility stream only (RQ4) |
| `C_misspec_<scenario>` | Misspecified reporting; `transferred.csv` uses thresholds chosen on family A |
| `D_leakage_2019_2023/denguesim` | Run calibrated to 2019-2023; source of `transfer_thresholds.json` |
| `realcheck_threshold`, `realcheck_changepoint` | Real-data checks with the transferred thresholds (EARS C1 k = 5.5, Rt q = 0.99), two onset definitions |
| `side/equity_<generator>_<onset>` | Equity audit (RQ3), two-way clustered errors |
| `side/replay` | Recife replay (RQ2), 1,000 replicates, seed 3001 |
| `side/attacks` | Attack tests, denguesim, seed 5001 |

Each benchmark folder holds `in_sample.csv`, `cross_fitted.csv` (primary), `paired_vs_reference.csv`,
`paired_vs_central_z.csv` (RQ4), `seeds_needed.csv` and `summary.md`. The 15,600 per-seed, per-city outputs are in
`prototype/outputs/final_raw/final_runs_raw.tgz` (83 MB, MD5 `cf3630ab03b504449d464d7312e3aab0`), kept outside git.
Generator data checksums: `prototype/cloud/data_checksums.md5`.
