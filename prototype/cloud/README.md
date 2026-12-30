# Final runs on the university cloud VMs

Runs of `paper/ANALYSIS_PLAN.md` (sections 4 and 8), on seven Ubuntu 24.04 VMs (4 x 16 vCPU / 64 GB, 3 x 8 vCPU / 16 GB).

1. Each VM receives `git archive` of the approved commit in `~/dengue_alerts`, with that hash in `~/dengue_alerts/COMMIT`,
   and installs `prototype/requirements-lock.txt` in `~/dengue_alerts/.venv`. No credentials are copied to the VMs.
2. Each VM generates the three generator runs itself into `~/dengue_alerts_data` (denguesim `large`, `large_2019_2023`, and
   `renewal`). The generators are deterministic for a fixed environment; `data_checksums.md5` must match on every VM.
3. `make_jobs.py` writes one job list per VM; `worker.sh` runs it with N slots (16 GB VMs: 7; 64 GB VMs: 12-15).
   Peak memory per job was 1.8 GB (Dhaka North) in the smoke test on seed 9001.
4. Outputs (`~/runs/<family>/<generator>/seed_<s>/<city>/`) are collected and aggregated with
   `aggregate_benchmark.py`, per family and generator.

## Post hoc runs of 21 December 2026: income gradient and one false-alarm rate

Not in the analysis plan. It tests whether the equity gap follows from the income
gradient assumed in the simulators. The design below was fixed and committed before the runs.

1. **Gradient varied.** Both simulators assume that reporting rises with neighbourhood income. Each is run again
   with its gradient at 0, 0.5 and 2 times the value of the final runs (multiplier 1 is the final run itself):
   first simulator, `reporting.citizen_effort_ses_coefficient` 0.6 and `reporting.smartphone_ses_log_odds_ratio`
   0.5, both scaled (`synthetic/configs/large_gradient_x*.yaml`); second simulator, `citizen_ses_log_ratio` 0.4
   (`renewalsim.py --citizen-ses-log-ratio`). Seeds are those of the final runs. Transmission, patients and the
   latent truth must be identical in every run of a simulator, so that only the reports differ; this is checked
   by comparing the checksums of `latent_cell_week` (and `official_daily` on the first simulator) with
   `data_checksums.md5`.
2. **Audit.** `run_equity.py` as in the final runs (same rules and thresholds, both onset definitions), on the
   four datasets of each simulator. The outcome is the difference in the share of natural cell epidemics detected
   between the poorest and the richest third of neighbourhoods, with the two-way clustered standard error.
3. **One false-alarm rate.** `--match-false-alarms 1` adds a second audit in which, in each city, each rule runs
   at the threshold of its grid whose false alarms before onset per cell-year are closest to 1, the ceiling of the
   benchmark. Grids and the tie rule are in the docstring of `run_equity.py`. Thresholds are chosen from false
   alarms only and on the cell-years that are scored; false alarms are reported by income third.
4. **Reading.** A gap that is within its interval of zero at multiplier 0 and grows with the multiplier follows
   from the assumed gradient. A gap that remains at multiplier 0 does not.

`gradient_sweep.sh` runs each step; `prototype/tabulate_gradient_sweep.py` makes the tables. Outputs are in
`prototype/outputs/final/side_gradient/`; checksums of the new datasets in `data_checksums_gradient.md5`.

A third post hoc analysis needs no run. `prototype/tabulate_fixed_counts.py` scores the cluster rules at their own
counts (IEDCR rule at three cases, Singapore rule at two) from the per-seed outputs of the final runs. It was written
after the commit that fixed the design above. Its comparison with EARS C1 allowed the rule's own false-alarm rate was
added after the comparison with EARS C1 at the ceiling had been seen; the procedure was fixed before its results were
computed. Outputs: `prototype/outputs/final/A_main_eps1.5/fixed_counts.csv` and `fixed_counts_by_city.csv`.

## Post hoc analyses of 26 December 2026 on the laptop: AMOC curves, workload, chance-corrected equity gap

Not reported so far. AMOC curves and alerts per 1,000 residents per month are secondary measures of the analysis plan
(section 2) that the paper left out; the chance correction of the equity audit is new. The VMs could not be reached,
so the runs are made on the laptop (WSL Ubuntu, the versions of `prototype/requirements-lock.txt`, `git archive` of
`b1a682e` for the benchmark and of `4e59f36` for the equity audit). This design was written before any of its
results were computed; its SHA-256 is recorded in the run log.

