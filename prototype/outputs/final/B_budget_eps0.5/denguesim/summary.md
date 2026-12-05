# Multi-seed alert benchmark (cross-fitted thresholds)

Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the
other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.

## Facility stream (federated)

| Rule | barishal | chattogram | cumilla | dhaka_north | dhaka_south | gazipur | khulna | mymensingh | narayanganj | rajshahi | rangpur | sylhet |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fed_central_z | 1.65 ± 0.03 | 3.68 ± 0.04 | 1.32 ± 0.03 | 2.06 ± 0.03 | 1.75 ± 0.03 | 1.33 ± 0.02 | 1.26 ± 0.02 | 1.67 ± 0.03 | 2.96 ± 0.05 | 1.18 ± 0.02 | 1.06 ± 0.01 | 4.72 ± 0.08 |
| fed_federated_fisher | 1.65 ± 0.03 | 3.78 ± 0.04 | 1.25 ± 0.02 | 2.23 ± 0.03 | 1.93 ± 0.04 | 1.33 ± 0.02 | 1.25 ± 0.02 | 1.69 ± 0.03 | 3.14 ± 0.05 | 1.13 ± 0.02 | 1.06 ± 0.01 | 4.72 ± 0.08 |
| fed_federated_stouffer | 1.65 ± 0.03 | 4.04 ± 0.04 | 1.25 ± 0.02 | 2.40 ± 0.03 | 2.06 ± 0.04 | 1.24 ± 0.01 | 1.27 ± 0.02 | 1.70 ± 0.03 | 3.30 ± 0.05 | 1.14 ± 0.02 | 1.09 ± 0.01 | 4.72 ± 0.08 |
| fed_central | 1.65 ± 0.03 | 3.43 ± 0.04 | 1.32 ± 0.03 | 2.18 ± 0.03 | 1.95 ± 0.04 | 1.31 ± 0.02 | 3.25 ± 0.06 | 1.68 ± 0.03 | 2.76 ± 0.05 | 1.17 ± 0.02 | 1.07 ± 0.01 | 4.72 ± 0.08 |
| fed_largest_site | 1.74 ± 0.04 | 4.40 ± 0.04 | 1.41 ± 0.02 | 3.04 ± 0.03 | 2.79 ± 0.04 | 1.35 ± 0.02 | 1.40 ± 0.03 | 1.84 ± 0.03 | 1.37 ± 0.03 | 1.28 ± 0.02 | 1.28 ± 0.01 | 4.72 ± 0.08 |
| fed_secagg_dp | 4.52 ± 0.06 | 4.20 ± 0.04 | 4.39 ± 0.06 | 4.23 ± 0.04 | 4.15 ± 0.05 | 4.20 ± 0.04 | 4.42 ± 0.07 | 4.37 ± 0.05 | 4.30 ± 0.06 | 4.19 ± 0.06 | 4.21 ± 0.04 | 4.64 ± 0.09 |
| fed_local_dp | 4.68 ± 0.06 | 4.81 ± 0.04 | 4.60 ± 0.06 | 4.72 ± 0.04 | 4.71 ± 0.05 | 4.64 ± 0.04 | 4.83 ± 0.07 | 4.75 ± 0.05 | 4.72 ± 0.07 | 4.71 ± 0.06 | 4.78 ± 0.04 | 4.79 ± 0.08 |
