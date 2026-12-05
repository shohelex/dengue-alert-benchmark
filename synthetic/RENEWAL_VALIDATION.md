# Validation of the second generator (`renewalsim.py`)

Run of 1 November 2026: seed 7001, `synthetic/configs/renewal.yaml`, 12 city corporations, 2019–2025. No detector had
been run on this generator when this validation was done. The output tables are not in the repository; the run takes under
a minute to reproduce.

## Settings changed during validation

The first run failed these checks, so settings were changed before any detector ran:

| Problem | Change |
|---|---|
| Cases peaked in November–January | Transmission peak moved from week 38 to week 29 |
| Bisection did not converge, because Poisson draws use a varying amount of randomness | Calibrate on expected dynamics, then pick the closest of several stochastic runs |
| DENV-4 dominated in 2023 | Initial susceptibility and import mix changed |
| 3.5 million discarded records, about 9% positivity | Other febrile illness reduced from 0.4 to 0.06 per person-year |
| Too many infections per admission (about 22 million over 7 years in the cities) | Symptomatic and admission probabilities raised |

## Results against real data

| Check | Result | Comparison |
|---|---|---|
| Reported admissions, all city-years | 354,670 simulated | 314,760 target (annual DGHS totals × city shares) |
| City-years with a target of at least 500 within 15% | 21 of 35 | denguesim: 14 of 28 with at least 1,000 official cases |
| Monthly share of cases | Correlation 0.84 with real admissions | Real: EpiST-Shield 2022, 2023, 2025 |
| Peak month | October | Real: September–October, with a broader rise from July |
| Infections, 2023, cities only | 2.4 million | Salje et al. 2019: about 2.4 million a year nationally, all areas |
| Facility positivity | 18% | denguesim: 36% |
| Share of case reports that are true dengue | 55% | denguesim: 37% |
| True-dengue reports per true case | 0.061 | denguesim: 0.05–0.07 |
| 2023 DENV-2 share, Dhaka North | 90% | Real: 65.6% (WHO) to 74.1% (Hasan et al. 2024) |

## Known mismatches, left as they are

- **Serotypes in 2024–2025:** DENV-3 reaches 76% and 97% in Dhaka North, against a real DENV-2 share of 68% in 2024 and
  49% DENV-2, 36% DENV-3 in 2025. Replacement happens too fast.
- **The season is narrower than reality:** too few cases in July and August.
- **The 2023 total is too high:** 168,278 against a target of 140,637.
- Most settings are assumptions, marked in the configuration. The 2023 infection figure covers only
  the cities, so it is a rough check.

The purpose of this generator is to differ in structure from denguesim, not to fit better. Differences in positivity and
in the dengue share of reports are useful for that purpose. The similar yield is **not** independent evidence:
`p_facility_record` (0.06) was chosen after measuring denguesim's yield, so the two generators share that assumption.
