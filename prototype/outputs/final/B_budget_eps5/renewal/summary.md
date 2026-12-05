# Multi-seed alert benchmark (cross-fitted thresholds)

Penalised mean delay in weeks (mean ± MCSE over held-out seeds) at the threshold chosen on the
other half of the seeds for at most one false alarm per cell-year. Synthetic data; pilot.

## Facility stream (federated)

| Rule | barishal | chattogram | cumilla | dhaka_north | dhaka_south | gazipur | khulna | mymensingh | narayanganj | rajshahi | rangpur | sylhet |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fed_largest_site | 1.33 ± 0.03 | 1.81 ± 0.02 | 1.53 ± 0.03 | 1.90 ± 0.03 | 1.80 ± 0.03 | 1.39 ± 0.02 | 1.50 ± 0.03 | 1.56 ± 0.02 | 1.67 ± 0.03 | 1.52 ± 0.03 | 1.09 ± 0.01 | 1.02 ± 0.02 |
| fed_secagg_dp | 1.63 ± 0.04 | 1.62 ± 0.02 | 1.99 ± 0.05 | 2.00 ± 0.03 | 1.61 ± 0.03 | 1.59 ± 0.02 | 1.78 ± 0.04 | 1.69 ± 0.03 | 1.99 ± 0.04 | 1.60 ± 0.03 | 1.01 ± 0.01 | 1.10 ± 0.02 |
| fed_central | 1.16 ± 0.02 | 3.00 ± 0.03 | 1.32 ± 0.02 | 2.05 ± 0.03 | 1.66 ± 0.03 | 3.30 ± 0.04 | 1.24 ± 0.02 | 1.22 ± 0.02 | 4.03 ± 0.06 | 1.26 ± 0.02 | 0.95 ± 0.01 | 1.02 ± 0.02 |
| fed_central_z | 1.18 ± 0.02 | 3.21 ± 0.04 | 1.32 ± 0.02 | 1.98 ± 0.03 | 1.50 ± 0.03 | 3.45 ± 0.04 | 1.24 ± 0.02 | 1.21 ± 0.02 | 4.14 ± 0.06 | 1.27 ± 0.02 | 0.95 ± 0.01 | 1.02 ± 0.02 |
| fed_federated_fisher | 1.18 ± 0.02 | 3.86 ± 0.04 | 1.33 ± 0.02 | 2.79 ± 0.04 | 2.58 ± 0.05 | 1.22 ± 0.02 | 1.25 ± 0.02 | 1.24 ± 0.02 | 4.42 ± 0.06 | 1.22 ± 0.02 | 0.97 ± 0.01 | 1.02 ± 0.02 |
| fed_federated_stouffer | 1.26 ± 0.03 | 4.04 ± 0.04 | 1.39 ± 0.02 | 3.05 ± 0.04 | 2.90 ± 0.05 | 1.26 ± 0.02 | 1.35 ± 0.03 | 1.31 ± 0.02 | 4.57 ± 0.06 | 1.21 ± 0.02 | 0.97 ± 0.01 | 1.02 ± 0.02 |
| fed_local_dp | 1.99 ± 0.05 | 3.70 ± 0.04 | 2.20 ± 0.05 | 4.35 ± 0.04 | 3.66 ± 0.05 | 2.53 ± 0.03 | 2.69 ± 0.06 | 2.75 ± 0.05 | 2.85 ± 0.05 | 2.95 ± 0.06 | 1.84 ± 0.03 | 1.12 ± 0.02 |
