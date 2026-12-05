# Validation of run `large`

- Reports: 1,192,488; diary rows: 2,298,219; official daily rows: 30,684
- Years: [2019, 2020, 2021, 2022, 2023, 2024, 2025]; cities: dhaka_north, dhaka_south, gazipur, narayanganj, chattogram, cumilla, khulna, rajshahi, sylhet, barishal, rangpur, mymensingh
- National series: data/raw/dengue/dghs_annual_cases_deaths.csv

## Calibration of reported admissions

|   year | city        |          m0 |   target_reported |   simulated_reported |   symptomatic_infections | monthly_shape_source              | g_month                                                                          |   ratio |
|-------:|:------------|------------:|------------------:|---------------------:|-------------------------:|:----------------------------------|:---------------------------------------------------------------------------------|--------:|
|   2019 | barishal    | 0.714807    |               261 |                  282 |                     2451 | DGHS year-end releases (verified) | [1.994, 1.994, 1.994, 1.994, 1.994, 1.994, 1.994, 0.663, 0.4, 0.4, 0.4, 0.4]     |   1.08  |
|   2019 | chattogram  | 1.03592     |              2008 |                 1254 |                    11036 | DGHS year-end releases (verified) | [1.606, 1.854, 1.854, 1.854, 1.854, 1.854, 1.854, 1.516, 0.4, 0.4, 0.4, 0.4]     |   0.625 |
|   2019 | cumilla     | 1.85821     |               274 |                  357 |                     3232 | DGHS year-end releases (verified) | [1.936, 1.936, 1.936, 1.936, 1.936, 1.936, 1.936, 0.911, 0.4, 0.4, 0.4, 0.4]     |   1.303 |
|   2019 | dhaka_north | 1.06024     |             30136 |                34492 |                   302002 | DGHS year-end releases (verified) | [2.046, 2.046, 2.046, 2.046, 2.046, 2.046, 1.606, 0.4, 0.4, 0.4, 0.4, 0.74]      |   1.145 |
|   2019 | dhaka_south | 1.35686     |             21656 |                10629 |                    93701 | DGHS year-end releases (verified) | [2.046, 2.046, 2.046, 2.046, 2.046, 2.046, 1.606, 0.4, 0.4, 0.4, 0.4, 0.74]      |   0.491 |
|   2019 | gazipur     | 1.14592     |              1664 |                 1062 |                     9337 | DGHS year-end releases (verified) | [2.046, 2.046, 2.046, 2.046, 2.046, 2.046, 1.606, 0.4, 0.4, 0.4, 0.4, 0.74]      |   0.638 |
|   2019 | narayanganj | 0.111305    |               602 |                  341 |                     3094 | DGHS year-end releases (verified) | [2.046, 2.046, 2.046, 2.046, 2.046, 2.046, 1.606, 0.4, 0.4, 0.4, 0.4, 0.74]      |   0.566 |
|   2019 | khulna      | 1.92503     |               447 |                  222 |                     2000 | DGHS year-end releases (verified) | [1.92, 1.92, 1.92, 1.92, 1.92, 1.92, 1.92, 0.598, 0.4, 0.4, 0.4, 0.513]          |   0.497 |
|   2019 | mymensingh  | 0.865229    |               359 |                  374 |                     3451 | DGHS year-end releases (verified) | [1.909, 1.909, 1.909, 1.909, 1.909, 1.909, 1.909, 1.046, 0.4, 0.4, 0.4, 0.4]     |   1.042 |
|   2019 | rajshahi    | 1.60969     |               344 |                  231 |                     1883 | DGHS year-end releases (verified) | [1.843, 1.843, 1.843, 1.843, 1.843, 1.843, 1.843, 1.318, 0.4, 0.4, 0.4, 0.409]   |   0.672 |
|   2019 | rangpur     | 1.63687     |               440 |                  295 |                     2630 | DGHS year-end releases (verified) | [1.813, 1.813, 1.813, 1.813, 1.813, 1.813, 1.813, 0.812, 0.4, 0.4, 0.4, 0.622]   |   0.67  |
|   2019 | sylhet      | 2.65949     |               331 |                  342 |                     3068 | DGHS year-end releases (verified) | [1.897, 1.897, 1.897, 1.897, 1.897, 1.897, 1.897, 1.097, 0.4, 0.4, 0.4, 0.4]     |   1.033 |
|   2020 | barishal    | 0.688801    |                 2 |                    2 |                       52 | DGHS year-end releases (verified) | [2.5, 2.422, 2.209, 1.204, 0.513, 0.448, 0.448, 0.448, 0.45, 0.541, 1.858, 2.5]  |   1     |
|   2020 | chattogram  | 0.426035    |                19 |                   17 |                      403 | DGHS year-end releases (verified) | [2.5, 2.478, 2.255, 1.096, 0.451, 0.443, 0.443, 0.443, 0.445, 0.627, 1.98, 2.5]  |   0.895 |
|   2020 | cumilla     | 1.11175     |                 3 |                    1 |                       24 | DGHS year-end releases (verified) | [2.147, 2.147, 2.147, 2.147, 1.09, 0.543, 0.401, 0.4, 0.4, 0.4, 2.147, 2.147]    |   0.333 |
|   2020 | dhaka_north | 0.532575    |               548 |                  639 |                    21108 | DGHS year-end releases (verified) | [2.344, 2.344, 2.344, 2.344, 0.814, 0.4, 0.4, 0.4, 0.4, 0.4, 2.344, 2.344]       |   1.166 |
|   2020 | dhaka_south | 0.873684    |               394 |                  460 |                    16020 | DGHS year-end releases (verified) | [2.344, 2.344, 2.344, 2.344, 0.814, 0.4, 0.4, 0.4, 0.4, 0.4, 2.344, 2.344]       |   1.168 |
|   2020 | gazipur     | 0.262066    |                16 |                   16 |                      618 | DGHS year-end releases (verified) | [2.344, 2.344, 2.344, 2.344, 0.814, 0.4, 0.4, 0.4, 0.4, 0.4, 2.344, 2.344]       |   1     |
|   2020 | narayanganj | 3.76488e-17 |                 6 |                    4 |                      301 | DGHS year-end releases (verified) | [2.344, 2.344, 2.344, 2.344, 0.814, 0.4, 0.4, 0.4, 0.4, 0.4, 2.344, 2.344]       |   0.667 |
|   2020 | khulna      | 0.493861    |                 4 |                    3 |                      104 | DGHS year-end releases (verified) | [2.5, 2.5, 2.142, 0.808, 0.437, 0.437, 0.437, 0.437, 0.437, 0.659, 2.5, 2.5]     |   0.75  |
|   2020 | mymensingh  | 0.506825    |                 3 |                    2 |                       88 | DGHS year-end releases (verified) | [1.991, 1.991, 1.991, 1.991, 1.163, 0.676, 0.49, 0.4, 0.4, 0.4, 1.991, 1.991]    |   0.667 |
|   2020 | rajshahi    | 0.975596    |                 3 |                    2 |                       44 | DGHS year-end releases (verified) | [2.484, 2.484, 2.484, 1.912, 0.593, 0.4, 0.4, 0.4, 0.4, 0.4, 2.337, 2.484]       |   0.667 |
|   2020 | rangpur     | 0.538332    |                 4 |                    5 |                       68 | DGHS year-end releases (verified) | [2.493, 2.493, 2.493, 1.951, 0.527, 0.4, 0.4, 0.4, 0.4, 0.4, 2.493, 2.493]       |   1.25  |
|   2020 | sylhet      | 0.708784    |                 3 |                    2 |                       26 | DGHS year-end releases (verified) | [2.5, 2.371, 2.2, 1.788, 0.697, 0.433, 0.433, 0.433, 0.433, 0.433, 1.494, 2.5]   |   0.667 |
|   2021 | barishal    | 0.974905    |                25 |                   26 |                      252 | DGHS year-end releases (verified) | [1.809, 1.809, 1.809, 1.809, 1.809, 1.809, 1.809, 1.132, 0.4, 0.4, 0.4, 0.574]   |   1.04  |
|   2021 | chattogram  | 0.681503    |               195 |                  215 |                     1754 | DGHS year-end releases (verified) | [1.837, 1.837, 1.837, 1.837, 1.837, 1.837, 1.837, 1.008, 0.4, 0.4, 0.4, 0.553]   |   1.103 |
|   2021 | cumilla     | 1.63542     |                27 |                   22 |                      218 | DGHS year-end releases (verified) | [1.76, 1.76, 1.76, 1.76, 1.76, 1.76, 1.76, 0.738, 0.4, 0.4, 0.4, 1.098]          |   0.815 |
|   2021 | dhaka_north | 0.941709    |             13746 |                16664 |                   147915 | DGHS year-end releases (verified) | [1.782, 1.782, 1.782, 1.782, 1.782, 1.782, 1.571, 0.4, 0.4, 0.4, 0.4, 1.782]     |   1.212 |
|   2021 | dhaka_south | 1.04159     |              9878 |                 4407 |                    39163 | DGHS year-end releases (verified) | [1.782, 1.782, 1.782, 1.782, 1.782, 1.782, 1.571, 0.4, 0.4, 0.4, 0.4, 1.782]     |   0.446 |
|   2021 | gazipur     | 1.81906e-12 |               161 |                  213 |                     1857 | DGHS year-end releases (verified) | [1.782, 1.782, 1.782, 1.782, 1.782, 1.782, 1.571, 0.4, 0.4, 0.4, 0.4, 1.782]     |   1.323 |
|   2021 | narayanganj | 3.92529e-17 |                58 |                   36 |                      234 | DGHS year-end releases (verified) | [1.782, 1.782, 1.782, 1.782, 1.782, 1.782, 1.571, 0.4, 0.4, 0.4, 0.4, 1.782]     |   0.621 |
|   2021 | khulna      | 0.971909    |                43 |                   41 |                      464 | DGHS year-end releases (verified) | [1.714, 1.714, 1.714, 1.714, 1.714, 1.714, 1.714, 1.074, 0.4, 0.4, 0.4, 0.993]   |   0.953 |
|   2021 | mymensingh  | 1.63016     |                35 |                   24 |                      266 | DGHS year-end releases (verified) | [1.777, 1.777, 1.671, 1.716, 1.777, 1.777, 1.777, 0.578, 0.4, 0.4, 0.4, 1.303]   |   0.686 |
|   2021 | rajshahi    | 2.35237     |                33 |                   30 |                      226 | DGHS year-end releases (verified) | [1.703, 1.703, 1.703, 1.703, 1.703, 1.703, 1.703, 0.601, 0.4, 0.4, 0.4, 1.703]   |   0.909 |
|   2021 | rangpur     | 1.36667     |                43 |                   42 |                      281 | DGHS year-end releases (verified) | [1.693, 1.693, 1.693, 1.693, 1.693, 1.693, 1.693, 0.596, 0.4, 0.4, 0.4, 1.69]    |   0.977 |
|   2021 | sylhet      | 1.74109     |                32 |                   36 |                      282 | DGHS year-end releases (verified) | [1.808, 1.808, 1.808, 1.783, 1.808, 1.808, 1.509, 0.4, 0.4, 0.4, 0.4, 1.701]     |   1.125 |
|   2022 | barishal    | 1.42696     |               122 |                   47 |                      353 | DGHS year-end releases (verified) | [1.964, 1.964, 1.964, 1.964, 1.964, 1.617, 0.641, 0.4, 0.4, 0.4, 0.515, 1.964]   |   0.385 |
|   2022 | chattogram  | 1.11668     |               937 |                 1011 |                     8819 | DGHS year-end releases (verified) | [1.976, 1.976, 1.976, 1.976, 1.976, 1.779, 0.75, 0.4, 0.4, 0.4, 0.4, 1.947]      |   1.079 |
|   2022 | cumilla     | 2.54282     |               128 |                  149 |                     1416 | DGHS year-end releases (verified) | [1.987, 1.987, 1.987, 1.987, 1.987, 1.388, 0.516, 0.4, 0.4, 0.4, 0.664, 1.987]   |   1.164 |
|   2022 | dhaka_north | 1.40992     |             22831 |                22653 |                   203196 | DGHS year-end releases (verified) | [2.404, 2.404, 2.404, 1.317, 0.515, 0.4, 0.4, 0.4, 0.4, 0.837, 2.404, 2.404]     |   0.992 |
|   2022 | dhaka_south | 1.24154     |             16407 |                18179 |                   160309 | DGHS year-end releases (verified) | [2.404, 2.404, 2.404, 1.317, 0.515, 0.4, 0.4, 0.4, 0.4, 0.837, 2.404, 2.404]     |   1.108 |
|   2022 | gazipur     | 1.07524     |               777 |                  780 |                     6975 | DGHS year-end releases (verified) | [2.404, 2.404, 2.404, 1.317, 0.515, 0.4, 0.4, 0.4, 0.4, 0.837, 2.404, 2.404]     |   1.004 |
|   2022 | narayanganj | 6.78228e-18 |               281 |                  247 |                     2202 | DGHS year-end releases (verified) | [2.404, 2.404, 2.404, 1.317, 0.515, 0.4, 0.4, 0.4, 0.4, 0.837, 2.404, 2.404]     |   0.879 |
|   2022 | khulna      | 1.02155     |               209 |                  263 |                     2002 | DGHS year-end releases (verified) | [1.858, 1.858, 1.858, 1.858, 1.858, 1.818, 0.446, 0.4, 0.4, 0.4, 1.051, 1.858]   |   1.258 |
|   2022 | mymensingh  | 0.701149    |               167 |                  105 |                     1013 | DGHS year-end releases (verified) | [2.132, 1.835, 1.56, 1.459, 1.471, 0.779, 0.423, 0.423, 0.43, 0.43, 1.33, 2.228] |   0.629 |
|   2022 | rajshahi    | 3.10572     |               161 |                  197 |                     1811 | DGHS year-end releases (verified) | [1.797, 1.797, 1.797, 1.797, 1.797, 1.797, 0.4, 0.4, 0.4, 0.4, 1.662, 1.797]     |   1.224 |
|   2022 | rangpur     | 2.18712     |               206 |                   15 |                      147 | DGHS year-end releases (verified) | [1.915, 1.915, 1.915, 1.915, 1.915, 1.173, 0.4, 0.4, 0.4, 0.4, 1.752, 1.915]     |   0.073 |
|   2022 | sylhet      | 1.51481     |               155 |                   50 |                      356 | DGHS year-end releases (verified) | [2.073, 2.073, 2.073, 2.073, 2.073, 1.105, 0.4, 0.4, 0.4, 0.4, 0.815, 2.073]     |   0.323 |
|   2023 | barishal    | 1.1472      |              2220 |                 2775 |                    24585 | DGHS year-end releases (verified) | [1.924, 1.924, 1.924, 1.924, 1.924, 1.741, 1.02, 0.4, 0.4, 0.4, 0.4, 1.924]      |   1.25  |
|   2023 | chattogram  | 1.19359     |              8548 |                 8330 |                    73916 | DGHS year-end releases (verified) | [1.825, 1.825, 1.825, 1.825, 1.825, 1.825, 1.825, 0.595, 0.4, 0.4, 0.4, 1.001]   |   0.974 |
|   2023 | cumilla     | 2.13772     |              1165 |                 1172 |                    10262 | DGHS year-end releases (verified) | [1.715, 1.715, 1.715, 1.715, 1.715, 1.715, 1.715, 0.814, 0.4, 0.4, 0.4, 1.28]    |   1.006 |
|   2023 | dhaka_north | 1.76276     |             64100 |                68605 |                   608253 | DGHS year-end releases (verified) | [2.329, 2.329, 2.329, 2.318, 0.971, 0.604, 0.459, 0.4, 0.4, 0.4, 1.024, 2.329]   |   1.07  |
|   2023 | dhaka_south | 1.13128     |             46064 |                47217 |                   415525 | DGHS year-end releases (verified) | [2.329, 2.329, 2.329, 2.318, 0.971, 0.604, 0.459, 0.4, 0.4, 0.4, 1.024, 2.329]   |   1.025 |
|   2023 | gazipur     | 1.26123     |              7085 |                 6067 |                    53286 | DGHS year-end releases (verified) | [2.329, 2.329, 2.329, 2.318, 0.971, 0.604, 0.459, 0.4, 0.4, 0.4, 1.024, 2.329]   |   0.856 |
|   2023 | narayanganj | 0.731174    |              2561 |                 3116 |                    27469 | DGHS year-end releases (verified) | [2.329, 2.329, 2.329, 2.318, 0.971, 0.604, 0.459, 0.4, 0.4, 0.4, 1.024, 2.329]   |   1.217 |
|   2023 | khulna      | 0.778151    |              1904 |                 1926 |                    16922 | DGHS year-end releases (verified) | [1.742, 1.742, 1.742, 1.742, 1.742, 1.742, 1.742, 0.47, 0.4, 0.4, 0.4, 1.742]    |   1.012 |
|   2023 | mymensingh  | 1.254       |              1527 |                 1129 |                     9818 | DGHS year-end releases (verified) | [1.968, 1.968, 1.968, 1.968, 1.939, 1.678, 0.851, 0.4, 0.4, 0.4, 0.4, 1.968]     |   0.739 |
|   2023 | rajshahi    | 1.57953     |              1464 |                 1282 |                    11362 | DGHS year-end releases (verified) | [1.714, 1.714, 1.714, 1.714, 1.714, 1.714, 1.714, 0.564, 0.4, 0.4, 0.4, 1.714]   |   0.876 |
|   2023 | rangpur     | 1.36151     |              1875 |                  777 |                     7089 | DGHS year-end releases (verified) | [1.938, 1.938, 1.938, 1.938, 1.856, 1.574, 0.793, 0.4, 0.4, 0.4, 0.45, 1.938]    |   0.414 |
|   2023 | sylhet      | 1.77814     |              1410 |                 1032 |                     9065 | DGHS year-end releases (verified) | [1.76, 1.76, 1.76, 1.76, 1.76, 1.76, 1.76, 0.4, 0.4, 0.4, 0.4, 1.76]             |   0.732 |
|   2024 | barishal    | 0.897355    |               653 |                  501 |                     4700 | DGHS year-end releases (verified) | [2.123, 2.123, 2.123, 2.123, 1.645, 0.4, 0.4, 0.4, 0.4, 0.4, 2.123, 2.123]       |   0.767 |
|   2024 | chattogram  | 0.820028    |              2513 |                 2259 |                    19002 | DGHS year-end releases (verified) | [2.113, 2.113, 2.113, 2.113, 2.113, 0.7, 0.4, 0.4, 0.4, 0.4, 0.967, 2.113]       |   0.899 |
|   2024 | cumilla     | 0.693831    |               342 |                  216 |                     1794 | DGHS year-end releases (verified) | [1.988, 1.988, 1.988, 1.988, 1.988, 0.622, 0.4, 0.4, 0.4, 0.4, 1.988, 1.988]     |   0.632 |
|   2024 | dhaka_north | 1.17276     |             22791 |                25939 |                   227992 | DGHS year-end releases (verified) | [2.15, 2.15, 2.15, 2.15, 1.799, 0.4, 0.4, 0.4, 0.4, 0.4, 2.15, 2.15]             |   1.138 |
|   2024 | dhaka_south | 0.75398     |             16378 |                20965 |                   186226 | DGHS year-end releases (verified) | [2.15, 2.15, 2.15, 2.15, 1.799, 0.4, 0.4, 0.4, 0.4, 0.4, 2.15, 2.15]             |   1.28  |
|   2024 | gazipur     | 1.38186     |              2083 |                  911 |                     8202 | DGHS year-end releases (verified) | [2.15, 2.15, 2.15, 2.15, 1.799, 0.4, 0.4, 0.4, 0.4, 0.4, 2.15, 2.15]             |   0.437 |
|   2024 | narayanganj | 0.341934    |               753 |                  829 |                     7448 | DGHS year-end releases (verified) | [2.15, 2.15, 2.15, 2.15, 1.799, 0.4, 0.4, 0.4, 0.4, 0.4, 2.15, 2.15]             |   1.101 |
|   2024 | khulna      | 0.748636    |               560 |                  768 |                     7042 | DGHS year-end releases (verified) | [1.741, 1.741, 1.741, 1.741, 1.741, 1.741, 0.674, 0.4, 0.4, 0.4, 1.1, 1.741]     |   1.371 |
|   2024 | mymensingh  | 1.20228     |               449 |                  495 |                     4228 | DGHS year-end releases (verified) | [2.182, 2.182, 2.182, 2.182, 0.968, 0.4, 0.4, 0.4, 0.4, 0.551, 2.182, 2.182]     |   1.102 |
|   2024 | rajshahi    | 2.01129     |               430 |                  453 |                     3842 | DGHS year-end releases (verified) | [1.676, 1.676, 1.676, 1.676, 1.676, 1.676, 0.747, 0.4, 0.4, 0.4, 1.454, 1.676]   |   1.053 |
|   2024 | rangpur     | 1.03224     |               551 |                  465 |                     3984 | DGHS year-end releases (verified) | [1.882, 1.882, 1.882, 1.882, 1.882, 1.138, 0.4, 0.4, 0.4, 0.4, 1.882, 1.882]     |   0.844 |
|   2024 | sylhet      | 1.00662     |               415 |                  576 |                     5278 | DGHS year-end releases (verified) | [1.924, 1.924, 1.924, 1.924, 1.924, 0.89, 0.4, 0.4, 0.4, 0.4, 1.799, 1.924]      |   1.388 |
|   2025 | barishal    | 1.13706     |               749 |                  862 |                     7798 | DGHS year-end releases (verified) | [1.784, 1.784, 1.784, 1.784, 1.784, 1.784, 0.4, 0.4, 0.4, 0.4, 1.784, 1.784]     |   1.151 |
|   2025 | chattogram  | 1.03123     |              2883 |                 2933 |                    26438 | DGHS year-end releases (verified) | [1.885, 1.885, 1.885, 1.885, 1.885, 1.642, 0.479, 0.4, 0.4, 0.4, 0.985, 1.885]   |   1.017 |
|   2025 | cumilla     | 1.0918      |               393 |                  369 |                     3476 | DGHS year-end releases (verified) | [1.676, 1.676, 1.676, 1.676, 1.676, 1.676, 0.809, 0.4, 0.4, 0.4, 1.517, 1.676]   |   0.939 |
|   2025 | dhaka_north | 1.41845     |             18434 |                20515 |                   181280 | DGHS year-end releases (verified) | [1.824, 1.824, 1.824, 1.824, 1.824, 1.682, 0.4, 0.4, 0.4, 0.4, 1.824, 1.824]     |   1.113 |
|   2025 | dhaka_south | 0.796293    |             13247 |                15244 |                   134458 | DGHS year-end releases (verified) | [1.824, 1.824, 1.824, 1.824, 1.824, 1.682, 0.4, 0.4, 0.4, 0.4, 1.824, 1.824]     |   1.151 |
|   2025 | gazipur     | 0.992382    |              2390 |                 3049 |                    27176 | DGHS year-end releases (verified) | [1.824, 1.824, 1.824, 1.824, 1.824, 1.682, 0.4, 0.4, 0.4, 0.4, 1.824, 1.824]     |   1.276 |
|   2025 | narayanganj | 0.881952    |               864 |                  932 |                     8294 | DGHS year-end releases (verified) | [1.824, 1.824, 1.824, 1.824, 1.824, 1.682, 0.4, 0.4, 0.4, 0.4, 1.824, 1.824]     |   1.079 |
|   2025 | khulna      | 0.928319    |               642 |                  671 |                     6108 | DGHS year-end releases (verified) | [1.706, 1.706, 1.706, 1.706, 1.706, 1.706, 0.614, 0.4, 0.4, 0.4, 1.706, 1.706]   |   1.045 |
|   2025 | mymensingh  | 1.12652     |               515 |                  242 |                     2176 | DGHS year-end releases (verified) | [1.798, 1.798, 1.798, 1.798, 1.798, 1.798, 0.4, 0.4, 0.4, 0.4, 1.798, 1.798]     |   0.47  |
|   2025 | rajshahi    | 1.64072     |               494 |                  437 |                     3899 | DGHS year-end releases (verified) | [1.637, 1.637, 1.637, 1.637, 1.637, 1.637, 0.899, 0.4, 0.4, 0.4, 1.637, 1.637]   |   0.885 |
|   2025 | rangpur     | 0.853368    |               632 |                  682 |                     6130 | DGHS year-end releases (verified) | [1.657, 1.657, 1.657, 1.657, 1.657, 1.657, 0.839, 0.4, 0.4, 0.4, 1.657, 1.657]   |   1.079 |
|   2025 | sylhet      | 0.831882    |               476 |                  461 |                     4122 | DGHS year-end releases (verified) | [1.706, 1.706, 1.706, 1.706, 1.706, 1.706, 1.079, 0.4, 0.4, 0.4, 0.972, 1.706]   |   0.968 |

