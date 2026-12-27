# Share of case reports that are dengue: the second simulator at 37% (post hoc, 26 December 2026)

Design: `prototype/cloud/README.md`, item 5 of "Post hoc analyses of 26 December 2026 on the
laptop", added at 08:29 before its code and runs (SHA-256 of the item in `RUN_LOG.md`; rechecked after the run,
unchanged). It tests the explanation that the simulators disagree on the count rules because of the share of case reports
that are dengue, which the planned runs left untested. Second simulator
only, as in `RESULTS_amoc.md`, so the plan's two-generator decision rule is not applied here. The tables are
generated from the CSV files in `dengue_share/` and `amoc/` with the paper's pooling over cities
(`paper/tools/make_results.py`, `pooled_abs` and `pooled_pairs`) and with `tabulate_amoc.py`; no number is typed by
hand. The intervals are Monte Carlo intervals over the 100 seeds; they do not cover uncertainty about the simulator.

## Run

- Dataset `renewal_ofi0.1239`: the final second-simulator dataset with other febrile illness at 0.1239 instead of
  0.06 per person-year (`renewalsim.py --ofi-per-person-year 0.1239`, seed 7001; the value is recorded in its
  `run_manifest.json`). Its `latent_cell_week` and `cells.csv` equal the final run's, and the code change leaves the
  final and gradient datasets unchanged (`RUN_LOG.md`, 08:31).
- Family A: 1,200 jobs from 13:23:41 to 18:35:02, none failed, no error or warning in the job logs; 100 seeds and
  12 cities, 9,600 output files, as in the final run. The job commands equal those of the final rerun apart from the
  data and output paths and the `--status` label, with the same `run_benchmark_counted.py`.
- `aggregate_benchmark.py` -> `dengue_share/`; `tabulate_amoc.py` -> `amoc/renewal_ofi0.1239/`. At the ceiling of 1
  the second equals the paper's pooling of the first (13 paired differences, largest relative difference 0).

## Share of case reports that are dengue

**Realised shares** (confirmed or suspected reports of the case reporter types, all years).

| Dataset | Case reports | Dengue, all | Citizen stream | Facility stream |
|---|---|---|---|---|
| Simulator 2, final | 220,002 | 54.8% | 18.3% | 86.4% |
| Simulator 2, other febrile illness 0.1239 per person-year | 324,466 | 37.1% | 10.0% | 75.5% |

Simulator 1 for comparison (design item 5): 37.0% overall, citizen 5.6%, facility 93.7%.

## Outcome

**Reading (design item 5): supported.** Count in 7 days: -0.38 on the final run, +1.10 [+1.07, +1.14] at 37% dengue; Count in 14 days: -0.09 on the final run, +1.09 [+1.05, +1.13] at 37% dengue.

**RQ1: rules on all case reports against EARS C1, ceiling 1, cross-fitted thresholds, 100 seeds.** First line of each cell: penalised mean delay (weeks), sensitivity, false alarms per cell-year, PPV, pooled over cities. Second line: paired difference against EARS C1 [95% interval]; cities slower/faster (superscript: cities in the pool, if fewer than 12).

