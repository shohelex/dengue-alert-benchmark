# Multi-seed alert benchmark (cross-fitted thresholds)

Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the
other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.

## Facility stream (federated)

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| fed_central | 1.43 ± 0.08 | 1.46 ± 0.03 | 1.68 ± 0.07 |
| fed_federated_fisher | 1.62 ± 0.09 | 1.46 ± 0.06 | 1.66 ± 0.05 |
| fed_federated_stouffer | 1.72 ± 0.09 | 1.62 ± 0.05 | 1.69 ± 0.08 |
| fed_largest_site | 2.04 ± 0.08 | 2.12 ± 0.08 | 2.44 ± 0.11 |
| fed_secagg_dp | 2.72 ± 0.09 | 2.25 ± 0.06 | 3.22 ± 0.13 |
| fed_local_dp | 4.01 ± 0.10 | 4.55 ± 0.16 | 5.24 ± 0.13 |

## All report streams

| Rule | chattogram | dhaka_north | dhaka_south |
|---|---|---|---|
| ears_c1 | 1.95 ± 0.12 | 2.01 ± 0.13 | 1.99 ± 0.13 |
| ears_c3 | 2.26 ± 0.06 | 2.51 ± 0.12 | 2.27 ± 0.06 |
| rt_growth | 2.81 ± 0.10 | 2.45 ± 0.09 | 3.20 ± 0.13 |
| rate_per_100k | 2.72 ± 0.11 | 3.86 ± 0.17 | n/a |
| fixed_count_7d | 3.37 ± 0.18 | 5.85 ± 0.11 | 5.87 ± 0.09 |
| fixed_count_14d | 3.91 ± 0.13 | 6.08 ± 0.09 | 6.06 ± 0.10 |
| iedcr_500m_14d | 4.75 ± 0.13 | 6.54 ± 0.05 | 6.43 ± 0.08 |
| nea_150m_14d | 5.47 ± 0.11 | 6.50 ± 0.06 | 6.35 ± 0.08 |
