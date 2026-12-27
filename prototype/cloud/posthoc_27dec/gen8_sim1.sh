set -u
cd ~/dengue_alerts_posthoc
[ "${2:-0}" = 1 ] && while [ -f worker7.log ] && ! grep -q WORKER_FINISHED worker7.log; do sleep 20; done
cp ~/dengue_alerts_posthoc/large_s20261021.yaml ~/dengue_alerts_posthoc/large_s20261022.yaml gen/synthetic/configs/
export DENGUESIM_RAW_DIR=~/dengue_alerts_posthoc/code/data/raw DENGUESIM_OUT_DIR=~/dengue_alerts_posthoc/data OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=~/dengue_alerts_posthoc/venv/bin/python
for s in 20261021 20261022; do [ -e data/large_s$s ] && { echo "EXISTS data/large_s$s"; exit 1; }; done
echo "$(date +%T) start ($1 at a time)"
if [ "$1" = 2 ]; then
  for s in 20261021 20261022; do $PY -I gen/synthetic/run.py gen/synthetic/configs/large_s$s.yaml > data/logs/large_s$s.log 2>&1 & done; wait
else
  for s in 20261021 20261022; do $PY -I gen/synthetic/run.py gen/synthetic/configs/large_s$s.yaml > data/logs/large_s$s.log 2>&1; done
fi
echo "$(date +%T) generated"; for s in 20261021 20261022; do tail -1 data/logs/large_s$s.log; done
cd data
for s in 20261021 20261022; do echo "large_s$s $(find large_s$s -type f \( -name '*.parquet' -o -name '*.csv' \) | sort | xargs md5sum | md5sum | cut -c1-32) cells $(md5sum < large_s$s/cells.csv | cut -c1-32)"; done
echo GEN8_DONE
