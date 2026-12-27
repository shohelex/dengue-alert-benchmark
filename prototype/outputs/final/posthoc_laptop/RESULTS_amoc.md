# AMOC curves, four false-alarm ceilings and workload: second simulator (post hoc, 26 December 2026)

Design: `prototype/cloud/README.md`, section "Post hoc analyses of 26 December 2026 on the
laptop", items 0 to 2, written before any of these results (SHA-256 in `RUN_LOG.md`). Second simulator only: the
first simulator's data do not reproduce on the laptop and its per-seed outputs are on the VMs, which could not be
reached, so the plan's two-generator decision rule is not applied here. Tables below are generated from the CSV files
in `amoc/renewal/` (no number typed by hand). The intervals are Monte Carlo intervals over the 100 seeds, as in the
paper (half-widths at most 0.052 weeks here); they do not cover uncertainty about the simulator.

## Reproduction

- Family A rerun: 1,200 jobs, none failed (08:07 to 13:23). Every table `aggregate_benchmark.py` writes
  (in-sample, cross-fitted, the four paired tables, seeds needed) equals the archived one in all twelve cities,
  largest relative difference 0.
- Ceiling 1 of `tabulate_amoc.py` equals the paper's pooling (`paper/tools/make_results.py` on the archived tables):
  15 rules' pooled delay, sensitivity, false alarms and PPV, and 13 pooled paired differences with their counts of
  slower and faster cities; largest relative difference 0.

## Comparisons at four ceilings

**Rules on all case reports, against EARS C1.** Each cell: paired difference in penalised mean delay (weeks) [95% interval]; cities slower/faster; in brackets the false alarms per cell-year the rule reached. A superscript gives the cities with a threshold under the ceiling, if fewer than 12.

| Rule | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 | Reading |
|---|---|---|---|---|---|
| EARS C1 (reference) | delay 3.63 (0.11) | delay 3.59 (0.12) | delay 3.45 (0.25) | delay 1.08 (1.64) | -- |
| EARS C3 | -0.26 [-0.30, -0.21]<sup>1</sup>; 0/1 (0.17) | -1.23 [-1.28, -1.17]<sup>5</sup>; 0/5 (0.37) | -1.25 [-1.28, -1.21]<sup>10</sup>; 1/9 (0.64) | +1.23 [+1.20, +1.25]; 12/0 (0.87) | depends on the ceiling (- - - +) |
| Rate per 100,000 | -0.45 [-0.49, -0.40]<sup>10</sup>; 3/6 (0.19) | -0.83 [-0.87, -0.79]; 2/9 (0.40) | -1.16 [-1.20, -1.13]; 2/10 (0.63) | +0.40 [+0.38, +0.42]; 7/4 (1.44) | depends on the ceiling (- - - +) |
| Count in 7 days | +0.86 [+0.82, +0.89]; 8/3 (0.14) | +0.71 [+0.68, +0.74]; 8/3 (0.20) | -0.38 [-0.40, -0.35]; 4/8 (0.55) | +1.58 [+1.56, +1.61]; 11/1 (0.90) | depends on the ceiling (+ + - +) |
| Count in 14 days | +1.07 [+1.04, +1.10]; 8/3 (0.15) | +0.71 [+0.68, +0.74]; 6/5 (0.26) | -0.09 [-0.12, -0.06]; 3/8 (0.58) | +1.71 [+1.69, +1.74]; 12/0 (1.03) | depends on the ceiling (+ + - +) |
| IEDCR rule (500 m) | +1.28 [+1.25, +1.32]; 9/1 (0.15) | +0.86 [+0.82, +0.89]; 7/3 (0.28) | +0.04 [+0.00, +0.07]; 4/8 (0.63) | +1.60 [+1.58, +1.62]; 11/0 (1.35) | slower at all four |
| NEA rule (150 m) | +1.85 [+1.81, +1.90]; 12/0 (0.10) | +1.12 [+1.08, +1.16]; 10/0 (0.26) | +0.99 [+0.95, +1.02]; 9/1 (0.39) | +3.22 [+3.19, +3.25]; 12/0 (0.52) | slower at all four |
| Rt growth | +1.57 [+1.54, +1.61]; 12/0 (0.07) | +1.55 [+1.52, +1.58]; 12/0 (0.09) | +1.58 [+1.55, +1.62]; 12/0 (0.16) | +3.85 [+3.82, +3.88]; 12/0 (0.34) | slower at all four |

