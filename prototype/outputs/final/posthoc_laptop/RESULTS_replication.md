# Independent datasets of both simulators (post hoc, design item 8, 27 December 2026)

Design: `prototype/cloud/README.md`, item 8, written at 18:44 after the result of item 6 and before any result of item 7
and before its own code and runs; committed in `4c12a90` (18:45:36) before its code ran. Tables generated from the CSV
files with the paper's pooling over cities (`paper/tools/make_results.py`); run facts and realised shares are quoted
from `RUN_LOG.md`. Intervals: Monte Carlo over the 100 seeds of each dataset.

## Outcome (a): the planned comparisons on each dataset (ceiling of 1 false alarm per cell-year)

Each cell: pooled paired difference in penalised mean delay (weeks) [95% interval]; n = cities pooled if fewer than 12.
Replicated: every new dataset has the planned sign class (+, - or 0 = interval includes zero). SD: standard
deviation of the three pooled differences of a simulator; MCSE: mean Monte Carlo standard error of the three.

### Simulator 1

| Comparison | planned, seed 20261020 | seed 20261021 | seed 20261022 | Planned sign | Replicated | SD / MCSE |
|---|---|---|---|---|---|---|
| EARS C3 | -0.58 [-0.61, -0.55] | -0.33 [-0.36, -0.30] (n=10) | -0.59 [-0.62, -0.56] (n=11) | - | yes | 0.147 / 0.015 (10x) |
| Rate per 100,000 | -0.65 [-0.69, -0.62] (n=11) | -0.22 [-0.26, -0.18] (n=10) | -0.61 [-0.65, -0.57] (n=10) | - | yes | 0.239 / 0.020 (12x) |
| Count in 7 days | +1.19 [+1.15, +1.23] | +1.23 [+1.19, +1.27] (n=11) | +1.42 [+1.38, +1.45] | + | yes | 0.121 / 0.019 (6x) |
| Count in 14 days | +1.62 [+1.58, +1.65] | +1.54 [+1.50, +1.58] (n=11) | +1.53 [+1.50, +1.57] | + | yes | 0.046 / 0.019 (2x) |
| IEDCR rule (500 m) | +2.12 [+2.08, +2.16] | +2.16 [+2.13, +2.20] (n=11) | +2.04 [+2.00, +2.08] (n=11) | + | yes | 0.065 / 0.019 (3x) |
| NEA rule (150 m) | +2.02 [+1.98, +2.06] | +2.43 [+2.39, +2.47] (n=11) | +2.42 [+2.38, +2.45] | + | yes | 0.234 / 0.019 (12x) |
| Rt growth | +1.06 [+1.02, +1.10] | +1.18 [+1.14, +1.22] (n=11) | +0.95 [+0.91, +0.98] | + | yes | 0.118 / 0.020 (6x) |
| Central exact test | +0.15 [+0.14, +0.16] | -0.07 [-0.07, -0.06] (n=11) | +0.36 [+0.33, +0.38] | + | **no** | 0.212 / 0.008 (28x) |
| Federated, Fisher | +0.05 [+0.04, +0.06] | +0.01 [-0.00, +0.02] (n=11) | +0.18 [+0.15, +0.20] | + | **no** | 0.088 / 0.007 (12x) |
| Federated, Stouffer | +0.10 [+0.09, +0.11] | -0.14 [-0.15, -0.12] (n=11) | -0.07 [-0.10, -0.05] | + | **no** | 0.124 / 0.009 (14x) |
| Largest centre only | +0.16 [+0.14, +0.18] | +0.10 [+0.08, +0.12] (n=11) | -0.04 [-0.07, -0.01] | + | **no** | 0.103 / 0.011 (10x) |
| Secure aggregation + DP | +1.32 [+1.29, +1.36] | +1.28 [+1.25, +1.31] (n=11) | +1.30 [+1.26, +1.34] | + | yes | 0.021 / 0.018 (1x) |
| Local DP | +2.17 [+2.13, +2.21] | +2.24 [+2.20, +2.27] (n=11) | +2.36 [+2.32, +2.40] | + | yes | 0.096 / 0.020 (5x) |

### Simulator 2

