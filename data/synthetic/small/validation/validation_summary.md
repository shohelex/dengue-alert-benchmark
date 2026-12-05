# Validation of run `small`

- Reports: 168,689; diary rows: 344,069; official daily rows: 1,460
- Years: [2023]; cities: dhaka_north, dhaka_south, chattogram, barishal
- National series: data/raw/dengue/dghs_annual_cases_deaths.csv

## Calibration of reported admissions

|   year | city        |      m0 |   target_reported |   simulated_reported |   symptomatic_infections | monthly_shape_source              | g_month                                                                        |   ratio |
|-------:|:------------|--------:|------------------:|---------------------:|-------------------------:|:----------------------------------|:-------------------------------------------------------------------------------|--------:|
|   2023 | dhaka_north | 1.92228 |             64100 |                66131 |                   582314 | DGHS year-end releases (verified) | [2.314, 2.314, 2.314, 2.314, 1.044, 0.629, 0.464, 0.4, 0.4, 0.4, 0.949, 2.314] |   1.032 |
|   2023 | dhaka_south | 1.34636 |             46064 |                46694 |                   413594 | DGHS year-end releases (verified) | [2.314, 2.314, 2.314, 2.314, 1.044, 0.629, 0.464, 0.4, 0.4, 0.4, 0.949, 2.314] |   1.014 |
|   2023 | chattogram  | 1.73469 |              8548 |                 7153 |                    65701 | DGHS year-end releases (verified) | [2.373, 2.373, 2.373, 2.373, 1.091, 0.675, 0.615, 0.504, 0.4, 0.4, 0.4, 2.373] |   0.837 |
|   2023 | barishal    | 1.51908 |              2220 |                 2309 |                    20925 | DGHS year-end releases (verified) | [2.279, 2.279, 2.279, 2.279, 1.34, 0.82, 0.627, 0.4, 0.4, 0.4, 0.466, 2.279]   |   1.04  |

## Epidemic curves

Peak week by city: barishal 2023-10-28, chattogram 2023-10-28, dhaka_north 2023-10-14, dhaka_south 2023-10-14

## Composition (reporter type by true condition)

| reporter_type          |   dengue |   none |   ofi_chikungunya |   ofi_enteric |   ofi_lepto_rickettsial |   ofi_respiratory |   ofi_undifferentiated |   ofi_uti_other |
|:-----------------------|---------:|-------:|------------------:|--------------:|------------------------:|------------------:|-----------------------:|----------------:|
| citizen_breeding_site  |        0 |  36194 |                 0 |             0 |                       0 |                 0 |                      0 |               0 |
| citizen_household_case |     3235 |    970 |               512 |          1679 |                    1363 |              6328 |                   3490 |            1080 |
| citizen_self_case      |     3747 |   3863 |               401 |          1270 |                     961 |              4710 |                   2659 |             771 |
| patient_self           |    18438 |      0 |               476 |          1361 |                    1313 |              5384 |                   3065 |             851 |
| patient_staff_assisted |    38612 |      0 |              1014 |          2959 |                    2607 |             11290 |                   6329 |            1757 |

## Facility testing

- Overall positivity: 0.526
- Share of positives that are true dengue: 0.969
- Sensitivity of the test record among true dengue: 0.854
- Admitted among confirmed: 0.386

## Symptom prevalence (staff-entered records) against targets

| symptom     |   target_dengue |   sim_dengue |   target_ofi |   sim_ofi |
|:------------|----------------:|-------------:|-------------:|----------:|
| CEFALEIA    |           0.8   |        0.789 |        0.687 |     0.689 |
| MIALGIA     |           0.692 |        0.68  |        0.637 |     0.661 |
| ARTRALGIA   |           0.608 |        0.609 |        0.426 |     0.453 |
| DOR_RETRO   |           0.26  |        0.31  |        0.159 |     0.168 |
| EXANTEMA    |           0.096 |        0.151 |        0.036 |     0.05  |
| NAUSEA      |           0.5   |        0.494 |        0.289 |     0.264 |
| VOMITO      |           0.164 |        0.178 |        0.084 |     0.079 |
| ANOREXIA    |           0.812 |        0.8   |        0.599 |     0.61  |
| DIARREIA    |           0.148 |        0.157 |        0.093 |     0.109 |
| SANGRAMENTO |           0.052 |        0.066 |        0.018 |     0.019 |
| DOR_ABDOM   |           0.116 |        0.125 |        0.147 |     0.182 |
| LETARGIA    |           0.592 |        0.589 |        0.517 |     0.519 |
| DOR_COSTAS  |           0.35  |        0.352 |        0.25  |     0.268 |
| CONJUNTVIT  |           0.1   |        0.107 |        0.08  |     0.11  |
| PETEQUIA_N  |           0.08  |        0.088 |        0.02  |     0.022 |
| TOSSE       |           0.35  |        0.353 |        0.55  |     0.669 |
| CORIZA      |           0.3   |        0.31  |        0.5   |     0.65  |

Synthetic values differ from the targets by design where age mix, the rash timing multiplier and the OFI subtype mix apply.

## Confirmed cases by age group and sex

| age_group   |   share |
|:------------|--------:|
| 0-4         |   0.043 |
| 5-14        |   0.133 |
| 15-29       |   0.361 |
| 30-44       |   0.255 |
| 45-59       |   0.137 |
| 60+         |   0.07  |

- Male share among confirmed: 0.619

## 7-day diary

- Diaries: 99,020; rows: 344,069
- Share of diaries answering each follow-up day: d1 0.87, d2 0.71, d3 0.58, d4 0.46, d5 0.36, d6 0.28, d7 0.21

## Onset-to-report delay (days)

| reporter_type          |   mean |   25% |   50% |   75% |
|:-----------------------|-------:|------:|------:|------:|
| citizen_household_case |    1.5 |     1 |     1 |     2 |
| citizen_self_case      |    1.6 |     1 |     1 |     2 |
| patient_self           |    4   |     3 |     4 |     5 |
| patient_staff_assisted |    2.6 |     1 |     2 |     4 |

## Fake reports

- Fake share among citizen case reports: 0.130
- Sybil campaigns: 11 (370 reports)

## Maps

- `map_osm.html`: interactive OpenStreetMap heatmaps (confirmed, suspected, Sybil).
- `fig_map_<city>.png`: static scatter of a sample of reports by reporter type.