**Facility-stream modes, against the normal test without noise.** Each cell: paired difference in penalised mean delay (weeks) [95% interval]; cities slower/faster; in brackets the false alarms per cell-year the rule reached. A superscript gives the cities with a threshold under the ceiling, if fewer than 12.

| Rule | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 | Reading |
|---|---|---|---|---|---|
| Normal test without noise (reference) | delay 3.53 (0.08) | delay 3.31 (0.15) | delay 1.85 (0.65) | delay 1.02 (1.49) | -- |
| Central exact test | -0.01 [-0.02, +0.00]; 2/10 (0.11) | -0.12 [-0.13, -0.11]; 1/11 (0.18) | -0.01 [-0.02, -0.00]; 5/4 (0.66) | +0.08 [+0.07, +0.09]; 8/2 (1.41) | depends on the ceiling (0 - - +) |
| Federated, Fisher | -0.10 [-0.11, -0.08]; 9/3 (0.06) | +0.05 [+0.04, +0.07]; 9/3 (0.09) | +0.06 [+0.05, +0.08]; 8/1 (0.57) | +0.05 [+0.05, +0.06]; 10/0 (1.30) | depends on the ceiling (- + + +) |
| Federated, Stouffer | +0.08 [+0.06, +0.10]; 9/3 (0.05) | +0.22 [+0.21, +0.24]; 9/3 (0.08) | +0.16 [+0.15, +0.18]; 9/2 (0.55) | +0.08 [+0.07, +0.09]; 9/0 (1.22) | slower at all four |
| Largest centre only | +0.99 [+0.97, +1.02]; 10/2 (0.06) | -0.02 [-0.05, +0.00]; 7/5 (0.20) | -0.34 [-0.36, -0.33]; 8/3 (0.66) | +0.43 [+0.42, +0.44]; 11/0 (0.83) | depends on the ceiling (+ 0 - +) |
| Secure aggregation + DP | +1.70 [+1.66, +1.73]; 12/0 (0.23) | +0.98 [+0.94, +1.02]; 12/0 (0.46) | +1.24 [+1.21, +1.27]; 9/3 (0.93) | +0.95 [+0.92, +0.97]; 12/0 (1.84) | slower at all four |
| Local DP | +2.42 [+2.38, +2.46]; 12/0 (0.20) | +1.95 [+1.91, +1.99]; 12/0 (0.41) | +2.18 [+2.14, +2.21]; 12/0 (0.93) | +1.88 [+1.85, +1.91]; 12/0 (1.67) | slower at all four |

Reading, as designed: a comparison is stable when its pooled interval excludes zero with the same sign at all four
ceilings, and depends on the operating point otherwise.

- **Stable.** The NEA rule, Rt growth and the IEDCR rule are slower than EARS C1 at all four ceilings (the IEDCR rule
  only just at the ceiling of 1, where it is slower in 4 cities and faster in 8). Both modes that add noise, secure
  aggregation + DP and local DP, are slower than the normal test without noise at all four ceilings, by 0.95 to 2.42
  weeks: the cost of privacy (RQ4) does not depend on the operating point. Federated Stouffer is slower at all four, by
  0.08 to 0.22 weeks.
- **Depends on the ceiling.** EARS C3, the rate rule and both count rules against EARS C1; the central exact test,
  Fisher and the largest centre against the normal test. For the central exact test and Fisher the differences stay
  within 0.12 weeks of zero.
