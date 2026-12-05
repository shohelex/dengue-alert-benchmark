# Analysis plan for the final experiments

> Published copy of the plan approved by all authors on 11 November 2026, before any final run. It was fixed at
> commit `b1a682e` of the development repository. The side analyses in `prototype/outputs/final/side/` record that
> commit as `git_commit`. Aggregation, threshold transfer and the real-data checks ran with commit `912acfa`, which
> only added that post-processing code (see `prototype/outputs/final/README.md`).
>
> Changes for publication: the working title and the authors' names are removed, and the environment variable is
> renamed to match this repository. The analysis text is otherwise unchanged.

Draft of 1 November 2026, completed 11 November 2026 with the run details in sections 4, 6, 7 and 8, for approval by the authors. **It takes effect when the authors approve it and the commit
hash is recorded here. No final run happens before that.** Quote that hash in the paper.

## 1. What has already been seen

This plan is not blind, and the paper must say so. Before writing it, we saw these pilot results:

| Pilot | Output | Used |
|---|---|---|
| Alert benchmark, 1 and 10 seeds | `prototype/outputs/benchmark_pilot`, `benchmark_multiseed` | Seeds 11, 101–110; older run |
| Thinned benchmark, 10 seeds | `prototype/outputs/benchmark_multiseed_thinned` | Seeds 201–210; regenerated run |
| Real-data checks | `prototype/outputs/realcheck` | Bangladesh districts, Recife neighbourhoods |
| Equity audit | `prototype/outputs/equity` | One generator run |
| Recife replay | `prototype/outputs/replay` | Seed 2026 |
| Attack tests | `prototype/outputs/attacks` | Seed 4001 |
| Privacy budgets, 4 seeds | `prototype/outputs/benchmark_privacy_budget` | Seeds 301–304, denguesim only |

Decisions these pilots influenced, to disclose:

- The sweep of the point rules was extended to 50 cases after they never reached the false-alarm target.
- The replay's threshold grid was refined after a coarse grid gave non-monotonic results.
- The framing changed from "earlier detection" to "what community reports add", after the replay.
- Thinning of injected outbreaks was added after natural outbreaks showed far lower detection.
- The hidden-Markov detector's epidemic mean was constrained after it failed on a history without epidemics.
- Contribution bounding moved from the account to the person after staff accounts were found to hold many patients.
- A season cap replaced summing over weekly releases, once the weeks were made disjoint.
- `central_z` and a finer alarm grid were added after DP appeared to beat the central test, an artefact of the exact
  test's conservatism and of a coarse grid.
- The number of injected outbreaks was scaled to city size (one per 5 cells, at most 40) after a smoke test on a
  non-final seed (9001) failed in Sylhet: 40 non-overlapping outbreaks do not fit in its 53 cells. The pilots ran only
  the three largest cities. The same test found that Sylhet has no natural cell-year epidemic in the second
  generator, hence the pooled sizes. The detector outputs of that test were not read.

Confirmatory evidence comes only from what those pilots could not influence: new seeds and the second generator,
which has not been run.

## 2. Research questions and primary endpoints

One primary endpoint per question. Everything else is secondary and reported as such.

| RQ | Question | Primary endpoint | Where |
|---|---|---|---|
| RQ1 | Do community alert rules match standard detectors? | Paired difference in penalised mean delay against EARS C1, at no more than one false alarm per cell-year, cross-fitted | Thinned injected outbreaks, all case reports |
| RQ2 | At what participation do community reports add signal to hospital data, and is the gain from volume or timing? | Lead over the hospital stream at zone level; the minimum participation is the smallest level whose 95% interval is above zero | Recife replay |
| RQ3 | Do rules work equally well in poorer and richer neighbourhoods? | Low-minus-high SES gap in the share of epidemics detected | Natural outbreaks, all cities |
| RQ4 | How much warning time does privacy cost? | Paired difference in penalised mean delay against `central_z`, the same test without noise, at a stated budget per person per season | Thinned injected outbreaks, facility stream |

Timing against volume (RQ2) is the difference between the prompt and as-notified scenarios. Routine notifications are a
secondary comparator. City-level replay results are secondary: there are only eight epidemics.

Secondary measures: sensitivity, PPV, false alarms per cell-year, alerts per 1,000 residents per month, AMOC curves,
natural-outbreak detection, and the real-data checks.

## 3. Fixed settings

- **Rules:** the 10-report rule, a population-scaled rate rule, IEDCR's rule (operational: 3 cases, 500 m, 14 days),
  NEA's rule (2 cases, 150 m, 14 days), EARS C1 to C3, historical limits, NB percentile, improved Farrington,
  space–time scan, Rt growth. The hidden-Markov detector runs at city level only.
- **Thresholds:** the sweeps in `prototype/run_benchmark.py` as committed; all thresholds cross-fitted across seeds.
- **Outbreaks:** sizes from natural epidemics per city (twice the quartiles), each case reported with its cell's yield
  of true dengue (`--thin`). One outbreak per 5 cells, at most 40 per city and stream (`--cells-per-outbreak 5`).
  A city with fewer than 10 natural cell-year epidemics takes its sizes from the epidemics of all cities of the same
  generator run. Natural outbreaks use `realcheck.define_onset`: 16-week baseline, ratio 2, three weeks, at least 5 cases.