| Rule | Simulator 1 (final run) | Simulator 2 (final run) | Simulator 2, 37% dengue (item 5) |
|---|---|---|---|
| EARS C1 (reference) | 3.73, 0.62, 0.48, 0.35 | 3.45, 0.65, 0.25, 0.53 | 2.96, 0.73, 0.52, 0.41 |
| EARS C3 | 3.14, 0.75, 0.90, 0.41<br>-0.58 [-0.61, -0.55]; 5/7 | 2.44, 0.87, 0.64, 0.57<br>-1.25 [-1.28, -1.21]; 1/9<sup>10</sup> | 2.48, 0.86, 0.76, 0.51<br>-0.58 [-0.61, -0.55]; 5/6<sup>11</sup> |
| Rate per 100,000 | 3.21, 0.69, 0.71, 0.41<br>-0.65 [-0.69, -0.62]; 4/7<sup>11</sup> | 2.29, 0.83, 0.63, 0.54<br>-1.16 [-1.20, -1.13]; 2/10 | 2.44, 0.80, 0.66, 0.51<br>-0.52 [-0.55, -0.49]; 5/6 |
| **Count in 7 days** (outcome) | 4.92, 0.40, 0.73, 0.23<br>+1.19 [+1.15, +1.23]; 7/4 | 3.07, 0.73, 0.55, 0.44<br>-0.38 [-0.40, -0.35]; 4/8 | 4.06, 0.56, 0.42, 0.37<br>+1.10 [+1.07, +1.14]; 8/4 |
| **Count in 14 days** (outcome) | 5.35, 0.33, 0.78, 0.23<br>+1.62 [+1.58, +1.65]; 10/2 | 3.36, 0.70, 0.58, 0.45<br>-0.09 [-0.12, -0.06]; 3/8 | 4.05, 0.57, 0.63, 0.36<br>+1.09 [+1.05, +1.13]; 7/5 |
| IEDCR rule (500 m) | 5.85, 0.24, 0.69, 0.20<br>+2.12 [+2.08, +2.16]; 11/0 | 3.49, 0.69, 0.63, 0.42<br>+0.04 [+0.00, +0.07]; 4/8 | 4.29, 0.54, 0.66, 0.33<br>+1.33 [+1.29, +1.37]; 8/4 |
| NEA rule (150 m) | 5.75, 0.27, 0.48, 0.20<br>+2.02 [+1.98, +2.06]; 10/2 | 4.44, 0.54, 0.39, 0.43<br>+0.99 [+0.95, +1.02]; 9/1 | 4.52, 0.51, 0.51, 0.31<br>+1.56 [+1.52, +1.60]; 9/2 |
| Rt growth | 4.79, 0.45, 0.63, 0.26<br>+1.06 [+1.02, +1.10]; 11/1 | 5.03, 0.41, 0.16, 0.66<br>+1.58 [+1.55, +1.62]; 12/0 | 4.78, 0.45, 0.26, 0.46<br>+1.82 [+1.79, +1.86]; 12/0 |

**Where the change comes from** (descriptive, not part of the reading). With all twelve cities in both pools, the pooled difference equals the rule's pooled delay minus EARS C1's. Count in 7 days: the difference rises by 1.48 weeks, 0.99 because the rule is slower and 0.49 because EARS C1 is faster (33% of the rise); Count in 14 days: the difference rises by 1.18 weeks, 0.69 because the rule is slower and 0.49 because EARS C1 is faster (42% of the rise). EARS C1's false-alarm rate at its cross-fitted thresholds goes from 0.25 to 0.52 per cell-year.

EARS C1 on simulator 2, final: threshold 5.0 gives 0.87-1.42 false alarms per cell-year over the cities (above 1 in 10 of 12), threshold 5.5 gives 0.02-0.27.
EARS C1 on simulator 2, other febrile illness 0.1239 per person-year: threshold 5.0 gives 0.81-1.40 false alarms per cell-year over the cities (above 1 in 6 of 12), threshold 5.5 gives 0.06-0.26.

## Facility stream (RQ4), reported without a reading

**RQ4: facility-stream modes against the normal test without noise (reported without a reading), ceiling 1, cross-fitted thresholds, 100 seeds.** First line of each cell: penalised mean delay (weeks), sensitivity, false alarms per cell-year, PPV, pooled over cities. Second line: paired difference against the normal test without noise [95% interval]; cities slower/faster (superscript: cities in the pool, if fewer than 12).