## Epidemic curves

Peak week by city: barishal 2023-10-21, chattogram 2023-11-04, cumilla 2023-10-28, dhaka_north 2023-09-30, dhaka_south 2024-11-16, gazipur 2025-11-15, khulna 2023-10-21, mymensingh 2023-10-28, narayanganj 2023-10-28, rajshahi 2023-10-28, rangpur 2023-10-21, sylhet 2023-10-14

## Composition (reporter type by true condition)

| reporter_type          |   dengue |   none |   ofi_chikungunya |   ofi_enteric |   ofi_lepto_rickettsial |   ofi_respiratory |   ofi_undifferentiated |   ofi_uti_other |
|:-----------------------|---------:|-------:|------------------:|--------------:|------------------------:|------------------:|-----------------------:|----------------:|
| citizen_breeding_site  |        0 | 359576 |                 0 |             0 |                       0 |                 0 |                      0 |               0 |
| citizen_household_case |     8429 |   8638 |              5611 |         17357 |                   14017 |             66973 |                  37894 |           10556 |
| citizen_self_case      |     9912 |  34836 |              4161 |         12946 |                   10523 |             50252 |                  28071 |            8045 |
| patient_self           |    64773 |      0 |              3706 |         11046 |                    9922 |             42372 |                  24996 |            6854 |
| patient_staff_assisted |   134972 |      0 |              7813 |         22697 |                   20569 |             88342 |                  52052 |           14577 |

