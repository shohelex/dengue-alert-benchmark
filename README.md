# dengue-alert-benchmark

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25775752.svg)](https://doi.org/10.5281/zenodo.25775752)

Code, configuration and results of a benchmark of outbreak alert rules for dengue surveillance in the
12 city corporations of Bangladesh. It asks what reports from the community (patients, participating
diagnostic centres and citizens) add to detectors that run on hospital-based counts, when the reports
pass through a privacy layer first.

Real line-level reports are not public, so the benchmark runs on two structurally different synthetic
generators with known truth, which share part of their input data. Two public real sources are used for plausibility checks: daily dengue
admissions per district in Bangladesh, and geocoded dengue notifications from Recife, Brazil.

**No row of the synthetic data describes a real person.**

## What is compared

- **Detectors on cell-week counts** (H3 cells, resolution 8): fixed counts and rates per 100,000,
  EARS C1–C3, a negative-binomial percentile, historical limits, Farrington-type and improved Farrington
  (Noufaily) detectors, and Rt growth; threshold sweeps for the scale-free rules.
- **Point rules on report locations**: community rules of the form "n cases within r metres in 14 days"
  (IEDCR: 3 cases within 500 m; Singapore NEA: 2 cases within 150 m), swept over n.
- **Federated detection** on the diagnostic-centre stream: central, largest site, Fisher, Stouffer,
  secure aggregation with differential privacy, and local differential privacy.
- **Privacy layer**: keyed pseudonyms, planar Laplace location noise (independent or stable per person
  and place), per-person and per-season report caps, k-anonymous and differentially private weekly
  releases, with privacy accounting.

Rules are compared under a common ceiling of one false alarm per 52 cell-weeks, with thresholds
chosen on half of the seeds and scored on the other half (cross-fitting). Side analyses cover equity
across socioeconomic levels, a replay of real notifications under simulated participation, and attacks
on the privacy layer (home inference, membership inference).

## Repository layout

| Path | Contents |
|---|---|
| `synthetic/denguesim/`, `synthetic/run.py` | Generator 1: stochastic SEIR–SEI model per H3 cell and day, driven by weather, calibrated to official admissions, with clinical, care-seeking, reporting and adversary layers |
| `synthetic/renewalsim.py` | Generator 2: weekly renewal model with four serotypes, radiation-model mobility and Eid travel; shares only real inputs with generator 1 |
| `synthetic/validate.py`, `synthetic/RENEWAL_VALIDATION.md` | Realism checks of a generated run |
| `synthetic/configs/`, `synthetic/params/parameters.yaml` | Run configurations; every parameter with its value and source |
| `prototype/dengue_alerts/` | The package: detectors, privacy layer, federated detection, benchmark harness, equity audit, replay, attacks, forecasting, API |
| `prototype/run_*.py`, `prototype/aggregate_benchmark.py`, `prototype/tabulate_*.py` | Drivers of the benchmark, the side analyses and the post hoc analyses, and their tables |
| `prototype/real_forecast.py`, `prototype/score_prospective.py` | Real-data forecast backtests, a frozen prospective forecast, and its later scoring |
| `prototype/cloud/` | Job lists, worker and post-processing scripts of the final multi-VM runs; MD5 checksums of the generator data used; the designs of the post hoc analyses (`README.md`) and their run scripts (`gradient_sweep.sh`, `posthoc_27dec/`) |
| `prototype/deploy/` | Dockerfile and compose file for the API (not tested with Docker) |
| `prototype/tests/`, `synthetic/tests/` | Test suites |
| `data/scripts/` | Scripts that download and prepare the real inputs into `data/raw/` |
| `data/synthetic/` | Generated datasets (`small`, `large`) |
| `prototype/outputs/` | Results; `final/` holds the final runs |
| `docs/ANALYSIS_PLAN.md` | The analysis plan, fixed and approved before the final runs |
| `paper/tools/` | Pooling over cities (`make_results.py`), the readings of the post hoc designs, and the scripts that draw the tables and figures |

## Installation

Python 3.12. The final runs used Ubuntu 24.04 and Python 3.12.3.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r prototype/requirements-lock.txt
```

`prototype/requirements-lock.txt` pins the exact versions of the final runs; `prototype/requirements.txt`
lists the direct dependencies without pins. The optional zero-shot forecasting arm
(`dengue_alerts/foundation.py`) also needs `torch` and `chronos-forecasting`; `real_forecast.py --no-chronos`
runs without them.

All commands below run from the repository root.

## Tests

```bash
python -m pytest -q prototype/tests synthetic/tests
```

The generator tests in `synthetic/tests/` run the generators, so they need the real inputs in `data/raw/`
(step 1 below). In `prototype/tests/`, the tests that read downloaded real data skip with a message naming
the script to run.

## Reproducing the results

### 1. Real inputs

Raw inputs are not redistributed. The scripts in `data/scripts/` download them from the original sources
into `data/raw/`. Run `boundaries.py` first (the other scripts use its city polygons and centroids) and
`manifest.py` last (it writes `data/raw/MANIFEST.csv` with a SHA-256 per file):

```bash
python -I data/scripts/boundaries.py
python -I data/scripts/population_worldpop.py
python -I data/scripts/weather_nasa_power.py
python -I data/scripts/osm_health_facilities.py
python -I data/scripts/compile_tables.py
python -I data/scripts/dengue_opendengue.py
python -I data/scripts/dengue_dghs_dashboard.py
python -I data/scripts/dengue_epist_shield.py
python -I data/scripts/dengue_recife.py
python -I data/scripts/dengue_mendeley.py
python -I data/scripts/dengue_iedcr_cbs.py
python -I data/scripts/manifest.py
```

Large temporary downloads go to `$DENGUE_TMP` (default `/tmp/dengue_downloads`). Online sources change
over time, so a new download may differ from the files used here.

### 2. Synthetic data

```bash
python -I synthetic/run.py synthetic/configs/small.yaml            # 4 cities, 2023
python -I synthetic/run.py synthetic/configs/large.yaml            # 12 cities, 2019-2025
python -I synthetic/run.py synthetic/configs/large_2019_2023.yaml  # calibrated to 2019-2023 only
python -I synthetic/renewalsim.py synthetic/configs/renewal.yaml <out_dir> --seed 7001
python -I synthetic/validate.py data/synthetic/large
```

Runs are seeded: the same configuration and inputs give the same data. Output goes to
`data/synthetic/<run_name>/` (override with `DENGUESIM_OUT_DIR`). The `small` and `large` runs are
included in this repository.

### 3. Benchmark

One seed and one city:

```bash
python -I prototype/run_benchmark.py data/synthetic/large <out_dir>/seed_1001 \
    --cities dhaka_north --seed 1001 --thin --cells-per-outbreak 5 --epsilon 1.5
python -I prototype/aggregate_benchmark.py <out_dir>
```

The final grid (seeds 1001–1100, 12 cities, both generators, four run families) is built by
`prototype/cloud/make_jobs.py`, run with `prototype/cloud/worker.sh` and aggregated with
`prototype/cloud/postprocess.sh`. These scripts expect the code in `~/dengue_alerts`, the generator runs in
`~/dengue_alerts_data/<run>` (`large`, `large_2019_2023`, `renewal`) and write to `~/runs`. The generator
data must match `prototype/cloud/data_checksums.md5`.

### 4. Side analyses

```bash
python -I prototype/run_equity.py data/synthetic/large <out_dir> --onset threshold
python -I prototype/run_attacks.py data/synthetic/large <out_dir>
python -I prototype/run_replay.py <out_dir> --replicates 1000 --seed 3001      # needs the Recife data
python -I prototype/run_realcheck.py <out_dir> --ears-k 5.5 --rt-q 0.99        # needs the real data
```

`run_pipeline.py` runs the analytics prototype end to end on one generated dataset, and
`real_forecast.py <out_dir> [--freeze <dir>] [--no-chronos]` runs the real-data forecasts.

## Results

`prototype/outputs/final/` holds the final runs; its `README.md` describes each folder. The research
questions, primary endpoints, seeds, decision rules and the pilot results seen beforehand were fixed in
[`docs/ANALYSIS_PLAN.md`](docs/ANALYSIS_PLAN.md) before any final run.

| Folder | Contents |
|---|---|
| `A_main_eps1.5/<generator>` | Main benchmark |
| `B_budget_eps0.5`, `B_budget_eps5` | Other privacy budgets, diagnostic-centre stream only |
| `C_misspec_<scenario>` | Misspecified reporting (saturation, drift, delay) |
| `D_leakage_2019_2023/denguesim` | Run calibrated to 2019–2023; source of `transfer_thresholds.json` |
| `realcheck_threshold`, `realcheck_changepoint` | Real-data checks with the transferred thresholds, two onset definitions |
| `side/equity_<generator>_<onset>` | Equity audit |
| `side/replay` | Recife replay, 1,000 replicates |
| `side/attacks` | Attacks on the privacy layer |
| `A_main_eps1.5/fixed_counts*.csv` | Cluster rules at their own counts (post hoc) |
| `side_gradient/` | Equity audit with the income gradient of reporting varied, and at one false-alarm rate (post hoc) |
| `posthoc_laptop/` | Post hoc analyses: four ceilings on false alarms and alert workload, the equity gap corrected for chance, the share of case reports that are dengue, and new datasets of both generators |
| `common_rate/` | Post hoc analyses added in v1.2.0: rules at a common false-alarm rate, random alarms, the replayed runs, the split of the Recife lead, and the place of the injected outbreaks |
| `text_checks/` | Facts about the planned datasets, the detectors run at default settings only, and the EARS detectors on the real series with the weeks before each season (v1.2.0) |

Each benchmark folder holds `in_sample.csv`, `cross_fitted.csv` (primary), `paired_vs_reference.csv`,
`paired_vs_central_z.csv`, `seeds_needed.csv` and `summary.md`. The other folders in
`prototype/outputs/` are earlier pilot and development runs; their `manifest.json` files say so.

## Post hoc analyses

The analyses added in releases v1.1.0 and v1.2.0 are not in the analysis plan. For v1.1.0 each design was written before its results, in
`prototype/cloud/README.md` (the gradient runs, and items 0 to 8); `prototype/outputs/final/posthoc_laptop/RUN_LOG.md`
records every step with its time and checksums, including the SHA-256 of each design item, and
`prototype/outputs/final/README.md` lists the output folders. Each `RESULTS_*.md` in `posthoc_laptop/` reports one
analysis.

### Datasets

The new datasets are not included. They are regenerated from the code, configurations and seeds, and must match
`prototype/cloud/data_checksums_gradient.md5` and `prototype/cloud/data_checksums_posthoc.md5`:

```bash
# generator 2: other febrile illness per person-year (0.0854, 0.1239, 0.1697) and new seeds (7002, 7003)
python -I synthetic/renewalsim.py synthetic/configs/renewal.yaml <out_dir>/renewal_ofi0.1239 --seed 7001 --ofi-per-person-year 0.1239
python -I synthetic/renewalsim.py synthetic/configs/renewal.yaml <out_dir>/renewal_s7002 --seed 7002
python -I synthetic/renewalsim.py synthetic/configs/renewal.yaml <out_dir>/renewal_s7002_ofi0.1239 --seed 7002 --ofi-per-person-year 0.1239
# generator 1: lower rate of other febrile illness and new seeds
python -I synthetic/run.py synthetic/configs/large_ofi0.1453.yaml
python -I synthetic/run.py synthetic/configs/large_s20261021.yaml
python -I synthetic/run.py synthetic/configs/large_s20261022.yaml
```

The gradient datasets come from `synthetic/configs/large_gradient_x*.yaml` and from `renewalsim.py --citizen-ses-log-ratio`,
as run by `prototype/cloud/gradient_sweep.sh`.

### Runs

Each dataset gets the main benchmark (100 seeds, 12 cities) through `prototype/run_benchmark_counted.py`, which takes the
arguments of `run_benchmark.py` and also writes the false alarms of every threshold. The job lists and the worker of
the runs on the VMs are in `prototype/cloud/posthoc_27dec/`. `prototype/run_equity_alarms.py` takes the arguments of
`run_equity.py` and keeps the weekly alarms.

```bash
python -I prototype/aggregate_benchmark.py <runs>/<dataset>
python -I prototype/tabulate_amoc.py <runs>/<dataset> <dataset_dir>/cells.csv <out_dir>
python -I prototype/plot_amoc.py <amoc_dir> <out_prefix>
python -I prototype/tabulate_equity_chance.py <out_dir> <audit_dir> [<audit_dir> ...]
python -I prototype/tabulate_gradient_sweep.py prototype/outputs/final/side_gradient
python -I prototype/tabulate_fixed_counts.py <runs>/A_main_eps1.5 [out.csv]
```

The per-seed outputs of the runs are not included; the aggregates are in `prototype/outputs/final/`.

### Analyses added in release v1.2.0

Two further groups of post hoc analyses, described in `prototype/outputs/final/README.md`. The design of the first (rules at a
common false-alarm rate, random alarms, the replayed runs) was not fixed before its results. The designs of the second (where the
injected outbreaks lie) are items 9 to 11 of `prototype/cloud/README.md`, written before their runs.

The tables are rebuilt from the files in this repository:

```bash
python prototype/tabulate_common_rate.py
python prototype/tabulate_placement.py
python prototype/tabulate_outbreak_design.py
python prototype/tabulate_replay_split.py          # needs the Recife data
python prototype/tabulate_realcheck_baseline.py    # needs the real data
```

The runs behind them need both planned datasets, `large` and `renewal` (seed 7001), which must match
`prototype/cloud/data_checksums.md5`. `<sim>` is `sim1` or `sim2`, `<work>` a scratch directory; seeds 1001 to 1100:

```bash
python prototype/run_common_rate_replay.py prep <sim> <dataset_dir> <work>
python prototype/run_common_rate_replay.py run <sim> <city> 1001 1101 <work>
python prototype/run_common_rate_replay.py summarise <work> <out_dir>
python prototype/run_placement_sensitivity.py run <sim> <city> 1001 1101 <work>
python prototype/run_placement_sensitivity.py summarise <work> <out_dir>
python prototype/run_outbreak_design.py weights <large_dir> <renewal_dir> <work>
python prototype/run_outbreak_design.py run <sim> <city> 1001 1101 <work>
python prototype/run_outbreak_design.py summarise <work> <out_dir>
python prototype/tabulate_text_checks.py <large_dir> <renewal_dir>
python prototype/tabulate_default_detectors.py <runs>    # needs the per-seed outputs
```

### Readings, tables and figures

These read only the files in this repository (run from the repository root):

```bash
python -I paper/tools/outcome_ofi.py .                # reading of item 5
python -I paper/tools/outcome_item6.py .              # items 6, 7 and 8 likewise
python -I paper/tools/write_results8.py .             # rewrites posthoc_laptop/RESULTS_replication.md (also 6 and 7)
python -I paper/tools/tabulate_post_hoc.py prototype/outputs/final
python -I paper/tools/make_post_hoc_tex.py prototype/outputs/final
python -I paper/tools/make_fig3_fig4.py paper/tools/figure_data Fig3.tif Fig4.tif
python -I paper/tools/make_fig5_fig6_fig9.py prototype/outputs/final Fig5.tif Fig6.tif Fig9.tif
python -I paper/tools/make_fig7.py prototype/outputs/final/side/replay/lead_by_participation.csv Fig7.tif
python -I paper/tools/make_fig8.py prototype/outputs/final/side_gradient/gradient_sweep.csv Fig8.tif
```

Pooling over cities (`paper/tools/make_results.py`): the unweighted mean of the per-city means, with Monte Carlo
standard error sqrt(sum of the per-city MCSE squared) / n and intervals of mean +- 1.96 MCSE. The figures were drawn
with matplotlib 3.10.8 and the Arial font; with another font only the text is rendered differently. `Fig1.tex` and
`Fig2.tex` are diagrams (`pdflatex`). `paper/tools/figure_data/` holds the data behind Figs 3 and 4, extracted from the
`large` dataset by `extract_figure_data.py`. `paper/tools/check_rerun.py <repo> <rerun_root> <archived_dir>` compares
a rerun with the archived aggregates.

## The API

A FastAPI service applies the privacy layer at intake and serves role-based views (reporter, health
officer, analyst):

```bash
DENGUE_ALERTS_KEYS="rep-key:reporter,off-key:health_officer,ana-key:analyst" \
DENGUE_ALERTS_PSEUDONYM_KEY="<long random secret>" \
  uvicorn --app-dir prototype dengue_alerts.api:app --port 8000
```

Other settings: `DENGUE_ALERTS_DB` (SQLite path, default in memory), `DENGUE_ALERTS_EPS_GEO`,
`DENGUE_ALERTS_K`, `DENGUE_ALERTS_EPS_COUNTS`, `DENGUE_ALERTS_MAX_REPORTS`, `DENGUE_ALERTS_MAX_SEASON`.
It is a research prototype, not a production system.

## Known limitations of the synthetic data

- Calibration targets for city corporations other than Dhaka are allocated from national totals, because
  city-level series are not public.
- 2025 uses the mean 2022–2024 monthly shape (OpenDengue ends in March 2025).
- Generator 1 does not model serotype turnover; generator 2 does.
- Facility participation, citizen uptake, fake-report rates and diary attrition are assumptions; values
  marked `assumption` in `parameters.yaml` have no published Bangladeshi estimate.
- Bogura (the 13th city corporation since May 2026) is not included: no open boundary yet.

## Archive

Release v1.2.0, which holds all post hoc analyses, is archived on Zenodo:
[doi:10.5281/zenodo.25775752](https://doi.org/10.5281/zenodo.25775752); release v1.1.0:
[doi:10.5281/zenodo.25694260](https://doi.org/10.5281/zenodo.25694260); release v1.0.1:
[doi:10.5281/zenodo.24865167](https://doi.org/10.5281/zenodo.24865167). The concept DOI
[10.5281/zenodo.24864832](https://doi.org/10.5281/zenodo.24864832) always resolves to the latest archived release.

## Data sources and licences

The code is under the MIT licence (`LICENSE`). The generated datasets in `data/synthetic/` are derived in
part from OpenStreetMap and are released under the Open Database License (ODbL) 1.0; see
`data/synthetic/LICENSE.md`.

- **OpenStreetMap**: © OpenStreetMap contributors. Data available under the Open Database License (ODbL)
  1.0, https://www.openstreetmap.org/copyright.
- **City corporation boundaries**: Bangladesh Bureau of Statistics (BBS), via OCHA ROAP and the
  Humanitarian Data Exchange (COD-AB v03), CC BY-IGO 3.0. Modified: 12 city corporation features selected.
- **Dhaka wards**: geoBoundaries gbOpen BGD ADM4 (Runfola et al. 2020, PLoS ONE 15(4): e0231866); source
  BBS/OCHA ROAP; CC BY 3.0 IGO. Modified: clipped to DNCC/DSCC.
- **Weather**: The data was obtained from the National Aeronautics and Space Administration (NASA) Langley
  Research Center's Prediction Of Worldwide Energy Resources (POWER) project funded through the NASA Earth
  Science Division (Daily API v2.10.0). CC BY 4.0.
- **Population**: WorldPop (www.worldpop.org) and CIESIN, Columbia University (2020). Bangladesh 2020
  constrained population, 100 m. doi:10.5258/SOTON/WP00684. CC BY 4.0. Modified: clipped to city
  corporation polygons, aggregated to H3 cells and rescaled to the 2022 census.
- **OpenDengue**: Clarke et al. 2024, Sci Data 11:296; OpenDengue version 1.3, figshare 2025,
  doi:10.6084/m9.figshare.24259573.v4. CC BY 4.0.
- **EpiST-Shield v2.0.0** (district daily admissions): Hossain MM, Hossen MR, Ahammad I, Zenodo 2026,
  doi:10.5281/zenodo.23572711. MIT.
- **Recife notifications**: Ferreira dos Santos M, dos Santos Rodrigues de Melo A, de Lima Ricardo C,
  Arboviral Disease Cases in Recife, Brazil (2013–2025): Clean and Geocoded Dataset, Zenodo 2026,
  doi:10.5281/zenodo.19412786. CC BY 4.0.
- **Mendeley Data** (CC BY 4.0): Hasan M, Ifti EJ, Ifty F, doi:10.17632/cgwjshkx5k.2; Nazmun Naher,
  doi:10.17632/z5mvwrfgsz.1. Changes made: xlsx converted to CSV.
- **DGHS** (annual totals and dashboard) and **BBS** (census): no licence stated; used as calibration
  targets only.