- **The count rules** are faster than EARS C1 only at the ceiling of 1 (count in 7 days -0.38 weeks, count in 14
  days -0.09), where they ran at more than twice EARS C1's false-alarm rate (0.55 and 0.58 against 0.25). At 0.25 and
  0.5, where their rates were closer to EARS C1's (0.14 to 0.26 against 0.11 and 0.12), they were 0.71 to 1.07 weeks
  slower; at 2, where EARS C1 ran at 1.64 against their 0.90 and 1.03, they were 1.58 and 1.71 weeks slower. On the
  second simulator too, then, the count rules are slower than EARS C1 at three of the four ceilings, which is the
  direction the first simulator gave at the ceiling of 1.
- **Why EARS C1 runs below the ceiling.** EARS C1 thresholds 5.0 and 5.5 (mean over 100 seeds): in 10 of 12 cities 5.0 gives 1.00-1.42 false alarms per cell-year and 5.5 gives 0.03-0.27; the others: dhaka_south 0.98 and 0.25; rangpur 0.87 and 0.02. EARS C1 divides by the standard deviation of the seven baseline weeks,
  floored at 0.2 (`dengue_alerts/alerts.py`, `_ears`), and the benchmark alarms when the score is at least the
  threshold (`cellbench.py`). One report after seven weeks without any scores exactly (1 - 0) / 0.2 = 5.0, so it
  alarms at 5.0 and not at 5.5: the jump is in the detector on sparse cell counts, not only in the grid. Under the
  ceiling of 1, EARS C1 therefore runs at 0.25 false alarms per cell-year (pooled); under the ceiling of 2, at 1.64.
  The Discussion already says that EARS C1 "ran well below the ceiling" and that the lead of other rules "may partly
  reflect their higher false-alarm rates"; these numbers show how much.

## Workload

**Workload at the cross-fitted thresholds.** Each cell: alerts per city-week; alerts per 100,000 residents per month, mean (range over the cities); of which outside injected outbreaks. A superscript gives the cities with a threshold under the ceiling, if fewer than 12.

| Rule | Ceiling 0.25 | Ceiling 0.5 | Ceiling 1 | Ceiling 2 |
|---|---|---|---|---|
| EARS C1 (reference) | 1.0; 0.33 (0.15-1.02); 0.11 | 1.0; 0.33 (0.16-1.02); 0.11 | 1.9; 0.75 (0.17-5.68); 0.36 | 8.5; 3.40 (0.88-10.07); 2.10 |
| EARS C3 | 9.3<sup>1</sup>; 5.71 (5.71-5.71); 0.54 | 3.7<sup>5</sup>; 2.57 (1.24-5.71); 0.63 | 4.8<sup>10</sup>; 2.32 (0.98-5.71); 0.84 | 6.5; 2.15 (1.04-5.71); 0.83 |
| Rate per 100,000 | 1.9<sup>10</sup>; 1.02 (0.34-2.83); 0.28 | 3.5; 1.52 (0.38-6.02); 0.54 | 4.4; 1.85 (0.53-6.02); 0.74 | 8.3; 3.81 (0.60-12.25); 2.08 |
| Count in 7 days | 1.2; 0.57 (0.08-2.81); 0.16 | 1.5; 0.61 (0.11-2.81); 0.19 | 3.1; 1.17 (0.37-2.81); 0.55 | 5.8; 2.10 (0.62-12.25); 1.09 |
| Count in 14 days | 1.6; 0.83 (0.09-5.86); 0.18 | 2.2; 0.97 (0.19-5.86); 0.28 | 3.9; 1.64 (0.37-5.86); 0.66 | 5.9; 2.30 (0.65-5.86); 1.10 |
| IEDCR rule (500 m) | 1.5; 0.80 (0.04-5.31); 0.21 | 2.2; 0.97 (0.14-5.31); 0.32 | 3.9; 1.62 (0.35-5.31); 0.72 | 6.4; 2.64 (0.58-5.31); 1.44 |
| NEA rule (150 m) | 0.7; 0.35 (0.04-1.65); 0.11 | 1.5; 0.57 (0.08-1.65); 0.26 | 2.3; 0.66 (0.24-1.65); 0.33 | 3.1; 0.72 (0.24-1.65); 0.38 |
| Rt growth | 0.7; 0.22 (0.03-0.91); 0.05 | 0.9; 0.23 (0.03-0.91); 0.06 | 1.3; 0.26 (0.03-0.91); 0.08 | 2.2; 0.34 (0.03-0.98); 0.15 |
| Normal test without noise (reference) | 1.0; 0.39 (0.10-1.50); 0.07 | 1.9; 0.84 (0.15-6.65); 0.18 | 3.9; 1.99 (0.15-6.65); 0.77 | 8.6; 3.15 (0.99-6.65); 1.53 |
| Central exact test | 1.2; 0.45 (0.11-1.67); 0.09 | 2.1; 0.86 (0.17-6.26); 0.20 | 3.9; 1.97 (0.17-6.26); 0.77 | 8.1; 2.99 (0.82-6.26); 1.46 |
| Federated, Fisher | 1.0; 0.37 (0.13-1.41); 0.05 | 1.6; 0.73 (0.13-5.72); 0.14 | 3.8; 1.95 (0.13-5.72); 0.80 | 7.6; 2.83 (0.82-5.72); 1.37 |
| Federated, Stouffer | 0.9; 0.33 (0.12-1.31); 0.05 | 1.5; 0.69 (0.12-5.59); 0.13 | 3.6; 1.87 (0.12-5.59); 0.76 | 7.3; 2.69 (0.79-5.59); 1.28 |
| Largest centre only | 1.0; 0.54 (0.06-4.45); 0.09 | 1.9; 0.99 (0.06-4.45); 0.27 | 4.4; 1.75 (0.43-4.45); 0.70 | 5.1; 2.01 (0.64-4.45); 0.86 |
| Secure aggregation + DP | 1.0; 0.41 (0.10-1.26); 0.28 | 2.0; 0.76 (0.22-2.16); 0.56 | 3.8; 1.50 (0.39-4.06); 1.15 | 7.2; 2.91 (0.81-7.74); 2.29 |
| Local DP | 0.8; 0.31 (0.07-0.69); 0.25 | 1.5; 0.63 (0.14-1.82); 0.52 | 3.5; 1.41 (0.29-3.47); 1.18 | 6.3; 2.41 (0.65-5.93); 2.02 |

