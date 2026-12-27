# Chance-corrected equity gap: results (post hoc, 26 December 2026)

Design: `prototype/cloud/README.md`, section "Post hoc analyses of 26 December 2026 on the laptop", item 3, written
before these results (see `RUN_LOG.md`). Script: `prototype/tabulate_equity_chance.py`. Files: `equity_chance/`.

**Inputs.** Second simulator: the equity audits rerun on the laptop with every rule's weekly alarms kept; every row is
identical to the archived audit (`RUN_LOG.md`), so these are the paper's own audits. First simulator: the VMs' dataset
was out of reach, so the placebo correction uses the dataset regenerated on the laptop, a different realisation of the
same simulator (same code and seed; six of twelve cities differ). Its observed gaps are close to the paper's (ten-report
rule −10.5 against −10.7 points; count in 7 days at one false-alarm rate −26.6 against −26.7). The pre-onset correction
was also computed on the paper's own audits of both simulators (`equity_chance/archived_side*/`).

**Reading.** As fixed in the design: a gap is *not explained by chance* when both placebo intervals exclude zero with the
sign of the observed gap, and *explained by chance* when they include zero. When one includes zero and the other does
not, it is called *borderline*; this third category was added when reading the results.

**Rules at the planned thresholds, threshold onset.** Low-minus-high gap in percentage points, 95% intervals.

| Rule | Simulator | Observed | Placebo-corrected (clustered) | Placebo, bootstrap | Pre-onset-corrected | Reading |
|---|---|---|---|---|---|---|
| EARS C1, default | 1 (laptop) | +7.8 [+3.0, +12.6] | +12.3 [+6.0, +18.7] | [+3.9, +21.0] | +9.2 [+4.3, +14.2] | not explained by chance |
| EARS C1, default | 2 | +4.6 [+1.1, +8.1] | +2.6 [−5.0, +10.2] | [−4.5, +11.4] | +4.4 [+0.5, +8.3] | explained by chance |
| EARS C1, k = 5 | 1 (laptop) | +1.4 [−3.1, +6.0] | +3.7 [−1.1, +8.4] | [−0.8, +8.2] | +2.6 [−1.9, +7.1] | observed gap not significant |
| EARS C1, k = 5 | 2 | +2.2 [+0.2, +4.2] | +0.8 [−2.5, +4.2] | [−4.4, +5.6] | +2.3 [+0.3, +4.3] | explained by chance |
| IEDCR rule | 1 (laptop) | −9.3 [−12.9, −5.6] | +1.0 [−3.3, +5.2] | [−7.0, +8.7] | +10.6 [+5.9, +15.2] | explained by chance |
| IEDCR rule | 2 | −3.8 [−7.6, +0.0] | −5.2 [−8.2, −2.3] | [−15.0, +4.7] | +13.6 [+9.7, +17.4] | observed gap not significant |
| Rt growth, q = 0.99 | 1 (laptop) | −11.9 [−17.4, −6.5] | −10.6 [−16.7, −4.5] | [−16.0, −5.7] | −4.4 [−9.2, +0.4] | not explained by chance |
| Rt growth, q = 0.99 | 2 | −1.2 [−5.3, +2.8] | −1.8 [−7.1, +3.6] | [−6.4, +3.3] | +1.3 [−2.2, +4.8] | observed gap not significant |
| Ten-report rule | 1 (laptop) | −10.5 [−17.7, −3.3] | −10.5 [−17.7, −3.3] | [−14.8, −6.4] | −8.8 [−15.8, −1.8] | not explained by chance |
| Ten-report rule | 2 | −2.9 [−5.1, −0.8] | −2.8 [−4.8, −0.7] | [−5.5, +0.1] | −3.0 [−5.1, −0.8] | borderline: one interval reaches 0 |

**Rules at one false alarm before onset per cell-year, threshold onset.** Low-minus-high gap in percentage points, 95% intervals.

