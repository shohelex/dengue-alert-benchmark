# The first simulator at the second simulator's share of dengue, and the first simulator's four ceilings (post hoc, 27 December 2026)

Design: `prototype/cloud/README.md`, item 7, written at 17:54 before any result of item 6 and
before its own code and runs, committed in `aae9185` (18:23:15) after its runs had started and before any result.
Tables generated from the CSV files with the paper's pooling over cities (`paper/tools/make_results.py`) and
`tabulate_amoc.py`; the realised shares and run facts are quoted from `RUN_LOG.md`. Intervals: Monte Carlo over the
100 seeds of one dataset each.

## Run and reproduction

- Data generated on all seven university VMs with `synthetic/` of the current commit, seed 20261020: the regenerated
  `large` matches `data_checksums.md5` in all 31 files on every VM, so it is the paper's dataset; `large_ofi0.1453`
  (other febrile illness 0.1453 instead of 0.30 per person-year) has the same `latent_cell_week` and `official_daily`.
- Family A, 1,200 jobs per dataset (`run_benchmark_counted.py` of `b1a682e`), 18:09-19:30 on the seven VMs; none
  failed, no error or warning in the logs, 9,600 files per dataset.
- **The regenerated first simulator reproduces the paper's archived benchmark outputs exactly**: `cross_fitted.csv` identical, `in_sample.csv` identical, `paired_cf_vs_central_z.csv` identical, `paired_cf_vs_reference.csv` identical, `paired_vs_central_z.csv` identical, `paired_vs_reference.csv` identical, `seeds_needed.csv` identical.
- At the ceiling of 1 `tabulate_amoc` equals the paper's pooling on both datasets (13 pairs each, largest relative difference 0).

| Dataset | Case reports | Dengue, all | Citizen stream | Facility stream |
|---|---|---|---|---|
| Simulator 1, `large` (planned) | 507,770 | 36.9% | 5.4% | 93.8% |
| Simulator 1, `large_ofi0.1453` | 346,240 | 54.2% | 10.3% | 96.8% |
| Simulator 2, final (for comparison) | 220,002 | 54.8% | 18.3% | 86.4% |

## Outcome (ceiling of 1 false alarm per cell-year)

**Reading (design item 7): partly supported.** count in 7 days: +1.19 on `large`, +0.80 [+0.76, +0.83] at 54% dengue; count in 14 days: +1.62 on `large`, +1.21 [+1.17, +1.24] at 54% dengue. Both differences fall, but neither interval lies below zero.

- Count in 7 days: change -0.39 weeks = the rule's own delay -0.35 + EARS C1 -0.04 (EARS C1 3.73 -> 3.77 weeks at 0.48 -> 0.37 false alarms per cell-year).
- Count in 14 days: change -0.41 weeks = the rule's own delay -0.37 + EARS C1 -0.04 (EARS C1 3.73 -> 3.77 weeks at 0.48 -> 0.37 false alarms per cell-year).

Each cell: paired difference against the reference [95% interval]; cities slower/faster. Second line: delay; sensitivity; false alarms per cell-year.

| Rule | `large` (37% dengue) | `large_ofi0.1453` (54% dengue) |
|---|---|---|
| EARS C1 (reference) | reference<br>3.73; 0.62; 0.48 | reference<br>3.77; 0.60; 0.37 |
| EARS C3 | -0.58 [-0.61, -0.55]; 5/7<br>3.14; 0.75; 0.90 | -0.89 [-0.92, -0.86]; 2/9 (n=11)<br>3.05; 0.77; 0.83 |
| Rate per 100,000 | -0.65 [-0.69, -0.62]; 4/7 (n=11)<br>3.21; 0.69; 0.71 | -0.63 [-0.67, -0.59]; 4/8<br>3.14; 0.71; 0.59 |
| Count in 7 days | +1.19 [+1.15, +1.23]; 7/4<br>4.92; 0.40; 0.73 | +0.80 [+0.76, +0.83]; 8/4<br>4.57; 0.47; 0.62 |
| Count in 14 days | +1.62 [+1.58, +1.65]; 10/2<br>5.35; 0.33; 0.78 | +1.21 [+1.17, +1.24]; 9/3<br>4.98; 0.41; 0.68 |
| IEDCR rule (500 m) | +2.12 [+2.08, +2.16]; 11/0<br>5.85; 0.24; 0.69 | +1.54 [+1.50, +1.57]; 10/2<br>5.31; 0.36; 0.75 |
| NEA rule (150 m) | +2.02 [+1.98, +2.06]; 10/2<br>5.75; 0.27; 0.48 | +1.34 [+1.30, +1.38]; 8/3<br>5.11; 0.40; 0.65 |
| Rt growth | +1.06 [+1.02, +1.10]; 11/1<br>4.79; 0.45; 0.63 | +1.37 [+1.34, +1.41]; 12/0<br>5.14; 0.38; 0.47 |
| Central exact test | +0.15 [+0.14, +0.16]; 5/5<br>2.19; 0.86; 0.67 | +0.39 [+0.37, +0.41]; 9/1<br>2.21; 0.86; 0.66 |
| Federated, Fisher | +0.05 [+0.04, +0.06]; 6/3<br>2.08; 0.88; 0.68 | -0.06 [-0.08, -0.04]; 6/2<br>1.76; 0.92; 0.77 |
| Federated, Stouffer | +0.10 [+0.09, +0.11]; 7/3<br>2.14; 0.87; 0.71 | -0.03 [-0.05, -0.01]; 8/1<br>1.80; 0.92; 0.79 |
| Largest centre only | +0.16 [+0.14, +0.18]; 9/1<br>2.20; 0.87; 0.73 | +0.18 [+0.16, +0.20]; 10/1<br>2.00; 0.90; 0.74 |
| Secure aggregation + DP | +1.32 [+1.29, +1.36]; 10/0<br>3.36; 0.72; 0.94 | +1.56 [+1.52, +1.60]; 11/1<br>3.39; 0.71; 0.93 |
| Local DP | +2.17 [+2.13, +2.21]; 11/0<br>4.21; 0.59; 0.94 | +2.44 [+2.40, +2.48]; 11/1<br>4.26; 0.59; 0.93 |
| Normal test without noise (RQ4 reference) | reference<br>2.04; 0.88; 0.68 | reference<br>1.82; 0.91; 0.80 |