## Facility testing

- Overall positivity: 0.360
- Share of positives that are true dengue: 0.937
- Sensitivity of the test record among true dengue: 0.851
- Admitted among confirmed: 0.377

## Symptom prevalence (staff-entered records) against targets

| symptom     |   target_dengue |   sim_dengue |   target_ofi |   sim_ofi |
|:------------|----------------:|-------------:|-------------:|----------:|
| CEFALEIA    |           0.8   |        0.79  |        0.687 |     0.692 |
| MIALGIA     |           0.692 |        0.679 |        0.637 |     0.659 |
| ARTRALGIA   |           0.608 |        0.609 |        0.426 |     0.446 |
| DOR_RETRO   |           0.26  |        0.314 |        0.159 |     0.171 |
| EXANTEMA    |           0.096 |        0.151 |        0.036 |     0.05  |
| NAUSEA      |           0.5   |        0.499 |        0.289 |     0.263 |
| VOMITO      |           0.164 |        0.177 |        0.084 |     0.081 |
| ANOREXIA    |           0.812 |        0.801 |        0.599 |     0.604 |
| DIARREIA    |           0.148 |        0.158 |        0.093 |     0.112 |
| SANGRAMENTO |           0.052 |        0.067 |        0.018 |     0.02  |
| DOR_ABDOM   |           0.116 |        0.126 |        0.147 |     0.181 |
| LETARGIA    |           0.592 |        0.589 |        0.517 |     0.515 |
| DOR_COSTAS  |           0.35  |        0.355 |        0.25  |     0.272 |
| CONJUNTVIT  |           0.1   |        0.11  |        0.08  |     0.107 |
| PETEQUIA_N  |           0.08  |        0.087 |        0.02  |     0.023 |
| TOSSE       |           0.35  |        0.355 |        0.55  |     0.67  |
| CORIZA      |           0.3   |        0.309 |        0.5   |     0.64  |

