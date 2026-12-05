# Multi-seed alert benchmark (cross-fitted thresholds)

Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the
other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.

## Facility stream (federated)

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| fed_central | 3.60 ± 0.10 | 2.15 ± 0.08 | 2.15 ± 0.08 |
| fed_federated_fisher | 4.01 ± 0.09 | 2.18 ± 0.08 | 2.02 ± 0.07 |
| fed_federated_stouffer | 4.27 ± 0.10 | 2.43 ± 0.11 | 2.17 ± 0.08 |
| fed_largest_site | 4.48 ± 0.10 | 2.94 ± 0.10 | 2.96 ± 0.13 |
| fed_secagg_dp | 4.54 ± 0.16 | 3.10 ± 0.13 | 3.86 ± 0.09 |
| fed_local_dp | 5.01 ± 0.20 | 5.25 ± 0.13 | 5.24 ± 0.19 |

## All report streams

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| ears_c1 | 2.80 ± 0.12 | 2.68 ± 0.25 | 2.42 ± 0.06 |
| ears_c3 | 3.48 ± 0.16 | 2.90 ± 0.09 | 2.69 ± 0.05 |
| rate_per_100k | 3.89 ± 0.08 | 3.24 ± 0.09 | n/a |
| rt_growth | 4.88 ± 0.18 | 2.96 ± 0.13 | 3.83 ± 0.10 |
| fixed_count_7d | 5.48 ± 0.11 | 6.17 ± 0.09 | 5.87 ± 0.09 |
| fixed_count_14d | 5.75 ± 0.12 | 6.29 ± 0.11 | 6.00 ± 0.08 |
| iedcr_500m_14d | 6.14 ± 0.09 | 6.64 ± 0.06 | 6.33 ± 0.07 |
| nea_150m_14d | 6.31 ± 0.11 | 6.62 ± 0.07 | 6.22 ± 0.08 |