## Four ceilings on both simulators (item 1, now with the first simulator)

Each cell: paired difference [95% interval] on simulator 1 / simulator 2; the last column gives the sign pattern at
0.25, 0.5, 1 and 2 (+ slower, - faster, 0 interval includes zero) and the plan's two-simulator rule at each ceiling.

| Comparison | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 | Signs (sim 1; sim 2) and two-simulator verdict |
|---|---|---|---|---|---|
| EARS C3 | -- / -0.26 [-0.30, -0.21] | -0.91 [-0.97, -0.85] / -1.23 [-1.28, -1.17] | -0.58 [-0.61, -0.55] / -1.25 [-1.28, -1.21] | +1.45 [+1.43, +1.48] / +1.23 [+1.20, +1.25] | 0--+; ---+: not shown, faster, faster, slower |
| Rate per 100,000 | -0.14 [-0.19, -0.10] / -0.45 [-0.49, -0.40] | -0.80 [-0.85, -0.76] / -0.83 [-0.87, -0.79] | -0.65 [-0.69, -0.62] / -1.16 [-1.20, -1.13] | +1.32 [+1.28, +1.35] / +0.40 [+0.38, +0.42] | ---+; ---+: faster, faster, faster, slower |
| Count in 7 days | +1.87 [+1.84, +1.91] / +0.86 [+0.82, +0.89] | +1.37 [+1.33, +1.40] / +0.71 [+0.68, +0.74] | +1.19 [+1.15, +1.23] / -0.38 [-0.40, -0.35] | +2.67 [+2.64, +2.71] / +1.58 [+1.56, +1.61] | ++++; ++-+: slower, slower, opposite, slower |
| Count in 14 days | +1.85 [+1.82, +1.89] / +1.07 [+1.04, +1.10] | +1.56 [+1.52, +1.59] / +0.71 [+0.68, +0.74] | +1.62 [+1.58, +1.65] / -0.09 [-0.12, -0.06] | +3.06 [+3.03, +3.10] / +1.71 [+1.69, +1.74] | ++++; ++-+: slower, slower, opposite, slower |
| IEDCR rule (500 m) | +2.05 [+2.01, +2.09] / +1.28 [+1.25, +1.32] | +1.77 [+1.73, +1.81] / +0.86 [+0.82, +0.89] | +2.12 [+2.08, +2.16] / +0.04 [+0.00, +0.07] | +3.48 [+3.45, +3.51] / +1.60 [+1.58, +1.62] | ++++; ++++: slower, slower, slower, slower |
| NEA rule (150 m) | +2.22 [+2.18, +2.25] / +1.85 [+1.81, +1.90] | +1.96 [+1.92, +1.99] / +1.12 [+1.08, +1.16] | +2.02 [+1.98, +2.06] / +0.99 [+0.95, +1.02] | +3.47 [+3.44, +3.51] / +3.22 [+3.19, +3.25] | ++++; ++++: slower, slower, slower, slower |
| Rt growth | +1.16 [+1.13, +1.20] / +1.57 [+1.54, +1.61] | +0.74 [+0.71, +0.78] / +1.55 [+1.52, +1.58] | +1.06 [+1.02, +1.10] / +1.58 [+1.55, +1.62] | +3.08 [+3.05, +3.12] / +3.85 [+3.82, +3.88] | ++++; ++++: slower, slower, slower, slower |
| Central exact test | +0.05 [+0.04, +0.07] / -0.01 [-0.02, +0.00] | -0.01 [-0.02, +0.00] / -0.12 [-0.13, -0.11] | +0.15 [+0.14, +0.16] / -0.01 [-0.02, -0.00] | +0.13 [+0.12, +0.13] / +0.08 [+0.07, +0.09] | +0++; 0--+: not shown, not shown, opposite, slower |
| Federated, Fisher | +0.09 [+0.08, +0.11] / -0.10 [-0.11, -0.08] | -0.12 [-0.14, -0.11] / +0.05 [+0.04, +0.07] | +0.05 [+0.04, +0.06] / +0.06 [+0.05, +0.08] | +0.01 [+0.01, +0.02] / +0.05 [+0.05, +0.06] | +-++; -+++: opposite, opposite, slower, slower |
| Federated, Stouffer | +0.26 [+0.25, +0.27] / +0.08 [+0.06, +0.10] | -0.04 [-0.05, -0.03] / +0.22 [+0.21, +0.24] | +0.10 [+0.09, +0.11] / +0.16 [+0.15, +0.18] | +0.02 [+0.02, +0.02] / +0.08 [+0.07, +0.09] | +-++; ++++: slower, opposite, slower, slower |
| Largest centre only | +0.77 [+0.75, +0.79] / +0.99 [+0.97, +1.02] | +0.34 [+0.31, +0.36] / -0.02 [-0.05, +0.00] | +0.16 [+0.14, +0.18] / -0.34 [-0.36, -0.33] | +0.28 [+0.27, +0.29] / +0.43 [+0.42, +0.44] | ++++; +0-+: slower, not shown, opposite, slower |
| Secure aggregation + DP | +1.61 [+1.57, +1.65] / +1.70 [+1.66, +1.73] | +1.13 [+1.09, +1.17] / +0.98 [+0.94, +1.02] | +1.32 [+1.29, +1.36] / +1.24 [+1.21, +1.27] | +0.80 [+0.77, +0.83] / +0.95 [+0.92, +0.97] | ++++; ++++: slower, slower, slower, slower |
| Local DP | +2.27 [+2.23, +2.31] / +2.42 [+2.38, +2.46] | +2.07 [+2.03, +2.11] / +1.95 [+1.91, +1.99] | +2.17 [+2.13, +2.21] / +2.18 [+2.14, +2.21] | +1.61 [+1.57, +1.64] / +1.88 [+1.85, +1.91] | ++++; ++++: slower, slower, slower, slower |

