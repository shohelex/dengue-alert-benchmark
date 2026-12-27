set -u
cd ~/dengue_alerts_posthoc
mkdir -p gen && tar -xzf gen_bundle.tgz -C gen && rm gen_bundle.tgz
export DENGUESIM_RAW_DIR=~/dengue_alerts_posthoc/code/data/raw DENGUESIM_OUT_DIR=~/dengue_alerts_posthoc/data OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=~/dengue_alerts_posthoc/venv/bin/python
for c in large large_ofi0.1453; do [ -e data/$c ] && { echo "EXISTS data/$c"; exit 1; }; done
mkdir -p data/logs
echo "$(date +%T) start"
$PY -I gen/synthetic/run.py gen/synthetic/configs/large.yaml > data/logs/large.log 2>&1 &
$PY -I gen/synthetic/run.py gen/synthetic/configs/large_ofi0.1453.yaml > data/logs/large_ofi0.1453.log 2>&1 &
wait
echo "$(date +%T) generated; last log lines:"; tail -1 data/logs/large.log; tail -1 data/logs/large_ofi0.1453.log
cd data
echo "large vs data_checksums.md5: $(md5sum -c ~/dengue_alerts_posthoc/checksums_large.md5 2>/dev/null | grep -c ': OK$') of 31 OK"
md5sum -c ~/dengue_alerts_posthoc/checksums_large.md5 2>/dev/null | grep -v ': OK$' | tr '\n' ' '; echo
same=0; for f in large/latent_cell_week/*.parquet large/official_daily.parquet; do g=large_ofi0.1453/${f#large/}; [ "$(md5sum < $f)" = "$(md5sum < $g)" ] && same=$((same+1)); done
echo "latent + official of large_ofi0.1453 equal to large: $same of 8"
find large large_ofi0.1453 -type f \( -name '*.parquet' -o -name '*.csv' \) | sort | xargs md5sum | md5sum | cut -c1-32
ls large_ofi0.1453; python3 -c "import json;print(json.load(open('large_ofi0.1453/run_manifest.json')).get('param_overrides'))" 2>/dev/null || ls large_ofi0.1453