| Rule | Simulator 1 (final run) | Simulator 2 (final run) | Simulator 2, 37% dengue (item 5) |
|---|---|---|---|
| Normal test without noise (reference) | 2.04, 0.88, 0.68, 0.48 | 1.85, 0.90, 0.65, 0.55 | 2.49, 0.82, 0.42, 0.57 |
| Central exact test | 2.19, 0.86, 0.67, 0.46<br>+0.15 [+0.14, +0.16]; 5/5 | 1.84, 0.91, 0.66, 0.54<br>-0.01 [-0.02, -0.00]; 5/4 | 2.38, 0.84, 0.47, 0.55<br>-0.11 [-0.12, -0.10]; 2/8 |
| Federated, Fisher | 2.08, 0.88, 0.68, 0.48<br>+0.05 [+0.04, +0.06]; 6/3 | 1.91, 0.89, 0.57, 0.59<br>+0.06 [+0.05, +0.08]; 8/1 | 2.88, 0.75, 0.28, 0.64<br>+0.39 [+0.37, +0.40]; 10/1 |
| Federated, Stouffer | 2.14, 0.87, 0.71, 0.47<br>+0.10 [+0.09, +0.11]; 7/3 | 2.01, 0.87, 0.55, 0.60<br>+0.16 [+0.15, +0.18]; 9/2 | 2.94, 0.74, 0.32, 0.64<br>+0.45 [+0.43, +0.47]; 10/2 |
| Largest centre only | 2.20, 0.87, 0.73, 0.45<br>+0.16 [+0.14, +0.18]; 9/1 | 1.50, 0.98, 0.66, 0.53<br>-0.34 [-0.36, -0.33]; 8/3 | 1.56, 0.97, 0.71, 0.50<br>-0.93 [-0.95, -0.90]; 3/8 |
| Secure aggregation + DP | 3.36, 0.72, 0.94, 0.21<br>+1.32 [+1.29, +1.36]; 10/0 | 3.09, 0.76, 0.93, 0.23<br>+1.24 [+1.21, +1.27]; 9/3 | 3.09, 0.76, 0.93, 0.22<br>+0.60 [+0.57, +0.63]; 7/3 |
| Local DP | 4.21, 0.59, 0.94, 0.15<br>+2.17 [+2.13, +2.21]; 11/0 | 4.02, 0.62, 0.93, 0.16<br>+2.18 [+2.14, +2.21]; 12/0 | 3.96, 0.63, 0.93, 0.16<br>+1.47 [+1.44, +1.51]; 11/0 |

For the two modes with noise the change is concentrated at the ceiling of 1: at the other three ceilings their
differences change by at most 0.14 weeks (four-ceiling tables below). The other modes change at other ceilings too.

## Four ceilings (descriptive, not part of design item 5)

**Four ceilings, simulator 2, final** (descriptive, not part of design item 5). Each cell: paired difference [95% interval]; cities slower/faster (false alarms per cell-year the rule reached; superscript: cities with a threshold under the ceiling, if fewer than 12).

