# Share of case reports that are dengue: the second simulator at four shares (post hoc, 26-27 December 2026)

Design: `prototype/cloud/README.md`, item 6, added at 22:56 on 26 December after the result of
item 5 and before its own code and runs; committed in `d223167` before the runs (SHA-256 of the item in `RUN_LOG.md`;
rechecked, unchanged). Second simulator only. Tables generated from the CSV files with the paper's pooling over cities
(`paper/tools/make_results.py`) and `tabulate_amoc.py`; only the realised shares and run facts are quoted from
`RUN_LOG.md`. The intervals are Monte Carlo intervals over the 100 seeds of one simulated dataset per share; they do
not cover the variation between datasets, or uncertainty about the simulator.

## Run

- Datasets `renewal_ofi0.0854` and `renewal_ofi0.1697` (seed 7001; other febrile illness 0.0854 and 0.1697 per
  person-year): realised 46.1% of 261,643 case reports dengue (citizen stream 13.8%, facility 81.8%) and 30.1% of
  401,448 (7.6%, 69.1%); `latent_cell_week` and `cells.csv` equal to the final run's (`RUN_LOG.md`, 22:58).
- Family A, 1,200 jobs per dataset, `run_benchmark_counted.py` of `b1a682e`: 364 jobs of `renewal_ofi0.0854` on the
  laptop (26-27 December), the other 2,036 on the four large university VMs (27 December, 17:27-18:29); a VM rerun of
  two laptop jobs was byte-identical. None failed; no error or warning in the job logs; 9,600 output files per
  dataset; the manifests carry commit `b1a682e` and the item 6 status label.
- `aggregate_benchmark.py` -> `dengue_share_ofi0.0854/`, `dengue_share_ofi0.1697/`; `tabulate_amoc.py` ->
  `amoc/renewal_ofi0.0854/`, `amoc/renewal_ofi0.1697/`. At the ceiling of 1 the second equals the paper's pooling of the
  first (13 paired differences each, largest relative difference 0). An independent recomputation with the csv
  module only gave the same pooled differences and intervals.

## Outcome at the planned ceiling (1 false alarm per cell-year)

Each cell: paired cross-fitted difference in penalised delay against EARS C1, weeks [95% interval]; cities slower/faster
(own interval excludes zero). Second line: the rule's delay; sensitivity; false alarms per cell-year.

| Share of case reports that are dengue | Count in 7 days | Count in 14 days | EARS C1 |
|---|---|---|---|
| 54.8% (`renewal`) | -0.38 [-0.40, -0.35]; 4/8<br>3.07; 0.73; 0.55 | -0.09 [-0.12, -0.06]; 3/8<br>3.36; 0.70; 0.58 | reference<br>3.45; 0.65; 0.25 |
| 46.1% (`renewal_ofi0.0854`) | +0.22 [+0.19, +0.25]; 5/7<br>3.50; 0.66; 0.50 | +0.10 [+0.07, +0.14]; 4/8<br>3.39; 0.69; 0.75 | reference<br>3.28; 0.68; 0.34 |
| 37.1% (`renewal_ofi0.1239`) | +1.10 [+1.07, +1.14]; 8/4<br>4.06; 0.56; 0.42 | +1.09 [+1.05, +1.13]; 7/5<br>4.05; 0.57; 0.63 | reference<br>2.96; 0.73; 0.52 |
| 30.1% (`renewal_ofi0.1697`) | +0.90 [+0.86, +0.93]; 6/5<br>3.77; 0.60; 0.67 | +1.36 [+1.32, +1.39]; 7/5<br>4.23; 0.54; 0.67 | reference<br>2.87; 0.75; 0.57 |

**Reading (design item 6): partly supported.** Steps (the difference rises and the 95% intervals of neighbouring shares do not overlap):
- Count in 7 days: 54.8% -> 46.1% yes; 46.1% -> 37.1% yes; 37.1% -> 30.1% no.
- Count in 14 days: 54.8% -> 46.1% yes; 46.1% -> 37.1% yes; 37.1% -> 30.1% yes.
- Both count rules are higher at 30.1% than at 54.8%, which makes the reading at least partly supported.

Reported without a reading:

- Count in 7 days: highest share at which the pooled interval lies above zero: 46.1%.
- Count in 14 days: highest share at which the pooled interval lies above zero: 46.1%.
- Split of each change from the final run into the rule's own delay and EARS C1's (12 cities in every pool, so the
  split is exact):

| Share | Rule | Change in the difference | Rule slower by | EARS C1 faster by | EARS C1 share |
|---|---|---|---|---|---|
| 46.1% | Count in 7 days | +0.60 | +0.43 | +0.17 | 28% |
| 46.1% | Count in 14 days | +0.20 | +0.03 | +0.17 | 86% |
| 37.1% | Count in 7 days | +1.48 | +0.99 | +0.49 | 33% |
| 37.1% | Count in 14 days | +1.18 | +0.69 | +0.49 | 42% |
| 30.1% | Count in 7 days | +1.28 | +0.69 | +0.58 | 46% |
| 30.1% | Count in 14 days | +1.45 | +0.87 | +0.58 | 40% |