Read with item 1's rule (stable on a simulator when the interval excludes zero with the same sign at all four
ceilings) and the plan's two-simulator rule at each ceiling. RQ1 is against EARS C1, RQ4 against the normal test
without noise. '--': no city had a threshold under the ceiling for the pair.

## Workload at the ceiling of 1 (item 2), both simulators

Each cell: alerts per city-week; alerts per 100,000 residents per month, mean over cities (range); of which outside injected outbreaks.

| Rule | Simulator 1 | Simulator 2 |
|---|---|---|
| EARS C1 (reference) | 2.3; 0.58 (0.14-1.24); 0.39 | 1.9; 0.75 (0.17-5.68); 0.36 |
| EARS C3 | 4.8; 1.86 (0.60-4.45); 1.03 | 4.8; 2.32 (0.98-5.71); 0.84 |
| Rate per 100,000 | 4.1; 1.63 (0.55-5.37); 0.91 | 4.4; 1.85 (0.53-6.02); 0.74 |
| Count in 7 days | 3.2; 1.17 (0.40-4.45); 0.86 | 3.1; 1.17 (0.37-2.81); 0.55 |
| Count in 14 days | 3.2; 1.23 (0.42-4.47); 0.90 | 3.9; 1.64 (0.37-5.86); 0.66 |
| IEDCR rule (500 m) | 2.9; 1.11 (0.32-2.96); 0.85 | 3.9; 1.62 (0.35-5.31); 0.72 |
| NEA rule (150 m) | 1.9; 0.77 (0.19-2.68); 0.59 | 2.3; 0.66 (0.24-1.65); 0.33 |
| Rt growth | 2.4; 0.87 (0.28-1.54); 0.64 | 1.3; 0.26 (0.03-0.91); 0.08 |
| Normal test without noise | 4.0; 1.79 (0.25-6.02); 0.86 | 3.9; 1.99 (0.15-6.65); 0.77 |
| Central exact test | 4.1; 1.71 (0.39-5.48); 0.83 | 3.9; 1.97 (0.17-6.26); 0.77 |
| Federated, Fisher | 4.0; 1.80 (0.24-5.56); 0.86 | 3.8; 1.95 (0.13-5.72); 0.80 |
| Federated, Stouffer | 4.1; 1.82 (0.18-5.73); 0.89 | 3.6; 1.87 (0.12-5.59); 0.76 |
| Largest centre only | 4.0; 1.70 (0.22-4.24); 0.84 | 4.4; 1.75 (0.43-4.45); 0.70 |
| Secure aggregation + DP | 3.7; 1.39 (0.45-3.68); 1.10 | 3.8; 1.50 (0.39-4.06); 1.15 |
| Local DP | 3.4; 1.32 (0.35-3.44); 1.11 | 3.5; 1.41 (0.29-3.47); 1.18 |