| Rule | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 |
|---|---|---|---|---|
| EARS C1 (reference) | delay 3.63 (0.11) | delay 3.59 (0.12) | delay 3.45 (0.25) | delay 1.08 (1.64) |
| EARS C3 | -0.26 [-0.30, -0.21]<sup>1</sup>; 0/1 (0.17) | -1.23 [-1.28, -1.17]<sup>5</sup>; 0/5 (0.37) | -1.25 [-1.28, -1.21]<sup>10</sup>; 1/9 (0.64) | +1.23 [+1.20, +1.25]; 12/0 (0.87) |
| Rate per 100,000 | -0.45 [-0.49, -0.40]<sup>10</sup>; 3/6 (0.19) | -0.83 [-0.87, -0.79]; 2/9 (0.40) | -1.16 [-1.20, -1.13]; 2/10 (0.63) | +0.40 [+0.38, +0.42]; 7/4 (1.44) |
| Count in 7 days | +0.86 [+0.82, +0.89]; 8/3 (0.14) | +0.71 [+0.68, +0.74]; 8/3 (0.20) | -0.38 [-0.40, -0.35]; 4/8 (0.55) | +1.58 [+1.56, +1.61]; 11/1 (0.90) |
| Count in 14 days | +1.07 [+1.04, +1.10]; 8/3 (0.15) | +0.71 [+0.68, +0.74]; 6/5 (0.26) | -0.09 [-0.12, -0.06]; 3/8 (0.58) | +1.71 [+1.69, +1.74]; 12/0 (1.03) |
| IEDCR rule (500 m) | +1.28 [+1.25, +1.32]; 9/1 (0.15) | +0.86 [+0.82, +0.89]; 7/3 (0.28) | +0.04 [+0.00, +0.07]; 4/8 (0.63) | +1.60 [+1.58, +1.62]; 11/0 (1.35) |
| NEA rule (150 m) | +1.85 [+1.81, +1.90]; 12/0 (0.10) | +1.12 [+1.08, +1.16]; 10/0 (0.26) | +0.99 [+0.95, +1.02]; 9/1 (0.39) | +3.22 [+3.19, +3.25]; 12/0 (0.52) |
| Rt growth | +1.57 [+1.54, +1.61]; 12/0 (0.07) | +1.55 [+1.52, +1.58]; 12/0 (0.09) | +1.58 [+1.55, +1.62]; 12/0 (0.16) | +3.85 [+3.82, +3.88]; 12/0 (0.34) |
| Normal test without noise (reference) | delay 3.53 (0.08) | delay 3.31 (0.15) | delay 1.85 (0.65) | delay 1.02 (1.49) |
| Central exact test | -0.01 [-0.02, +0.00]; 2/10 (0.11) | -0.12 [-0.13, -0.11]; 1/11 (0.18) | -0.01 [-0.02, -0.00]; 5/4 (0.66) | +0.08 [+0.07, +0.09]; 8/2 (1.41) |
| Federated, Fisher | -0.10 [-0.11, -0.08]; 9/3 (0.06) | +0.05 [+0.04, +0.07]; 9/3 (0.09) | +0.06 [+0.05, +0.08]; 8/1 (0.57) | +0.05 [+0.05, +0.06]; 10/0 (1.30) |
| Federated, Stouffer | +0.08 [+0.06, +0.10]; 9/3 (0.05) | +0.22 [+0.21, +0.24]; 9/3 (0.08) | +0.16 [+0.15, +0.18]; 9/2 (0.55) | +0.08 [+0.07, +0.09]; 9/0 (1.22) |
| Largest centre only | +0.99 [+0.97, +1.02]; 10/2 (0.06) | -0.02 [-0.05, +0.00]; 7/5 (0.20) | -0.34 [-0.36, -0.33]; 8/3 (0.66) | +0.43 [+0.42, +0.44]; 11/0 (0.83) |
| Secure aggregation + DP | +1.70 [+1.66, +1.73]; 12/0 (0.23) | +0.98 [+0.94, +1.02]; 12/0 (0.46) | +1.24 [+1.21, +1.27]; 9/3 (0.93) | +0.95 [+0.92, +0.97]; 12/0 (1.84) |
| Local DP | +2.42 [+2.38, +2.46]; 12/0 (0.20) | +1.95 [+1.91, +1.99]; 12/0 (0.41) | +2.18 [+2.14, +2.21]; 12/0 (0.93) | +1.88 [+1.85, +1.91]; 12/0 (1.67) |

**Four ceilings, simulator 2, other febrile illness 0.1239 per person-year** (descriptive, not part of design item 5). Each cell: paired difference [95% interval]; cities slower/faster (false alarms per cell-year the rule reached; superscript: cities with a threshold under the ceiling, if fewer than 12).

