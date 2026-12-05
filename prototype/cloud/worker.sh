#!/usr/bin/env bash
set -u
JOBS=$1
SLOTS=$2
cd ~/dengue_alerts || exit 1
. .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 DENGUE_ALERTS_GIT_COMMIT=$(cat ~/dengue_alerts/COMMIT 2>/dev/null)
mkdir -p ~/failed

run_one() {
  IFS=$'\t' read -r marker log cmd <<< "$1"
  cd ~/dengue_alerts || return 1
  [ -f ~/"$marker" ] && return 0
  mkdir -p "$(dirname ~/"$log")"
  if ! eval "$cmd" > ~/"$log" 2>&1; then
    echo "$1" >> ~/failed/$(basename "$JOBS")
  fi
  total=$(grep -c . "$JOBS"); done_n=$(cut -f1 "$JOBS" | while read -r m; do [ -f ~/"$m" ] && echo; done | wc -l)
  failed_n=$(cat ~/failed/$(basename "$JOBS") 2>/dev/null | wc -l)
  echo "$(date +%H:%M:%S) done=$done_n failed=$failed_n total=$total" > ~/worker_status
}
export -f run_one
export JOBS
grep . "$JOBS" | tr '\n' '\0' | xargs -0 -P "$SLOTS" -I{} bash -c 'run_one "$1"' _ {}
echo "$(date +%H:%M:%S) WORKER_FINISHED $(cat ~/worker_status)" >> ~/worker_status