| Comparison | planned, seed 7001 | seed 7002 | seed 7003 | Planned sign | Replicated | SD / MCSE |
|---|---|---|---|---|---|---|
| EARS C3 | -1.25 [-1.28, -1.21] (n=10) | -1.17 [-1.21, -1.14] (n=10) | -1.01 [-1.04, -0.98] (n=10) | - | yes | 0.121 / 0.018 (7x) |
| Rate per 100,000 | -1.16 [-1.20, -1.13] | -0.99 [-1.02, -0.95] | -0.96 [-1.00, -0.93] | - | yes | 0.109 / 0.018 (6x) |
| Count in 7 days | -0.38 [-0.40, -0.35] | -0.44 [-0.47, -0.41] | -0.26 [-0.29, -0.23] | - | yes | 0.091 / 0.015 (6x) |
| Count in 14 days | -0.09 [-0.12, -0.06] | -0.15 [-0.19, -0.12] | +0.02 [-0.01, +0.05] | - | **no** | 0.087 / 0.017 (5x) |
| IEDCR rule (500 m) | +0.04 [+0.00, +0.07] | +0.06 [+0.02, +0.09] | +0.19 [+0.16, +0.22] | + | yes | 0.082 / 0.017 (5x) |
| NEA rule (150 m) | +0.99 [+0.95, +1.02] | +1.08 [+1.04, +1.12] | +1.07 [+1.03, +1.10] | + | yes | 0.049 / 0.019 (3x) |
| Rt growth | +1.58 [+1.55, +1.62] | +1.45 [+1.41, +1.48] | +1.67 [+1.64, +1.70] | + | yes | 0.113 / 0.017 (7x) |
| Central exact test | -0.01 [-0.02, -0.00] | +0.04 [+0.02, +0.06] | +0.17 [+0.15, +0.18] | - | **no** | 0.091 / 0.007 (14x) |
| Federated, Fisher | +0.06 [+0.05, +0.08] | +0.24 [+0.22, +0.26] | +0.03 [+0.01, +0.04] | + | yes | 0.113 / 0.008 (14x) |
| Federated, Stouffer | +0.16 [+0.15, +0.18] | +0.16 [+0.14, +0.18] | +0.36 [+0.35, +0.37] | + | yes | 0.115 / 0.008 (14x) |
| Largest centre only | -0.34 [-0.36, -0.33] | -0.11 [-0.14, -0.08] | -0.14 [-0.16, -0.12] | - | yes | 0.127 / 0.011 (12x) |
| Secure aggregation + DP | +1.24 [+1.21, +1.27] | +1.19 [+1.16, +1.23] | +1.39 [+1.36, +1.42] | + | yes | 0.104 / 0.017 (6x) |
| Local DP | +2.18 [+2.14, +2.21] | +2.10 [+2.06, +2.14] | +2.36 [+2.33, +2.40] | + | yes | 0.132 / 0.019 (7x) |

### Verdicts of the plan's two-simulator rule

RQ1 against EARS C1, RQ4 against the normal test without noise. A verdict is replicated when the results behind it
replicate on both simulators.

| Comparison | Planned verdict | Replicated |
|---|---|---|
| EARS C3 | faster on both | yes |
| Rate per 100,000 | faster on both | yes |
| Count in 7 days | opposite directions | yes |
| Count in 14 days | opposite directions | **no** |
| IEDCR rule (500 m) | slower on both | yes |
| NEA rule (150 m) | slower on both | yes |
| Rt growth | slower on both | yes |
| Central exact test | opposite directions | **no** |
| Federated, Fisher | slower on both | **no** |
| Federated, Stouffer | slower on both | **no** |
| Largest centre only | opposite directions | **no** |
| Secure aggregation + DP | slower on both | yes |
| Local DP | slower on both | yes |

**Reading (a): 8 of 13 planned verdicts replicated**; simulator 1 alone 9 of 13, simulator 2 alone 11 of 13.

SD over datasets against MCSE: median 7 times, range 1 to 28 times.

### Reported beside (a): sensitivity and false alarms per cell-year on each dataset

Cross-fitted thresholds, pooled over the cities with a threshold under the ceiling (n if fewer than 12). Cell: sensitivity
(%) / false alarms per cell-year.