Synthetic values differ from the targets by design where age mix, the rash timing multiplier and the OFI subtype mix apply.

## Confirmed cases by age group and sex

| age_group   |   share |
|:------------|--------:|
| 0-4         |   0.046 |
| 5-14        |   0.134 |
| 15-29       |   0.363 |
| 30-44       |   0.247 |
| 45-59       |   0.14  |
| 60+         |   0.07  |

- Male share among confirmed: 0.613

## 7-day diary

- Diaries: 632,447; rows: 2,298,219
- Share of diaries answering each follow-up day: d1 0.88, d2 0.73, d3 0.60, d4 0.49, d5 0.39, d6 0.30, d7 0.23

## Onset-to-report delay (days)

| reporter_type          |   mean |   25% |   50% |   75% |
|:-----------------------|-------:|------:|------:|------:|
| citizen_household_case |    1.5 |     1 |     1 |     2 |
| citizen_self_case      |    1.6 |     1 |     1 |     2 |
| patient_self           |    4   |     3 |     4 |     5 |
| patient_staff_assisted |    2.6 |     1 |     2 |     4 |

## Fake reports

- Fake share among citizen case reports: 0.132
- Sybil campaigns: 127 (4,700 reports)

## Maps

- `map_osm.html`: interactive OpenStreetMap heatmaps (confirmed, suspected, Sybil).
- `fig_map_<city>.png`: static scatter of a sample of reports by reporter type.
