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

## Post hoc outputs of 21 December 2026 (not in the analysis plan)

| Folder or file | What |
|---|---|
| `A_main_eps1.5/fixed_counts.csv`, `fixed_counts_by_city.csv` | The cluster rules at their own counts (IEDCR rule at 3 cases, Singapore rule at 2) against EARS C1 at the ceiling and EARS C1 allowed the rule's false-alarm rate, from the per-seed outputs (`prototype/tabulate_fixed_counts.py`) |
| `side_gradient/equity_<dataset>_<onset>` | Equity audit with the income gradient of reporting at 0, 0.5, 1 and 2 times its value (`large` and `renewal` are 1, the planned runs); `matched/` holds the same audit with each rule at the threshold closest to one false alarm per cell-year in each city |
| `side_gradient/gradient_sweep.csv`, `gradient_sweep_changepoint.csv` | Summary tables for the two onset definitions (`prototype/tabulate_gradient_sweep.py`) |
| `side_gradient/logs`, `side_gradient/status` | Logs and exit status of the 16 audits |

The design of the gradient runs was fixed before they were made (`prototype/cloud/README.md`). They ran on four of the
VMs with the code of commit `4e59f36`. Checksums of the six new datasets and of the unchanged latent tables:
`prototype/cloud/data_checksums_gradient.md5`.

## Post hoc outputs of 26 and 27 December 2026 (not in the analysis plan)

All in `posthoc_laptop/`. The designs are items 0 to 8 of `prototype/cloud/README.md`, each fixed before its results;
`RUN_LOG.md` records every step with its time and checksums.

| Folder or file | What |
|---|---|
| `RESULTS_amoc.md`, `amoc/<dataset>` | AMOC curves, four ceilings on false alarms (0.25, 0.5, 1 and 2 per cell-year) and alert workload, per dataset (`prototype/tabulate_amoc.py`, `prototype/plot_amoc.py`) |
| `RESULTS_equity_chance.md`, `equity_audits/`, `equity_chance/` | Equity audits rerun with the alarms kept, and the equity gap corrected for detection by chance (`prototype/run_equity_alarms.py`, `prototype/tabulate_equity_chance.py`) |
| `RESULTS_dengue_share.md`, `dengue_share/` | Second simulator at 37% of case reports dengue (item 5; dataset `renewal_ofi0.1239`) |
| `RESULTS_dengue_share_gradient.md`, `dengue_share_ofi0.0854/`, `dengue_share_ofi0.1697/` | Second simulator at 46% and 30% (item 6) |
| `RESULTS_sim1_mirror.md`, `sim1_large/`, `sim1_large_ofi0.1453/` | First simulator regenerated, and at 54% (item 7) |
| `RESULTS_replication.md`, `rep_<dataset>/` | Two new datasets of each simulator, and the second's at 37% (item 8) |
| `data_checksums_laptop.md5`, `data_checks_against_vms.txt` | The reproduction check of the datasets on 26 December |

The folders other than `amoc/` and `equity_*` hold the tables of `prototype/aggregate_benchmark.py` for family A on each
dataset. Checksums of the new datasets: `prototype/cloud/data_checksums_posthoc.md5`. The readings fixed in the designs
are applied by `paper/tools/outcome_ofi.py` (item 5) and `outcome_item6.py` to `outcome_item8.py`, and the reports of
items 6 to 8 are written by `paper/tools/write_results6.py` to `write_results8.py`, all with the pooling over cities of
`paper/tools/make_results.py`. The per-seed outputs of these runs are kept outside git.
