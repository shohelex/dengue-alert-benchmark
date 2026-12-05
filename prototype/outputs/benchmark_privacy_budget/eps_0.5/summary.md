# Multi-seed alert benchmark (cross-fitted thresholds)

Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the
other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.

## Facility stream (federated)

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| fed_central | 3.39 ± 0.14 | 2.02 ± 0.03 | 2.48 ± 0.11 |
| fed_federated_fisher | 3.82 ± 0.16 | 2.09 ± 0.06 | 2.29 ± 0.09 |
| fed_federated_stouffer | 3.95 ± 0.23 | 2.27 ± 0.14 | 2.51 ± 0.18 |
| fed_largest_site | 4.56 ± 0.22 | 3.01 ± 0.12 | 3.34 ± 0.12 |
| fed_secagg_dp | 4.82 ± 0.15 | 3.86 ± 0.22 | 4.24 ± 0.25 |
| fed_local_dp | 4.91 ± 0.45 | 5.36 ± 0.10 | 5.36 ± 0.13 |

## All report streams

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| ears_c1 | 2.90 ± 0.15 | 1.98 ± 0.11 | 2.42 ± 0.13 |
| ears_c3 | 3.41 ± 0.22 | 2.46 ± 0.15 | 2.78 ± 0.13 |
| rate_per_100k | 3.91 ± 0.17 | 3.56 ± 0.10 | n/a |
| rt_growth | 4.51 ± 0.06 | 3.14 ± 0.07 | 3.76 ± 0.25 |
| fixed_count_7d | 5.07 ± 0.24 | 5.59 ± 0.10 | 6.24 ± 0.09 |
| fixed_count_14d | 5.47 ± 0.27 | 6.00 ± 0.20 | 6.24 ± 0.15 |
| nea_150m_14d | 6.36 ± 0.13 | 5.94 ± 0.12 | 6.39 ± 0.13 |
| iedcr_500m_14d | 5.97 ± 0.07 | 6.35 ± 0.10 | 6.53 ± 0.13 |