#### Simulator 1

| Rule | planned, seed 20261020 | seed 20261021 | seed 20261022 |
|---|---|---|---|
| EARS C1 (reference) | 62 / 0.48 | 67 / 0.52 (n=11) | 67 / 0.44 |
| EARS C3 | 75 / 0.90 | 77 / 0.90 (n=10) | 83 / 0.89 (n=11) |
| Rate per 100,000 | 69 / 0.71 (n=11) | 68 / 0.60 (n=10) | 72 / 0.62 (n=10) |
| Count in 7 days | 40 / 0.73 | 46 / 0.73 (n=11) | 43 / 0.66 |
| Count in 14 days | 33 / 0.78 | 41 / 0.78 (n=11) | 41 / 0.88 |
| IEDCR rule (500 m) | 24 / 0.69 | 29 / 0.79 (n=11) | 31 / 0.75 (n=11) |
| NEA rule (150 m) | 27 / 0.48 | 25 / 0.50 (n=11) | 26 / 0.44 |
| Rt growth | 45 / 0.63 | 48 / 0.55 (n=11) | 54 / 0.66 |
| Normal test, no noise (RQ4 reference) | 88 / 0.68 | 91 / 0.60 (n=11) | 94 / 0.73 |
| Central exact test | 86 / 0.67 | 92 / 0.71 (n=11) | 89 / 0.67 |
| Federated, Fisher | 88 / 0.68 | 90 / 0.61 (n=11) | 91 / 0.67 |
| Federated, Stouffer | 87 / 0.71 | 92 / 0.70 (n=11) | 95 / 0.80 |
| Largest centre only | 87 / 0.73 | 90 / 0.65 (n=11) | 95 / 0.84 |
| Secure aggregation + DP | 72 / 0.94 | 75 / 0.92 (n=11) | 79 / 0.93 |
| Local DP | 59 / 0.94 | 60 / 0.94 (n=11) | 63 / 0.92 |

#### Simulator 2

| Rule | planned, seed 7001 | seed 7002 | seed 7003 |
|---|---|---|---|
| EARS C1 (reference) | 65 / 0.25 | 66 / 0.21 | 68 / 0.26 |
| EARS C3 | 87 / 0.64 (n=10) | 87 / 0.64 (n=10) | 88 / 0.65 (n=10) |
| Rate per 100,000 | 83 / 0.63 | 80 / 0.57 | 82 / 0.60 |
| Count in 7 days | 73 / 0.55 | 74 / 0.55 | 73 / 0.50 |
| Count in 14 days | 70 / 0.58 | 71 / 0.58 | 71 / 0.52 |
| IEDCR rule (500 m) | 69 / 0.63 | 68 / 0.61 | 69 / 0.57 |
| NEA rule (150 m) | 54 / 0.39 | 52 / 0.31 | 55 / 0.36 |
| Rt growth | 41 / 0.16 | 44 / 0.17 | 42 / 0.15 |
| Normal test, no noise (RQ4 reference) | 90 / 0.65 | 90 / 0.70 | 93 / 0.69 |
| Central exact test | 91 / 0.66 | 90 / 0.69 | 91 / 0.62 |
| Federated, Fisher | 89 / 0.57 | 86 / 0.55 | 93 / 0.64 |
| Federated, Stouffer | 87 / 0.55 | 87 / 0.61 | 87 / 0.54 |
| Largest centre only | 98 / 0.66 | 93 / 0.66 | 98 / 0.68 |
| Secure aggregation + DP | 76 / 0.93 | 77 / 0.94 | 77 / 0.94 |
| Local DP | 62 / 0.93 | 63 / 0.94 | 62 / 0.91 |

### Sensitivity analysis fixed with the deviation: simulator 1 pooled over the same 11 cities (no Barishal)