0. **Reproduction first.** On the laptop the second simulator's dataset matches `data_checksums.md5` (4 of 4 files);
   the first simulator's does not (2019, 2021 and 2022 differ in Dhaka North, Dhaka South, Gazipur, Narayanganj and
   Rangpur), so the first simulator's runs cannot be repeated there.
   - Family A of the second simulator is run again (1,200 jobs, the commands of `make_jobs.py`) through
     `prototype/run_benchmark_counted.py`, which writes the planned outputs unchanged and adds `alert_counts.csv`
     (alerts and cell-weeks outside the injected outbreaks for every row of `amoc.csv` and `federated_amoc.csv`).
     The rerun is aggregated with `prototype/aggregate_benchmark.py`; its `in_sample.csv` and `cross_fitted.csv` must
     equal those in `prototype/outputs/final/A_main_eps1.5/renewal/` (relative difference below 1e-9), first for
     Sylhet, whose 100 seeds run first, then for all cities. If they do not, nothing below is computed from it.
   - The equity audit of the second simulator is run again with `run_equity.py` of `4e59f36` (`--onset threshold`
     and `changepoint`, `--match-false-alarms 1`) through `prototype/run_equity_alarms.py`, which also keeps every
     row's weekly alarms. Its rows must equal the archived `detail.csv.gz` (`side_gradient/equity_renewal_*`, and
     `side/equity_renewal_*` for the planned audit), or the placebo correction below is not computed.
1. **AMOC curves.** For every city, rule and grid threshold: the mean over the 100 seeds of false alarms per
   cell-year, penalised mean delay and sensitivity; the pooled curve is the unweighted mean over the twelve cities at
   each threshold, the pooling of the paper. All-stream rules and facility-stream modes, as in the RQ1 and RQ4 tables.
   The paper's procedure is then repeated at four false-alarm ceilings, 0.25, 0.5, 1 and 2 per cell-year:
   `aggregate_benchmark.cross_fitted` and `paired_cross_fitted` (threshold chosen on half of the seeds, scored on the
   other half) against EARS C1 (all streams) and against `central_z` (facility stream), pooled as in
   `paper/tools/make_results.py` (unweighted mean over cities, MCSE = sqrt(sum of MCSE^2) / 12, interval +-1.96 MCSE).
   The ceiling of 1 must give the paper's numbers. Reading: a comparison is stable when its pooled interval excludes
   zero with the same sign at all four ceilings, and depends on the operating point otherwise. The two-generator
   decision rule of the plan is not applied while the first simulator's per-seed outputs are out of reach.
2. **Workload.** At the cross-fitted thresholds of each ceiling: alerts (flagged cell-weeks, inside or outside
   injected outbreaks) per 1,000 residents per month, = alerts in the 52-week season / 12 / (population of the city's
   cells in `cells.csv` / 1,000), and alerts per city-week, = alerts / 52; mean over the seeds scored, pooled as above.
3. **Chance-corrected equity gap.** An epidemic counts as detected when the rule alarms at least once from four weeks
   before to eight weeks after onset (up to 13 weeks, clipped to the year). A rule that alarms often detects some
   epidemics by chance, and the income thirds differ in false alarms. For every rule of both audits (planned
   thresholds; one false-alarm rate) and both onset definitions:
   a. **Placebo windows** (primary; needs the weekly alarms). The chance of detecting epidemic e is the share of
      cell-years of the same city, income third and year without an epidemic that have at least one alarm in e's
      window weeks. Excess detection of e = detected (0 or 1) minus that chance. Epidemics with no such cell-year are
      left out and counted.
   b. **Pre-onset rate** (secondary; from the archived rows, so on both simulators and every archived audit,
      gradient runs included). Chance = 1 - (1 - p)^w, with w the length of e's window and p the alarms per week
      before onset in e's city and income third (sum of `pre_onset_alarms` / sum of `pre_onset_weeks`). These are
      quiet weeks, so this understates the chance in the season.
   The outcome is the low-minus-high gap in mean excess detection, with the two-way clustered standard error of
   `equity.clustered_gap_se` (cell and year; the chance is held fixed) and, for (a), a bootstrap over cells within
   city and income third (2,000 replicates, seed 20261226, percentile interval) that includes the chance's own
   uncertainty. Reading: the observed gap is not explained by chance alarms when the corrected gap's intervals (both
   intervals for a) exclude zero with the sign of the observed gap; it is explained by them when the corrected
   interval includes zero. First simulator: (b) on the archived audits; (a) on the VMs' dataset if it can be
   retrieved, otherwise on the dataset regenerated on the laptop, a different realisation of the same simulator,
   with its own observed gap reported beside it.
