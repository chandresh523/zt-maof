#!/bin/bash
# PoC v4 (the seven-agent committee) on a Mac, using the CPU and the Apple GPU at the same time:
# two workers (one per device) take seeds from a shared list, one seed each at a time.
#
#   cd "$HOME/Research (Carbon Credits)/poc_v2"
#   caffeinate -i bash run_v4_mac.sh pilot      # pilot: seeds 20 (CPU) and 21 (GPU) in parallel
#   caffeinate -i bash run_v4_mac.sh            # confirmatory seeds fixed in PREREGISTRATION_v4.md
#
# Amendment 3: one "hybrid" worker (ViT-B gradients on the CPU, every other model on the Apple GPU,
# both at once), checked once by verify_hybrid_v4.py.  V4_WORKERS=two restores the CPU + GPU workers.
# Amendment 4: a second Mac runs the seeds in descending order (SEEDS_GPU): V4_ROLE=second, see
# start_second_mac.sh.
#
# Resumable: rerun the same command after any interruption; finished seeds and stages are kept.
set -u
cd "$(dirname "$0")"
WPIDS=""
stop_all() {
  echo; echo "Stopping the workers and run_v4.py..."
  [ -n "$WPIDS" ] && kill $WPIDS 2>/dev/null
  pkill -f "run_v4.py --seed" 2>/dev/null
  sleep 2; pkill -9 -f "run_v4.py --seed" 2>/dev/null
  echo "Stopped. Rerun the same command to resume."; exit 130
}
trap stop_all INT TERM
PY=".venv/bin/python"
[ -x "$PY" ] || { echo "No .venv here."; exit 1; }
[ -f data/sar_pairs.csv ] && [ -f data/biomass_cci_2017.csv ] || { echo "Run setup_v4.sh first."; exit 1; }
if pgrep -f "run_v4.py --seed" >/dev/null 2>&1; then echo "run_v4.py is already running; stop it first (pkill -f run_v4.py)."; exit 1; fi
export TORCH_HOME="$PWD/models/torch" HF_HOME="$PWD/models/hf" HF_HUB_OFFLINE=1 PYTORCH_ENABLE_MPS_FALLBACK=1
PCORES=$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || sysctl -n hw.physicalcpu)
MEM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
mkdir -p results_v4 logs
rm -rf results_v4/claims && mkdir -p results_v4/claims

MODE="${1:-confirm}"
if [ "$MODE" = "pilot" ]; then
  SEEDS="20 21"; VIT="base"
  PROTO="--coal-tiles 30 --coal-steps 50 --select-tiles 10 --subset-tiles 10"
else
  [ -f PREREGISTRATION_v4.md ] && [ -f PREREGISTRATION_v4.sha256 ] || { echo "No PREREGISTRATION_v4 yet: run the pilot first."; exit 1; }
  "$PY" - <<'EOF' || { [ "${ALLOW_CHANGED:-0}" = "1" ] || exit 1; }
import hashlib, sys
bad = [f for h, f in (l.split() for l in open("PREREGISTRATION_v4.sha256"))
       if hashlib.sha256(open(f, "rb").read()).hexdigest() != h]
if bad:
    print("Code differs from the pre-registered version:", ", ".join(bad))
    print("Set ALLOW_CHANGED=1 to run anyway (reported as a deviation)."); sys.exit(1)
print("Pre-registered code verified.")
EOF
  SEEDS=$(grep -E '^SEEDS_MAC=' PREREGISTRATION_v4.md | cut -d= -f2)
  VIT=$(grep -E '^VIT=' PREREGISTRATION_v4.md | cut -d= -f2)
  PROTO=$(grep -E '^PROTOCOL_ARGS=' PREREGISTRATION_v4.md | cut -d= -f2-)
  if [ "${V4_ROLE:-first}" = "second" ]; then                                       # amendment 4
    G=$(grep -E '^SEEDS_GPU=' PREREGISTRATION_v4.md | cut -d= -f2)
    SEEDS=$(seq "${G%-*}" -1 "${G#*-}" | tr '\n' ' ')
  fi
fi

echo "Checking the Apple GPU (about two minutes)..."
PROBE=$("$PY" probe_device_v4.py "$VIT" 2>&1 | tee logs/probe_v4.txt); echo "$PROBE" | sed 's/^/   /'
WORKERS="cpu"
if echo "$PROBE" | grep -q "worst cosine" && ! echo "$PROBE" | grep -q "FAIL\|ERROR"; then
  if [ "${V4_WORKERS:-hybrid}" = "hybrid" ]; then WORKERS="hybrid"                     # amendment 3
  elif [ "$MEM_GB" -ge 16 ]; then WORKERS="cpu mps"; else echo "Only ${MEM_GB} GB of memory: one worker (CPU)."; fi
fi
if [ "$WORKERS" = "hybrid" ] && [ ! -f results_v4/partial/hybrid_verified.txt ]; then
  echo "Verifying the hybrid mode once (about 5-10 minutes)..."
  OMP_NUM_THREADS=$PCORES VECLIB_MAXIMUM_THREADS=$PCORES "$PY" verify_hybrid_v4.py 2>&1 | tee logs/verify_hybrid.txt | sed 's/^/   /'
  [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "Hybrid check FAILED (logs/verify_hybrid.txt). Nothing was started. Tell Claude."; exit 1; }
fi
echo "Memory ${MEM_GB} GB, ${PCORES} performance cores. Workers: ${WORKERS}. Seeds: ${SEEDS}."

done_seed() { [ -f "results_v4/seed$1_v4.json" ]; }
worker() {
  trap 'exit 130' INT TERM
  dev=$1
  if [ "$dev" = "hybrid" ]; then thr=$PCORES; args="--device hybrid --eval-device same"     # amendment 3
  elif [ "$dev" = "cpu" ]; then thr=$PCORES; args="--device cpu"; else thr=2; args="--device mps --eval-device same"; fi
  if [ "$dev" = "cpu" ] && echo "$WORKERS" | grep -q mps; then args="$args --train-device mps"; fi   # amendment 1
  for s in $SEEDS; do
    done_seed "$s" && continue
    mkdir "results_v4/claims/seed$s" 2>/dev/null || continue          # another worker has it
    t0=$(date +%s)
    echo "[$dev] seed $s started $(date '+%a %H:%M')   (progress: tail -f logs/v4_seed$s.log)"
    echo "=== start $(date) on $dev" >> "logs/v4_seed$s.log"
    OMP_NUM_THREADS=$thr VECLIB_MAXIMUM_THREADS=$thr "$PY" run_v4.py --seed "$s" --vit "$VIT" $args $PROTO \
         >> "logs/v4_seed$s.log" 2>&1
    rc=$?
    if [ $rc -eq 0 ]; then
      echo "[$dev] seed $s finished $(date '+%a %H:%M') after $(( ($(date +%s) - t0) / 60 )) min"
    elif [ $rc -ge 128 ]; then
      echo "[$dev] stopped during seed $s"; exit 130
    else
      echo "[$dev] seed $s FAILED (see logs/v4_seed$s.log); rerun the same command to resume"
    fi
  done
}
T_START=$(date +%s)
for w in $WORKERS; do worker "$w" & WPIDS="$WPIDS $!"; sleep 20; done
wait
echo "All done in $(( ($(date +%s) - T_START) / 60 )) min."
if [ "$MODE" = "pilot" ]; then echo "Tell Claude the pilot is done."; else "$PY" aggregate_v4.py; fi