At the ceiling of 1, a city gets 1.3 (Rt growth) to 4.8 (EARS C3) alerts a week from the rules on all case
reports, and 3.5 to 4.4 from the facility-stream modes, which is 0.26 to 2.32 alerts per 100,000 residents per month
on average. Of the alerts of the rules on all reports, 31% (Rt growth) to 50% (NEA rule) fall outside injected
outbreaks (ratio of the means in the table); for the two modes with noise, 77% and 84%. The design's unit, alerts per 1,000 residents per month, is in the CSV files
(`workload*.csv`); the table gives 100 times it.

## Figures (draft: 300 dpi, RGB, LZW, Arial)

- `amoc/renewal/fig_amoc_all_reports.tif`: pooled AMOC curve of each rule on all case reports (vermillion circles)
  against EARS C1 (blue squares); dashed lines at the four ceilings; dotted where neighbouring thresholds are more
  than 0.5 false alarms per cell-year apart (no threshold gives the rates in between).
- `amoc/renewal/fig_amoc_facility.tif`: the same for the facility-stream modes against the normal test without noise.
- `amoc/renewal/fig_amoc_ceilings.tif`: the paired differences of the tables above, one marker per ceiling (light to
  dark blue, and circle, square, triangle, diamond, for 0.25 to 2); hollow where fewer than twelve cities have a
  threshold under the ceiling. The 95% intervals are narrower than the markers.

A pooled curve point is the mean over cities at one threshold of the grid. For the count rules the same count
gives very different false-alarm rates in large and small cities, so their pooled curves mix operating points and
lie above EARS C1's everywhere, while the comparison with thresholds chosen per city (the tables and the third
figure) favours them at the ceiling of 1. The tables, not the pooled curves, are the comparison of the paper.

Scripts: `prototype/tabulate_amoc.py` (tables), `prototype/plot_amoc.py` (figures).