| Rule | Simulator | Observed | Placebo-corrected (clustered) | Placebo, bootstrap | Pre-onset-corrected | Reading |
|---|---|---|---|---|---|---|
| Count in 7 days | 1 (laptop) | −26.6 [−32.1, −21.1] | −22.0 [−26.9, −17.0] | [−28.0, −15.9] | +5.2 [−0.8, +11.2] | not explained by chance |
| Count in 7 days | 2 | −9.9 [−15.4, −4.5] | −8.4 [−14.0, −2.9] | [−14.3, −2.7] | +5.1 [+0.8, +9.5] | not explained by chance |
| EARS C1, default | 1 (laptop) | +14.3 [+8.8, +19.7] | +15.8 [+10.2, +21.5] | [+7.7, +24.6] | +12.3 [+6.4, +18.2] | not explained by chance |
| EARS C1, default | 2 | +7.2 [+3.2, +11.2] | +5.8 [−0.1, +11.7] | [−1.4, +14.7] | +5.0 [+1.6, +8.4] | explained by chance |
| IEDCR rule | 1 (laptop) | −26.2 [−33.3, −19.1] | −21.7 [−28.1, −15.2] | [−27.3, −15.8] | +8.2 [+1.0, +15.3] | not explained by chance |
| IEDCR rule | 2 | −7.0 [−12.7, −1.3] | −2.4 [−7.1, +2.2] | [−9.8, +4.1] | +15.5 [+11.2, +19.7] | explained by chance |
| Rt growth | 1 (laptop) | −18.6 [−23.1, −14.2] | −16.3 [−21.4, −11.2] | [−21.9, −10.7] | −2.5 [−6.7, +1.6] | not explained by chance |
| Rt growth | 2 | −3.8 [−11.7, +4.1] | −4.4 [−13.2, +4.5] | [−9.9, +1.0] | +6.4 [+0.8, +12.0] | observed gap not significant |

**Rules at the planned thresholds, changepoint onset.** Low-minus-high gap in percentage points, 95% intervals.

| Rule | Simulator | Observed | Placebo-corrected (clustered) | Placebo, bootstrap | Pre-onset-corrected | Reading |
|---|---|---|---|---|---|---|
| EARS C1, default | 1 (laptop) | +4.7 [+0.6, +8.8] | +14.6 [+7.7, +21.5] | [+5.4, +23.4] | +6.3 [+1.9, +10.6] | not explained by chance |
| EARS C1, default | 2 | +2.4 [−1.8, +6.7] | +8.5 [+2.0, +15.0] | [−1.2, +17.6] | +2.5 [−1.8, +6.8] | observed gap not significant |
| EARS C1, k = 5 | 1 (laptop) | −1.6 [−3.8, +0.6] | +1.2 [−0.5, +3.0] | [−2.8, +5.6] | −0.6 [−2.9, +1.6] | observed gap not significant |
| EARS C1, k = 5 | 2 | +0.7 [−1.6, +2.9] | +0.1 [−3.0, +3.2] | [−3.5, +4.0] | +0.7 [−1.7, +3.1] | observed gap not significant |
| IEDCR rule | 1 (laptop) | −19.4 [−23.9, −14.8] | −7.1 [−12.3, −2.0] | [−14.8, −0.1] | +1.3 [−3.8, +6.4] | not explained by chance |
| IEDCR rule | 2 | −5.8 [−13.2, +1.6] | −5.4 [−12.5, +1.7] | [−13.1, +1.5] | +11.3 [+4.8, +17.7] | observed gap not significant |
| Rt growth, q = 0.99 | 1 (laptop) | −16.7 [−21.6, −11.8] | −15.5 [−20.8, −10.3] | [−20.9, −10.4] | −10.1 [−14.4, −5.8] | not explained by chance |
| Rt growth, q = 0.99 | 2 | −3.5 [−9.6, +2.5] | −3.2 [−9.8, +3.4] | [−7.0, +0.8] | −1.3 [−6.9, +4.3] | observed gap not significant |
| Ten-report rule | 1 (laptop) | −8.3 [−15.4, −1.2] | −8.4 [−15.4, −1.4] | [−12.4, −4.8] | −7.0 [−14.0, −0.1] | not explained by chance |
| Ten-report rule | 2 | −0.7 [−1.7, +0.4] | −0.5 [−1.5, +0.5] | [−2.3, +1.5] | −0.7 [−1.7, +0.4] | observed gap not significant |

**Rules at one false alarm before onset per cell-year, changepoint onset.** Low-minus-high gap in percentage points, 95% intervals.