4. **Not done here:** the first simulator's AMOC curves and workload (they need the per-seed outputs on the VMs),
   the share of false alarms during natural transmission, and the Recife delay distributions.
5. **Share of case reports that are dengue** (added on 26 December 2026 at 08:29, before its code and runs). The paper
   explains the simulators' disagreement on the count rules by this share (37.0% of the benchmark's case reports on
   the first simulator, 54.8% on the second, all years; measured on the laptop's datasets, the first simulator's
   differing in three years) and says the explanation was not tested. Test: the second simulator is run again with
   more other febrile illness, so that 37% of case reports are dengue. `renewalsim.py --ofi-per-person-year X` keeps
   every epidemic and redraws only the reports from a stream of their own, as `--citizen-ses-log-ratio` does;
   X = 0.06 x [(1 - 0.37) / 0.37] / [(1 - 0.548) / 0.548] = 0.1239, and the realised share is reported. `latent_cell_week` must equal the final run's (checksum in `data_checksums.md5`), and the code change
   must leave the final and gradient datasets unchanged (their checksums). Family A is run on the new dataset
   (1,200 jobs, the commands of `make_jobs.py`). Outcome: RQ1's primary endpoint, the paired cross-fitted difference
   in penalised delay against EARS C1 at a ceiling of one false alarm per cell-year, pooled over cities, for the
   count in 7 days and in 14 days; the other rules and every rule's sensitivity are reported beside them. Reading:
   the explanation is supported if both count rules become slower than EARS C1 (pooled interval above zero), as on
   the first simulator; partly supported if both differences rise from the final run's but an interval does not lie
   above zero; not supported otherwise. Only the overall share is matched: the first simulator's citizen reports are
   5.6% dengue and its facility reports 93.7%, the second's 18.3% and 86.4%, and raising other febrile illness lowers
   both of the second's. The facility-stream results (RQ4) change too and are reported without a reading.

6. **Share of case reports that are dengue at two more levels** (added on 26 December 2026 at 22:56, after the
   result of item 5 and before the code and runs of this item). Item 5 tested one share. To see whether the count
   rules' difference against EARS C1 changes steadily with the share, the second simulator is run at two more
   levels, s = 46% and 30% of case reports dengue, with X from item 5's formula,
   X = 0.06 x [(1 - s) / s] / [(1 - 0.548) / 0.548]: 0.0854 for s = 0.46 and 0.1697 for s = 0.30 (datasets
   `renewal_ofi0.0854` and `renewal_ofi0.1697`, seed 7001); the realised shares are reported. The checks
   (`latent_cell_week` equal to the final run's), the run (family A, 1,200 jobs per dataset, the commands of
   `make_jobs.py`) and the outcome are those of item 5. With the final run (54.8%) and item 5 (37.1%) there are four
   levels, and two of them are known when this is written: count in 7 days -0.38 and +1.10 weeks, count in 14 days
   -0.09 and +1.09. Reading: a steady change with the share is supported if, for both count rules, the pooled
   difference rises at each step from the highest share to the lowest, with the 95% intervals of neighbouring levels
   not overlapping; partly supported if both differences are higher at 30% than at 54.8% but a step does not rise so;
   not supported otherwise. Reported beside it, without a reading: the highest share at which each count rule's pooled
   interval lies above zero, the split of each change between the rule and EARS C1 (as in `RESULTS_dengue_share.md`),
   every rule's sensitivity, the facility-stream results (RQ4) and the four ceilings of item 1. One simulated dataset
   per level, second simulator only, as in item 5.

