#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/../.." || exit 1
. ~/dengue_alerts/.venv/bin/activate
export DENGUE_ALERTS_GIT_COMMIT=$(cat COMMIT)
D=~/dengue_alerts_data
R=~/runs/side_gradient
mkdir -p "$D/logs" "$R/logs"
case $1 in
  denguesim)
    name=large_gradient_$2
    cfg=synthetic/configs/$name.yaml
    [ -f "$D/logs/done_$name" ] && exit 0
    export DENGUESIM_OUT_DIR=$D OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
    for lane in greater_dhaka chattogram cumilla,khulna rajshahi,sylhet barishal,rangpur,mymensingh; do
      DENGUESIM_ONLY_GROUPS=$lane python -I synthetic/run.py "$cfg" > "$D/logs/${name}_lane_${lane//,/_}.log" 2>&1 &
    done
    wait
    python -I synthetic/run.py --combine "$cfg" > "$D/logs/${name}_combine.log" 2>&1 && echo ok > "$D/logs/done_$name"
    ;;
  renewal)
    name=renewal_gradient_$2
    [ -f "$D/logs/done_$name" ] && exit 0
    python -I synthetic/renewalsim.py synthetic/configs/renewal.yaml "$D/$name" --seed 7001 --citizen-ses-log-ratio "$3" \
      > "$D/logs/$name.log" 2>&1 && echo ok > "$D/logs/done_$name"
    ;;
  equity)
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    python -I prototype/run_equity.py "$D/$2" "$R/equity_$2_$3" --onset "$3" --match-false-alarms 1 \
      --status "post hoc (21 December 2026): income gradient of reporting varied, $2" > "$R/logs/equity_$2_$3.log" 2>&1
    echo "$(date +%H:%M:%S) equity_$2_$3 exit=$?" >> "$R/status"
    ;;
  *)
    echo "usage: $0 denguesim <label> | renewal <label> <log ratio> | equity <dataset> <onset>" >&2
    exit 2
    ;;
esac
