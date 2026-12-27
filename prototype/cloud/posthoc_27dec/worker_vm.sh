#!/usr/bin/env bash
set -u
JOBS=$1; SLOTS=$2; STATUS=$3
export PY=~/dengue_alerts_posthoc/venv/bin/python OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 DENGUE_ALERTS_GIT_COMMIT=$(cat ~/dengue_alerts_posthoc/code/COMMIT)
mkdir -p ~/dengue_alerts_posthoc/failed
run_one() {
  IFS=$'\t' read -r marker log cmd <<< "$1"
  cd ~/dengue_alerts_posthoc/code || return 1
  [ -f ~/"$marker" ] && return 0
  while [ "$(awk '/MemAvailable/{print $2}' /proc/meminfo)" -lt 2200000 ]; do sleep 5; done
  mkdir -p "$(dirname ~/"$log")"
  if ! eval "$cmd" > ~/"$log" 2>&1; then echo "$1" >> ~/dengue_alerts_posthoc/failed/$(basename "$JOBS"); fi
  done_n=$(cut -f1 "$JOBS" | while read -r m; do [ -f ~/"$m" ] && echo; done | wc -l)
  failed_n=$(cat ~/dengue_alerts_posthoc/failed/$(basename "$JOBS") 2>/dev/null | wc -l)
  echo "$(date +%H:%M:%S) done=$done_n failed=$failed_n total=$(grep -c . "$JOBS")" > "$STATUS"
}
export -f run_one; export JOBS STATUS
echo "$(date +%T) start, $SLOTS slots, commit $DENGUE_ALERTS_GIT_COMMIT"
grep . "$JOBS" | tr '\n' '\0' | xargs -0 -P "$SLOTS" -I{} bash -c 'run_one "$1"' _ {}
echo "$(date +%T) WORKER_FINISHED $(cat "$STATUS")"