7. **The first simulator at the second simulator's share of dengue** (added on 27 December 2026 at 17:54, before any
   result of item 6 and before the code and runs of this item). Item 5 lowered the second simulator's share to the
   first's; this item raises the first simulator's to the second's (54.8%), so that the explanation is tested in both
   directions. The first simulator draws other febrile illness after each year's transmission, patients and official
   counts, from the same yearly random stream (`synthetic/run.py`, `ofi_streams`), so changing its rate changes only
   the reports. Two datasets are generated on the VMs with `synthetic/` of the current commit (`param_overrides`, added
   in `4e59f36`, changes nothing when unused), seed 20261020: `large` as planned, and `large_ofi0.1453` with
   `clinical.ofi_incidence_per_person_year` = 0.30 x [(1 - 0.548) / 0.548] / [(1 - 0.370) / 0.370] = 0.1453 instead of
   0.30; the realised shares are reported. Checks: the 31 files of `large` against `data_checksums.md5`, reported
   either way (if all match, the regenerated `large` is the paper's dataset; if not, it is another realisation of the
   same simulator, as on the laptop, and the comparison below uses it, not the archived results); `latent_cell_week`
   and `official_daily` of `large_ofi0.1453` equal to those of `large`; each VM's datasets equal to the others'.
   Family A (1,200 jobs per dataset, the commands of `make_jobs.py`, through `run_benchmark_counted.py`) on both.
   Outcome: RQ1's primary endpoint (paired cross-fitted difference in penalised delay against EARS C1 at a ceiling of
   one false alarm per cell-year, pooled over cities) for the count in 7 days and in 14 days on `large_ofi0.1453`,
   against the same on the regenerated `large`. Reading: the explanation is supported in this direction if both count
   rules become faster than EARS C1 (pooled interval below zero), as on the second simulator; partly supported if both
   differences fall from those on the regenerated `large` but an interval does not lie below zero; not supported
   otherwise. Reported beside it, without a reading: the split of each change between the rule and EARS C1, every
   rule's sensitivity, the facility stream (RQ4), and the four ceilings and workload of items 1 and 2 on both datasets
   (the regenerated `large` gives the first simulator's results of items 1 and 2, so their two-generator reading can be
   made). Only the overall share is matched: the first simulator's citizen reports are 5.6% dengue and its facility
   reports 93.7%, the second's 18.3% and 86.4%.

