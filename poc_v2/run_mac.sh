#!/bin/bash
# PoC v2 on a Mac: all ten seeds (CPU), then pool, check and tabulate.
#
#   cd "<your folder>/poc_v2"
#   caffeinate -i ./run_mac.sh
#
# First run only: builds .venv (needs internet once) and unzips the tile pool.
# After that it runs offline.  Resumable: if it stops, run the same command
# again; finished seeds are skipped and a half-done seed restarts from its
# saved models.  Results land in results/ next to this script.
#
# Optional: JOBS=2 caffeinate -i ./run_mac.sh   (seeds in parallel; each needs ~3 GB RAM)
set -u
cd "$(dirname "$0")"
T_START=$(date +%s)

# ---- Python >= 3.10 -------------------------------------------------------
PYBASE=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PYBASE="$c"; break
  fi
done
if [ -z "$PYBASE" ]; then
  echo "Need Python 3.10 or newer. Install it from https://www.python.org/downloads/macos/ (or: brew install python@3.12), then rerun."
  exit 1
fi

# ---- environment (first run only) ----------------------------------------
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Creating .venv with $PYBASE and installing requirements (one-time, needs internet)..."
  "$PYBASE" -m venv .venv || exit 1
  "$PY" -m pip install --quiet --upgrade pip || exit 1
  "$PY" -m pip install --quiet -r requirements.txt || { echo "pip install failed"; rm -rf .venv; exit 1; }
fi
"$PY" -c 'import torch, numpy, scipy, sklearn, networkx, tifffile' || { echo "environment broken: delete .venv and rerun"; exit 1; }

# ---- tile pool (first run only) ------------------------------------------
if [ ! -d data/ms_pool/EuroSAT_MS ]; then
  echo "Unzipping the 12,000-tile pool (one-time)..."
  mkdir -p data/ms_pool
  for z in data/eurosat_ms_pool_part1.zip data/eurosat_ms_pool_part2.zip data/eurosat_ms_pool_part3.zip; do
    unzip -q -n "$z" -d data/ms_pool || { echo "unzip failed on $z"; exit 1; }
  done
fi
N=$(find data/ms_pool/EuroSAT_MS -name '*.tif' | wc -l | tr -d ' ')
[ "$N" = "12000" ] || { echo "Expected 12000 tiles in data/ms_pool, found $N. Delete data/ms_pool and rerun."; exit 1; }

# ---- parallelism ----------------------------------------------------------
CORES=$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || sysctl -n hw.physicalcpu)
MEM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
if [ -z "${JOBS:-}" ]; then
  JOBS=$(( MEM_GB / 6 )); [ "$JOBS" -lt 1 ] && JOBS=1; [ "$JOBS" -gt 3 ] && JOBS=3
  [ "$JOBS" -gt $(( CORES / 2 )) ] && JOBS=$(( CORES / 2 )); [ "$JOBS" -lt 1 ] && JOBS=1
fi
THREADS=$(( CORES / JOBS )); [ "$THREADS" -lt 1 ] && THREADS=1
export OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS VECLIB_MAXIMUM_THREADS=$THREADS
echo "Mac: ${CORES} performance cores, ${MEM_GB} GB RAM -> ${JOBS} seed(s) at a time, ${THREADS} threads each"

# ---- seeds ----------------------------------------------------------------
mkdir -p results logs
done_seed() { [ -f "results/votes_ms_seed$1.npz" ] && grep -q '"zt-maof-poc-v2/2"' "results/ms_seed$1.json" 2>/dev/null; }
run_one() {
  s=$1
  if done_seed "$s"; then echo "seed $s: already done"; return 0; fi
  echo "seed $s: started $(date '+%H:%M')   (progress: tail -f logs/mac_seed$s.log)"
  echo "=== start $(date)" >> "logs/mac_seed$s.log"
  if "$PY" run_seed.py --dataset ms --data data/ms_pool --manifest data/eurosat_ms_pool_manifest.txt \
       --seed "$s" --out results >> "logs/mac_seed$s.log" 2>&1; then
    echo "seed $s: finished $(date '+%H:%M')"
  else
    echo "seed $s: FAILED (see logs/mac_seed$s.log)"
  fi
}
for s in 0 1 2 3 4 5 6 7 8 9; do
  run_one "$s" &
  while [ "$(jobs -rp | wc -l | tr -d ' ')" -ge "$JOBS" ]; do sleep 5; done
done
wait

MISSING=""
for s in 0 1 2 3 4 5 6 7 8 9; do done_seed "$s" || MISSING="$MISSING $s"; done
if [ -n "$MISSING" ]; then
  echo "Seeds not finished:$MISSING. Rerun the same command to resume them."
  exit 1
fi

# ---- pool, check, tabulate ------------------------------------------------
"$PY" aggregate.py      > logs/aggregate.log 2>&1 || { echo "aggregate.py failed (logs/aggregate.log)"; exit 1; }
"$PY" verify_pooled.py  > logs/verify.log    2>&1; V=$?
"$PY" posthoc_votes.py  > logs/posthoc.log   2>&1 || { echo "posthoc_votes.py failed (logs/posthoc.log)"; exit 1; }
"$PY" posthoc_extra.py  > logs/posthoc_extra.log 2>&1 || { echo "posthoc_extra.py failed (logs/posthoc_extra.log)"; exit 1; }
"$PY" summarize.py      > logs/summarize.log 2>&1 || { echo "summarize.py failed (logs/summarize.log)"; exit 1; }
MIN=$(( ( $(date +%s) - T_START ) / 60 ))
echo ""
echo "ALL DONE in ${MIN} min. Verification: $(tail -n 1 logs/verify.log)"
[ "$V" -eq 0 ] || echo "WARNING: verify_pooled.py reported failures (logs/verify.log)."
echo "Results: results/results.json, results/posthoc_votes.json, results/SUMMARY.md"
