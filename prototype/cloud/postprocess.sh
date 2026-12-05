#!/usr/bin/env bash
set -u
cd ~/dengue_alerts && . .venv/bin/activate
export OMP_NUM_THREADS=4 DENGUE_ALERTS_GIT_COMMIT=$(cat COMMIT)
R=~/runs
for d in "$R"/[ABCD]_*/*/; do
  d=${d%/}; fam=$(basename "$(dirname "$d")"); gen=$(basename "$d")
  extra=""
  case $fam in C_misspec_*) extra="--train-root $R/A_main_eps1.5/$gen";; esac
  python -I prototype/aggregate_benchmark.py "$d" $extra > "$d/aggregate.log" 2>&1 && echo "aggregated $fam/$gen" || echo "FAILED aggregate $fam/$gen"
done
python -I prototype/cloud/choose_transfer_thresholds.py "$R/D_leakage_2019_2023/denguesim" "$R/transfer_thresholds.json" || exit 1
K=$(python -c "import json; print(json.load(open('$R/transfer_thresholds.json'))['ears_c1_k'])")
Q=$(python -c "import json; print(json.load(open('$R/transfer_thresholds.json'))['rt_q'])")
for onset in threshold changepoint; do
  python -I prototype/run_realcheck.py "$R/realcheck_$onset" --ears-k "$K" --rt-q "$Q" --onset "$onset" > "$R/realcheck_$onset.log" 2>&1 \
    && echo "realcheck $onset done (k=$K, q=$Q)" || echo "FAILED realcheck $onset"
done
echo POSTPROCESS_DONE