8. **Independent datasets of both simulators** (added on 27 December 2026 at 18:44, after the result of item 6 and
   before any result of item 7, and before the code and runs of this item). The benchmark's 100 seeds vary the
   injected outbreaks, their thinning and the privacy noise on one simulated dataset per simulator. The natural
   epidemics, the income map and the background reports come from a single run of each generator, so the paper's
   Monte Carlo intervals leave out their variation; in item 6 the facility stream's reference moved by 0.28 weeks
   between two datasets. Six datasets are generated, all settings as planned except the seed: the first simulator
   with seeds 20261021 and 20261022 (`large.yaml` with only `run_name` and `seed` changed; on every VM, identical on
   all of them, as in item 7); the second with seeds 7002 and 7003 (`renewal.yaml`, `renewalsim.py` of `8112d22`, on
   the laptop, which reproduces it exactly); and the second with seeds 7002 and 7003 at other febrile illness 0.1239
   per person-year (item 5's value). Family A on each (1,200 jobs, the commands of item 7). Outcomes at the ceiling of
   one false alarm per cell-year, with the paper's pooling: (a) the seven RQ1 comparisons against EARS C1 and the six
   RQ4 comparisons against `fed_central_z`, on each dataset of each simulator (the planned one and the two new ones);
   (b) for the two count rules, the change in the difference against EARS C1 from the planned share to 37% on seeds
   7002 and 7003 (on seed 7001 it is item 5). Reading of (a): a planned result is replicated on a simulator when the
   pooled interval on each new dataset excludes zero with the planned sign, or includes zero where the planned
   interval did; a verdict of the plan's two-simulator rule is replicated when both simulators' results behind it
   are. Reported beside it: each pooled difference's standard deviation over the three datasets of a simulator,
   against its Monte Carlo standard error, and sensitivity and false alarms. Reading of (b): the explanation of
   items 5 and 6 is replicated when, on both new seeds, both count rules' difference is higher at 37% than at the
   planned share with the 95% intervals not overlapping; partly replicated when this holds on one seed or for one
   rule only; not replicated otherwise. Jobs of (a) run before those of (b).

9. **Where the injected cases lie inside an outbreak** (added on 30 December 2026 at 07:05, after all other results and
   before the code of this item was run). The benchmark draws each injected case
   uniformly in its cell (0.74 km2), half of them in the cells around the centre, so rules that count cases within 500 m or
   150 m see a more diffuse outbreak than rules that count the cases of a cell. Real dengue cases often gather within a few
   hundred metres. If this explained why the cluster rules were slower than EARS C1, the main result would be a product of
   the design. The injected outbreaks of the planned runs (seeds 1001-1100, same random stream, sizes, places, weeks and
   thinning; both planned datasets) are scored again by `prototype/run_placement_sensitivity.py` with their cases at other
   points: `spread` (planned), `cell_place` (the cases of an outbreak in one cell at one point), `one_place` (all cases of
   an outbreak at one point of the centre cell, the counts by cell unchanged: the most favourable case for the cluster
   rules, since EARS C1 still sees the outbreak spread) and `one_place_all` (the counts moved too, so that every rule sees
   the same concentrated outbreak). Outcome: difference in penalised delay from EARS C1, mean over cities with a 95% t
   interval over cities, for the IEDCR rule and Singapore's rule, in three comparisons: tuned count under the ceiling of one
   false alarm per cell-year (planned grids; threshold chosen on the mean over all seeds), tuned count at a common rate of
   one, and own count (three; two) at the rule's own rate. Reading, for the IEDCR rule on each simulator and in each
   comparison: the planned direction is *robust to placement* if the mean difference stays above zero under all placements;
   it *depends on placement* if the mean difference is below zero under `cell_place` or `one_place_all`; and if it is below
   zero under `one_place` only, it holds unless outbreaks are far more concentrated than the counts that EARS C1 reads.
   If the rule is faster than EARS C1 on both simulators under `cell_place` or `one_place_all` in the first comparison, the
   main statement has to be made conditional on placement. The count rules are reported beside it for
   `one_place_all`, without a reading.

10. **Injected cases within 200 m of one point** (added on 30 December 2026 at 07:16, after the results of item 9 and before
   its own). Item 9 showed that the result for the IEDCR rule on the second simulator and for Singapore's rule on both depends
   on placement, but one single point for a whole outbreak is an extreme. A fifth placement is therefore run with the same code
   and comparisons: each case at a point drawn uniformly within 200 m of the outbreak's point, counted in the cell where it
   falls, for every rule. No new reading: the direction of each comparison is reported beside those of item 9. The four
   placements of item 9 are run again and must not change.

11. **Where the outbreaks are, and the first weeks of the year** (added on 30 December 2026 at 07:24, before its run). A
   check of the code found two more choices of the planned benchmark whose effect had not been examined. (a) The
   centre cell of an injected outbreak is drawn with equal probability from all cells, also cells without residents, while
   natural epidemics occur where people live. (b) The scored year is cut off from the weeks before it for EARS C1 and C3,
   which therefore cannot alert in its first seven and nine weeks; the other rules read the earlier weeks. The check scored
   both on the planned datasets, one at a time, with 10 to 100 seeds, so the direction of these results was known when this
   item was written; not known were their combination with each other and with item 9, and the results over all seeds.
   `prototype/run_outbreak_design.py` crosses them, seeds 1001-1100: centre cell drawn from all cells (planned), by
   residents, or by the natural epidemics of the cell (a city with fewer than ten uses residents, the rule of the planned
   sizes); cases at random in their cell (planned) or within 200 m of one point; EARS with the season only (planned) or
   with the full baseline. Comparisons and intervals as in item 9, for the IEDCR rule and, beside it, the other rules; the
   count rules also with a window that moves with every report. Check: the planned combination must equal the replay.
   Reading, for the IEDCR rule against EARS C1 with the full baseline, on each simulator and in each comparison: the
   planned direction is *robust* if the mean difference is above zero in all six combinations of centre and placement, and
   *depends on the design* if it is below zero in any. The text then says "slower than EARS C1" only for a simulator where
   the direction is robust in all three comparisons, and otherwise that the simulations do not settle it.

Scripts: `prototype/run_benchmark_counted.py`, `prototype/run_equity_alarms.py`, `prototype/tabulate_amoc.py`,
`prototype/tabulate_equity_chance.py`; item 5 also `synthetic/renewalsim.py --ofi-per-person-year`. Outputs: `prototype/outputs/final/posthoc_laptop/`.