| Comparison | planned, seed 20261020 | seed 20261021 | seed 20261022 | Planned sign | Replicated |
|---|---|---|---|---|---|
| EARS C3 | -0.50 [-0.53, -0.47] (n=11) | -0.33 [-0.36, -0.30] (n=10) | -0.70 [-0.73, -0.67] (n=10) | - | yes |
| Rate per 100,000 | -0.53 [-0.57, -0.50] (n=10) | -0.22 [-0.26, -0.18] (n=10) | -0.77 [-0.81, -0.72] (n=9) | - | yes |
| Count in 7 days | +1.33 [+1.29, +1.37] (n=11) | +1.23 [+1.19, +1.27] (n=11) | +1.26 [+1.22, +1.30] (n=11) | + | yes |
| Count in 14 days | +1.73 [+1.70, +1.77] (n=11) | +1.54 [+1.50, +1.58] (n=11) | +1.36 [+1.33, +1.40] (n=11) | + | yes |
| IEDCR rule (500 m) | +2.25 [+2.21, +2.29] (n=11) | +2.16 [+2.13, +2.20] (n=11) | +1.82 [+1.78, +1.86] (n=10) | + | yes |
| NEA rule (150 m) | +2.09 [+2.05, +2.13] (n=11) | +2.43 [+2.39, +2.47] (n=11) | +2.29 [+2.25, +2.33] (n=11) | + | yes |
| Rt growth | +1.13 [+1.09, +1.17] (n=11) | +1.18 [+1.14, +1.22] (n=11) | +0.79 [+0.75, +0.83] (n=11) | + | yes |
| Central exact test | +0.17 [+0.15, +0.18] (n=11) | -0.07 [-0.07, -0.06] (n=11) | +0.28 [+0.25, +0.30] (n=11) | + | **no** |
| Federated, Fisher | +0.05 [+0.04, +0.06] (n=11) | +0.01 [-0.00, +0.02] (n=11) | +0.19 [+0.17, +0.22] (n=11) | + | **no** |
| Federated, Stouffer | +0.11 [+0.10, +0.12] (n=11) | -0.14 [-0.15, -0.12] (n=11) | -0.08 [-0.11, -0.05] (n=11) | + | **no** |
| Largest centre only | +0.17 [+0.15, +0.18] (n=11) | +0.10 [+0.08, +0.12] (n=11) | -0.06 [-0.09, -0.02] (n=11) | + | **no** |
| Secure aggregation + DP | +1.21 [+1.17, +1.24] (n=11) | +1.28 [+1.25, +1.31] (n=11) | +1.24 [+1.20, +1.28] (n=11) | + | yes |
| Local DP | +2.12 [+2.08, +2.16] (n=11) | +2.24 [+2.20, +2.27] (n=11) | +2.35 [+2.31, +2.40] (n=11) | + | yes |

Replicated on simulator 1 over 11 cities: 9 of 13.

## Outcome (b): the count rules at 37% dengue on the new datasets of simulator 2

| Seed | Rule | Planned share | At 0.1239 per person-year | Change = rule + EARS C1 | Higher, intervals apart |
|---|---|---|---|---|---|
| 7001 (item 5) | Count in 7 days | -0.38 [-0.40, -0.35] | +1.10 [+1.07, +1.14] | +1.48 = +0.99 + +0.49 (EARS C1 at 0.25 -> 0.52) | yes |
| 7001 (item 5) | Count in 14 days | -0.09 [-0.12, -0.06] | +1.09 [+1.05, +1.13] | +1.18 = +0.69 + +0.49 (EARS C1 at 0.25 -> 0.52) | yes |
| 7002 | Count in 7 days | -0.44 [-0.47, -0.41] | +0.88 [+0.85, +0.92] | +1.32 = +0.96 + +0.37 (EARS C1 at 0.21 -> 0.41) | yes |
| 7002 | Count in 14 days | -0.15 [-0.19, -0.12] | +0.88 [+0.84, +0.91] | +1.03 = +0.67 + +0.37 (EARS C1 at 0.21 -> 0.41) | yes |
| 7003 | Count in 7 days | -0.26 [-0.29, -0.23] | +0.91 [+0.88, +0.94] | +1.17 = +0.87 + +0.30 (EARS C1 at 0.26 -> 0.48) | yes |
| 7003 | Count in 14 days | +0.02 [-0.01, +0.05] | +0.91 [+0.88, +0.95] | +0.90 = +0.60 + +0.30 (EARS C1 at 0.26 -> 0.48) | yes |

**Reading (b): replicated.**