| Rule | Simulator | Observed | Placebo-corrected (clustered) | Placebo, bootstrap | Pre-onset-corrected | Reading |
|---|---|---|---|---|---|---|
| Count in 7 days | 1 (laptop) | −30.9 [−36.7, −25.1] | −25.2 [−30.4, −19.9] | [−31.4, −19.4] | +2.1 [−4.6, +8.9] | not explained by chance |
| Count in 7 days | 2 | −16.2 [−27.1, −5.3] | −13.8 [−26.7, −0.9] | [−19.5, −7.8] | −2.9 [−12.9, +7.1] | not explained by chance |
| EARS C1, default | 1 (laptop) | +15.2 [+9.3, +21.1] | +22.0 [+15.2, +28.9] | [+12.9, +31.0] | +14.2 [+8.1, +20.2] | not explained by chance |
| EARS C1, default | 2 | +8.5 [+3.0, +14.1] | +14.3 [+8.1, +20.5] | [+4.5, +23.9] | +6.7 [+1.8, +11.7] | not explained by chance |
| IEDCR rule | 1 (laptop) | −30.3 [−36.3, −24.4] | −25.7 [−31.5, −20.0] | [−31.5, −19.8] | +5.6 [−0.5, +11.7] | not explained by chance |
| IEDCR rule | 2 | −17.3 [−25.9, −8.8] | −12.5 [−19.9, −5.1] | [−18.9, −6.1] | +2.9 [−4.3, +10.2] | not explained by chance |
| Rt growth | 1 (laptop) | −23.4 [−28.8, −18.0] | −21.4 [−26.8, −16.0] | [−27.4, −15.4] | −8.5 [−13.5, −3.5] | not explained by chance |
| Rt growth | 2 | −9.9 [−19.2, −0.5] | −9.6 [−19.4, +0.2] | [−14.6, −4.5] | −0.9 [−8.5, +6.8] | borderline: one interval reaches 0 |

**What holds.**
- The ten-report rule's lower detection in poorer neighbourhoods is not a chance effect: its chance of detection without
  any epidemic is at most 2.3% in any income third, under both corrections, on both simulators and in the paper's own
  audits (`equity_chance/*/chance_by_third.csv`). Its corrected gap is −10.5 points on the first simulator (not explained by
  chance) and −2.8 on the second (borderline: the bootstrap interval reaches +0.1).
- At one false-alarm rate, the count in 7 days keeps a gap that chance does not explain on both simulators
  (−22.0 and −8.4 points after correction), with both onset definitions.
- The cluster rule at its operational three cases loses its gap on the first simulator once chance is removed
  (−9.3 observed, +1.0 corrected); its detection there is largely chance (placebo chance 23.5% and 33.8% in the
  poorest and richest thirds).
- EARS C1's higher detection in poorer neighbourhoods is generator-dependent after correction with the primary onset
  definition: not explained by chance on the first simulator, explained by chance on the second, at the planned
  threshold and at one false-alarm rate. With the change-point onset at one false-alarm rate, chance explains it on
  neither.

**The two corrections disagree for the count and cluster rules, and the pre-onset one is biased here.** The design
expected the pre-onset correction to understate chance, because it uses quiet weeks. For rules that respond to counts it
does the opposite. Alarms in cell-years without an epidemic are concentrated in a few busy cells. For example, at one
false-alarm rate on the first simulator (laptop), the count in 7 days gives the richest third 1.25 alarm weeks per
non-epidemic cell-year, yet on average only 6.9% of those cell-years alarm in an epidemic's window weeks. The pre-onset formula treats
alarms as independent across weeks and cell-years, so it spreads them evenly and overstates the chance of at least one
alarm. This explanation was found after the results; it is shown by `pre_onset_alarms` against the placebo shares in
the audit files.

**Limits.** Placebo controls are cell-years without an epidemic. They have fewer reports than epidemic cells (mean 22
against 134 reports per cell-year in the richest third, first simulator, laptop), so the placebo may understate the
chance for epidemic cells. On the second simulator, 46 epidemics of the poorest third (of 1,007) have no control
cell-year in their city, third and year and are left out of the placebo correction; none are left out on the first.
Every result here is post hoc.