| Rule | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 |
|---|---|---|---|---|
| EARS C1 (reference) | delay 3.76 (0.13) | delay 3.74 (0.14) | delay 2.96 (0.52) | delay 1.15 (1.68) |
| EARS C3 | -0.18 [-0.38, +0.02]<sup>1</sup>; 0/0 (0.25) | -1.01 [-1.05, -0.97]<sup>8</sup>; 0/8 (0.45) | -0.58 [-0.61, -0.55]<sup>11</sup>; 5/6 (0.76) | +1.19 [+1.17, +1.21]; 12/0 (0.95) |
| Rate per 100,000 | -0.37 [-0.41, -0.32]<sup>9</sup>; 4/5 (0.18) | -0.91 [-0.95, -0.87]<sup>10</sup>; 1/8 (0.34) | -0.52 [-0.55, -0.49]; 5/6 (0.66) | +0.67 [+0.65, +0.70]; 11/1 (1.24) |
| Count in 7 days | +1.42 [+1.38, +1.45]; 11/1 (0.14) | +0.61 [+0.58, +0.65]; 8/4 (0.31) | +1.10 [+1.07, +1.14]; 8/4 (0.42) | +1.48 [+1.46, +1.51]; 12/0 (1.20) |
| Count in 14 days | +1.31 [+1.27, +1.35]<sup>11</sup>; 10/1 (0.15) | +0.97 [+0.93, +1.00]; 9/3 (0.30) | +1.09 [+1.05, +1.13]; 7/5 (0.63) | +1.70 [+1.68, +1.73]; 12/0 (1.44) |
| IEDCR rule (500 m) | +1.64 [+1.60, +1.68]<sup>11</sup>; 10/1 (0.15) | +1.33 [+1.29, +1.36]; 10/2 (0.30) | +1.33 [+1.29, +1.37]; 8/4 (0.66) | +2.11 [+2.09, +2.14]; 12/0 (1.39) |
| NEA rule (150 m) | +2.18 [+2.14, +2.21]; 12/0 (0.09) | +1.91 [+1.87, +1.95]; 11/0 (0.18) | +1.56 [+1.52, +1.60]; 9/2 (0.51) | +2.95 [+2.92, +2.98]; 12/0 (0.78) |
| Rt growth | +1.28 [+1.24, +1.31]; 12/0 (0.13) | +1.13 [+1.09, +1.16]; 12/0 (0.19) | +1.82 [+1.79, +1.86]; 12/0 (0.26) | +3.50 [+3.47, +3.52]; 12/0 (0.47) |
| Normal test without noise (reference) | delay 3.42 (0.11) | delay 3.17 (0.19) | delay 2.49 (0.42) | delay 1.09 (1.54) |
| Central exact test | +0.03 [+0.02, +0.04]; 2/10 (0.12) | -0.09 [-0.10, -0.07]; 1/10 (0.23) | -0.11 [-0.12, -0.10]; 2/8 (0.47) | +0.01 [+0.01, +0.02]; 7/2 (1.53) |
| Federated, Fisher | +0.06 [+0.05, +0.08]; 9/3 (0.08) | +0.25 [+0.23, +0.26]; 9/3 (0.12) | +0.39 [+0.37, +0.40]; 10/1 (0.28) | -0.02 [-0.02, -0.01]; 8/3 (1.49) |
| Federated, Stouffer | +0.29 [+0.27, +0.31]; 9/2 (0.06) | +0.46 [+0.45, +0.48]; 9/2 (0.10) | +0.45 [+0.43, +0.47]; 10/2 (0.32) | -0.02 [-0.03, -0.02]; 7/3 (1.52) |
| Largest centre only | +1.15 [+1.12, +1.17]; 10/2 (0.07) | +1.07 [+1.04, +1.09]; 10/2 (0.10) | -0.93 [-0.95, -0.90]; 3/8 (0.71) | +0.34 [+0.32, +0.35]; 11/0 (1.05) |
| Secure aggregation + DP | +1.81 [+1.78, +1.85]; 12/0 (0.23) | +1.12 [+1.09, +1.16]; 12/0 (0.46) | +0.60 [+0.57, +0.63]; 7/3 (0.93) | +1.01 [+0.99, +1.04]; 12/0 (1.72) |
| Local DP | +2.48 [+2.45, +2.52]; 12/0 (0.21) | +2.04 [+2.00, +2.07]; 12/0 (0.42) | +1.47 [+1.44, +1.51]; 11/0 (0.93) | +1.77 [+1.74, +1.80]; 12/0 (1.68) |

Scripts: `synthetic/renewalsim.py` (`--ofi-per-person-year`), `prototype/run_benchmark_counted.py`,
`prototype/aggregate_benchmark.py`, `prototype/tabulate_amoc.py`; pooling `paper/tools/make_results.py`.
