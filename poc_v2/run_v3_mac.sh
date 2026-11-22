#!/bin/bash
# PoC v3 on a Mac: 20 seeds (protocol fixed in PREREGISTRATION_v3.md), then the pre-registered tests.
#
#   cd "<your folder>/poc_v2"
#   caffeinate -i bash run_v3_mac.sh
#
# Needs the .venv and data/ms_pool created by run_mac.sh (v2), and reuses the v2
# model checkpoints in results/ckpt for seeds 0-9.  Resumable: rerun the same
# command after any interruption; finished seeds and finished stages are kept.
set -u
cd "$(dirname "$0")"
# Ctrl-C stops the seeds too (background jobs of a script ignore Ctrl-C on their own)
stop_all() { echo; echo "Stopping: ending every run_v3.py process..."; pkill -f "run_v3.py --seed" 2>/dev/null; exit 130; }
trap stop_all INT TERM
T_START=$(date +%s)
PY=".venv/bin/python"
[ -x "$PY" ] || { echo "No .venv here. Run 'bash run_mac.sh' once first (it builds .venv and the tile pool)."; exit 1; }
[ -d data/ms_pool/EuroSAT_MS ] || { echo "No data/ms_pool. Run 'bash run_mac.sh' once first."; exit 1; }

# ---- pre-registration lock: the code must match the hashes fixed before the run
"$PY" - <<'EOF' || { [ "${ALLOW_CHANGED:-0}" = "1" ] || exit 1; }
import hashlib, sys
bad = []
for line in open("PREREGISTRATION_v3.sha256"):
    h, f = line.split()
    if hashlib.sha256(open(f, "rb").read()).hexdigest() != h:
        bad.append(f)
if bad:
    print("Code differs from the pre-registered version:", ", ".join(bad))
    print("Set ALLOW_CHANGED=1 to run anyway (it will be reported as a deviation).")
    sys.exit(1)
print("Pre-registered code verified.")
EOF

# ---- device: decided once for all seeds (probe_device.py: gradient check + speed test)
export PYTORCH_ENABLE_MPS_FALLBACK=1
CORES=$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || sysctl -n hw.physicalcpu)
MEM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
echo "Checking the Apple GPU (about a minute)..."
PROBE=$(OMP_NUM_THREADS=$CORES "$PY" probe_device.py 2>&1); echo "$PROBE" | sed 's/^/   /'
DEVICE=$(echo "$PROBE" | grep '^DEVICE=' | tail -n 1 | cut -d= -f2); DEVICE=${DEVICE:-cpu}
if [ "$DEVICE" = "mps" ]; then
  JOBS=1; THREADS=$CORES
  echo "Crafting on the Apple GPU, one seed at a time."
  # Amendment 2: seeds already crafted on CPU are kept (seed 0 is rechecked on the GPU at the end)
else
  JOBS="${JOBS:-$(( MEM_GB / 6 ))}"; [ "$JOBS" -lt 1 ] && JOBS=1; [ "$JOBS" -gt 2 ] && JOBS=2
  THREADS=$(( CORES / JOBS )); [ "$THREADS" -lt 1 ] && THREADS=1
  echo "Crafting on CPU, ${JOBS} seed(s) at a time (slow: about 1.5 h per seed)."
fi
export OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS VECLIB_MAXIMUM_THREADS=$THREADS
mkdir -p results_v3 logs

done_seed() { [ -f "results_v3/ms_seed$1_v3.json" ] && [ -f "results_v3/votes_v3_ms_seed$1.npz" ]; }
run_one() {
  s=$1
  if done_seed "$s"; then echo "seed $s: already done"; return 0; fi
  if pgrep -f "run_v3.py --seed $s " >/dev/null 2>&1; then
    echo "seed $s: another process is already running it; stop that one first (pkill -f run_v3.py)"; return 1
  fi
  t0=$(date +%s)
  echo "seed $s: started $(date '+%a %H:%M')   (progress: tail -f logs/v3_seed$s.log)"
  echo "=== start $(date)" >> "logs/v3_seed$s.log"
  if "$PY" run_v3.py --seed "$s" --data data/ms_pool --manifest data/eurosat_ms_pool_manifest.txt \
       --ckpt-dir results/ckpt --out results_v3 --device "$DEVICE" >> "logs/v3_seed$s.log" 2>&1; then
    echo "seed $s: finished $(date '+%a %H:%M') after $(( ($(date +%s) - t0) / 60 )) min"
  else
    echo "seed $s: FAILED (see logs/v3_seed$s.log)"
  fi
}

N_DONE_AT_START=0
for s in $(seq 0 19); do done_seed "$s" && N_DONE_AT_START=$((N_DONE_AT_START + 1)); done
for s in $(seq 0 19); do
  run_one "$s" &
  while [ "$(jobs -rp | wc -l | tr -d ' ')" -ge "$JOBS" ]; do sleep 10; done
  N=0; for k in $(seq 0 19); do done_seed "$k" && N=$((N + 1)); done
  NEW=$((N - N_DONE_AT_START))
  if [ "$NEW" -gt 0 ] && [ "$N" -lt 20 ]; then
    EL=$(( $(date +%s) - T_START )); LEFT=$(( (20 - N) * EL / NEW ))
    echo "   $N of 20 seeds done; about $(( LEFT / 3600 )) h $(( (LEFT % 3600) / 60 )) min to go"
  fi
done
wait

MISSING=""
for s in $(seq 0 19); do done_seed "$s" || MISSING="$MISSING $s"; done
if [ -n "$MISSING" ]; then
  echo "Seeds not finished:$MISSING. Rerun the same command to resume them."
  exit 1
fi
# Amendment 2 device check: seed 0 crafted again on the GPU, compared with its CPU version (never pooled)
if [ "$DEVICE" = "mps" ] && [ ! -f results_v3_gpucheck/ms_seed0_v3.json ]; then
  echo "device check: seed 0 again on the GPU (about 30 min)"
  "$PY" run_v3.py --seed 0 --data data/ms_pool --manifest data/eurosat_ms_pool_manifest.txt \
    --ckpt-dir results/ckpt --out results_v3_gpucheck --device mps >> logs/v3_gpucheck_seed0.log 2>&1 \
    || echo "device check failed (logs/v3_gpucheck_seed0.log); the main results are unaffected"
fi
"$PY" aggregate_v3.py > logs/aggregate_v3.log 2>&1 || { echo "aggregate_v3.py failed (logs/aggregate_v3.log)"; exit 1; }
echo ""
echo "ALL DONE in $(( ($(date +%s) - T_START) / 60 )) min. Results: results_v3/results_v3.json and results_v3/SUMMARY_v3.md"