## Four ceilings (descriptive)

Paired difference against EARS C1 [95% interval] (false alarms per cell-year the rule reached); EARS C1's own false
alarms in the last rows.

| Rule, share | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 |
|---|---|---|---|---|
| Count in 7 days, 54.8% | +0.86 [+0.82, +0.89] (0.14) | +0.71 [+0.68, +0.74] (0.20) | -0.38 [-0.40, -0.35] (0.55) | +1.58 [+1.56, +1.61] (0.90) |
| Count in 7 days, 46.1% | +0.87 [+0.84, +0.90] (0.16) | +0.64 [+0.61, +0.68] (0.22) | +0.22 [+0.19, +0.25] (0.50) | +1.61 [+1.58, +1.63] (0.91) |
| Count in 7 days, 37.1% | +1.42 [+1.38, +1.45] (0.14) | +0.61 [+0.58, +0.65] (0.31) | +1.10 [+1.07, +1.14] (0.42) | +1.48 [+1.46, +1.51] (1.20) |
| Count in 7 days, 30.1% | +1.42 [+1.39, +1.46] (0.14) | +1.07 [+1.04, +1.11] (0.27) | +0.90 [+0.86, +0.93] (0.67) | +1.97 [+1.94, +1.99] (1.11) |
| Count in 14 days, 54.8% | +1.07 [+1.04, +1.10] (0.15) | +0.71 [+0.68, +0.74] (0.26) | -0.09 [-0.12, -0.06] (0.58) | +1.71 [+1.69, +1.74] (1.03) |
| Count in 14 days, 46.1% | +1.06 [+1.03, +1.10] (0.16) | +0.77 [+0.74, +0.81] (0.28) | +0.10 [+0.07, +0.14] (0.75) | +1.94 [+1.91, +1.96] (0.97) |
| Count in 14 days, 37.1% | +1.31 [+1.27, +1.35] (0.15) | +0.97 [+0.93, +1.00] (0.30) | +1.09 [+1.05, +1.13] (0.63) | +1.70 [+1.68, +1.73] (1.44) |
| Count in 14 days, 30.1% | +1.23 [+1.19, +1.27] (0.19) | +1.12 [+1.08, +1.16] (0.33) | +1.36 [+1.32, +1.39] (0.67) | +2.43 [+2.40, +2.46] (1.25) |
| EARS C1, 54.8% | delay 3.63 (0.11) | delay 3.59 (0.12) | delay 3.45 (0.25) | delay 1.08 (1.64) |
| EARS C1, 46.1% | delay 3.69 (0.12) | delay 3.67 (0.13) | delay 3.28 (0.34) | delay 1.12 (1.66) |
| EARS C1, 37.1% | delay 3.76 (0.13) | delay 3.74 (0.14) | delay 2.96 (0.52) | delay 1.15 (1.68) |
| EARS C1, 30.1% | delay 3.86 (0.14) | delay 3.80 (0.15) | delay 2.87 (0.57) | delay 1.17 (1.66) |

## Facility stream (RQ4, ceiling 1, reported without a reading)

| Share | Normal test without noise: delay; sensitivity; false alarms | Secure aggregation + DP vs it | Local DP vs it |
|---|---|---|---|
| 54.8% | 1.85; 0.90; 0.65 | +1.24 [+1.21, +1.27]; 9/3 | +2.18 [+2.14, +2.21]; 12/0 |
| 46.1% | 2.06; 0.87; 0.61 | +1.01 [+0.98, +1.04]; 8/3 | +1.93 [+1.90, +1.97]; 11/0 |
| 37.1% | 2.49; 0.82; 0.42 | +0.60 [+0.57, +0.63]; 7/3 | +1.47 [+1.44, +1.51]; 11/0 |
| 30.1% | 2.21; 0.86; 0.54 | +0.83 [+0.80, +0.86]; 8/2 | +1.76 [+1.72, +1.80]; 12/0 |

## Notes

- At 46.1% both count rules are already slower than EARS C1; the change of sign lies between 54.8% and 46.1%.
- The count in 7 days is less slow at 30.1% than at 37.1%; at 30.1% its cross-fitted threshold reached more false
  alarms (see the false-alarm columns). Single datasets per share: the steps mix the effect of the share with the
  variation between datasets and the jumps of the threshold grid. The reference of RQ4 shows the size of that
  variation: it is 0.28 weeks faster at 30.1% than at 37.1% (false alarms 0.54 against 0.42), although
  fewer dengue reports in the facility stream should not make it faster.
- On the final run the count rules are faster than EARS C1 only at the ceiling of 1 (`RESULTS_amoc.md`); at the
  other three ceilings they are slower at every share.