- **Cities:** all twelve. Results are reported per city and pooled.
- **Privacy:** at most one report per person per week and two per season (`max_per_season`), counted per person, not
  per account. Weekly releases cover disjoint weeks, so a season costs 2 x epsilon per count. Budgets to report: 1, 3
  and 10 per season, that is epsilon 0.5, 1.5 and 5 per count. Releases use a fixed domain of cells, because the
  stability delta of releasing only observed cells is large at low epsilon (0.17 at a season budget of 1 with k = 5).
  Attack tests: home inference with population priors, averaging, and membership inference, reported on published-size
  cells as well as on all cells.

## 4. Number of runs

- **New seeds 1001–1100 (100 seeds)** for every seeded synthetic result. The 10-seed pilots needed up to 99 seeds for a
  Monte Carlo standard error of 0.1 week, for local DP. Each (seed, city) has its own random stream,
  `numpy.random.default_rng([seed, crc32(city)])`, so a city's draws do not depend on which cities run with it.
- **Run families** (all with `--thin`, all twelve cities, both generators unless stated):
  - A. Main (RQ1, and RQ4 at a season budget of 3): reporting as simulated, epsilon 1.5 per count.
  - B. Privacy budgets (RQ4): facility stream only (`--only-federated`), epsilon 0.5 and 5 per count. Epsilon 1.5 is
    family A. Each budget is compared with `central_z` of its own run.
  - C. Misspecification ladder (section 6): three reporting scenarios at epsilon 1.5. Each is reported twice: with its
    own cross-fitted thresholds, and with the thresholds chosen on all seeds of family A (`aggregate_benchmark.py
    --train-root`), the tune-on-one, test-on-another check.
  - D. Leakage run (section 6): denguesim only.
- Replay: 1,000 replicates, seed 3001; intervals from resampling seasons.
- Equity (RQ3): one realisation per generator (the natural epidemics are the units, not seeds), all twelve cities.
  Primary standard error of the gap: two-way clustered by cell and year (Cameron, Gelbach and Miller 2011); the
  independent and one-way clustered errors are reported too. With seven years, the year clusters are few; this is a
  stated limitation.
- Attack tests: denguesim only (the second generator has no person identifiers), all twelve cities, seed 5001.

## 5. Decision rules

- "A beats B" is claimed only if the 95% interval of the paired difference excludes zero **on both generators**.
- A result that holds on one generator only is reported as generator-dependent.
- Negative results are reported, including rules that lose and any lead that vanishes.
- No absolute performance figure is claimed as real-world performance.

## 6. Generators and leakage

- **Second generator:** a renewal-equation model with serotypes, radiation-style mobility and Eid travel pulses, written
  without reusing `denguesim`'s transmission code and calibrated to different targets. Its structure is fixed before any
  detector runs on it.
- **Misspecification ladder:** reporting scenarios of rising unrealism, after Lombard et al. 2025
  (`cellbench.reporting_profile`), applied to baseline and outbreak reports alike, to counts and report points:
  - saturation: reporting falls as the week's city volume rises, p = 1 / (1 + V / (2 x median V));
  - drift: participation fades linearly from 1 to 0.5 over each season;
  - delay: 40% of each week's reports arrive one week late.
- **Leakage:** thresholds transferred to real data are tuned on a denguesim run calibrated to 2019–2023 only
  (`synthetic/configs/large_2019_2023.yaml`, same seed as the main run), with seeds 1001–1100. EARS C1's k and Rt's q
  are the values with the lowest mean penalised delay among those with at most one false alarm per cell-year on
  average, pooled over all seeds and cities. Only the 2025 Bangladesh season is out of sample; 2022 and 2023 are
  reported as in-sample. Recife is outside the calibration in every season.

## 7. Real-data checks

Bangladesh districts (EpiST-Shield) and Recife neighbourhoods, as in `prototype/run_realcheck.py`, with onsets from the
fixed rule. These are plausibility checks, not accuracy. A sensitivity analysis uses a change-point onset
(`realcheck.changepoint_onset`): whether a season has an epidemic is still decided by the fixed rule; the onset is the
week, from the end of the baseline to two weeks before the peak, that maximises the Poisson likelihood of a constant
mean before it and log-linear growth (slope above zero) from it to the peak. The same sensitivity analysis is run for
the equity audit.

## 8. Software and data

- Runs use the exported tree of the approved commit, on Ubuntu 24.04 with Python 3.12.3 and the packages pinned in
  `prototype/requirements-lock.txt`. The commit is recorded in every manifest (`DENGUE_ALERTS_GIT_COMMIT`).
- Main denguesim run: `synthetic/configs/large.yaml`, seed 20261020: 1,185,872 reports. This differs from the
  30 October laptop run (1,191,682 reports, same seed), which used older library versions. For a fixed environment the
  generator is deterministic: a city group run twice with different Python hash seeds gave identical files, and
  splitting groups across processes does not change the output.
- Second generator: `synthetic/configs/renewal.yaml`, seed 7001: 753,655 reports.
- Both runs are generated once before any final detector runs, and their checksums are recorded with the outputs.

## 9. Approval

Approved by all three authors on 11 November 2026.

Plan commit hash: b1a682e. The final runs use the code of that commit.
