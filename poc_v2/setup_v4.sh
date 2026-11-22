#!/bin/bash
# ZT-MAOF v4 one-time setup for macOS. Re-runnable: finished steps are skipped, partial downloads resume.
#   cd "$HOME/Research (Carbon Credits)/poc_v2" && caffeinate -i bash setup_v4.sh
# Fetches ~0.8 GB of model weights, 0.9 GB EuroSAT-SAR, and the ESA CCI Biomass 2017 tiles over our pool.
set -o pipefail
cd "$(dirname "$0")" || exit 1
ROOT="$(pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "No .venv in $ROOT"; exit 1; }
[ -f prepare_v4_data.py ] || { echo "prepare_v4_data.py must sit next to setup_v4.sh"; exit 1; }
mkdir -p logs models data/cci_biomass
LOG="logs/setup_v4_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
FAIL=""
step() { printf '\n=== %s  [%s] ===\n' "$1" "$(date '+%H:%M:%S')"; }
export TORCH_HOME="$ROOT/models/torch" HF_HOME="$ROOT/models/hf" HF_HUB_DISABLE_TELEMETRY=1 PYTHONUNBUFFERED=1
df -h . | tail -1

step "1/5  Python packages (torch stays as it is)"
TORCH_V="$("$PY" -c 'import torch; print(torch.__version__.split("+")[0])')" || { echo "torch not importable in .venv"; exit 1; }
"$PY" -m pip freeze > logs/pip_freeze_before_v4.txt 2>/dev/null
if "$PY" -c 'import torchvision, timm, rasterio, certifi, scipy' 2>/dev/null; then
  echo "already installed"
else
  "$PY" -m pip install "torch==$TORCH_V" torchvision==0.29.1 timm==1.0.30 rasterio==1.5.2 certifi scipy \
  || "$PY" -m pip install "torch==$TORCH_V" torchvision timm rasterio certifi scipy \
  || { echo "pip install failed (see above)"; exit 1; }
fi
"$PY" -m pip freeze > logs/pip_freeze_v4.txt
"$PY" -c 'import torch,torchvision,timm,rasterio;print("torch",torch.__version__,"| torchvision",torchvision.__version__,"| timm",timm.__version__,"| rasterio",rasterio.__version__,"| GDAL",rasterio.__gdal_version__)' \
  || { echo "import check failed"; exit 1; }

step "2/5  Pretrained weights -> models/"
SSL_CERT_FILE="$("$PY" -c 'import certifi; print(certifi.where())')" "$PY" prepare_v4_data.py weights || FAIL="$FAIL weights"

step "3/5  EuroSAT-SAR (924 MB) -> data/eurosat_sar/"
SAR_ZIP="data/EuroSAT-SAR.zip"
SAR_URL="https://huggingface.co/datasets/wangyi111/EuroSAT-SAR/resolve/main/EuroSAT-SAR.zip"
if [ -f data/eurosat_sar/.unzipped ]; then
  echo "already extracted"
else
  if ! unzip -tqq "$SAR_ZIP" >/dev/null 2>&1; then
    curl -L --fail --retry 8 --retry-delay 15 --progress-bar -C - -o "$SAR_ZIP" "$SAR_URL" \
    || { echo "resume failed, restarting"; rm -f "$SAR_ZIP"; curl -L --fail --retry 8 --retry-delay 15 --progress-bar -o "$SAR_ZIP" "$SAR_URL"; }
  fi
  if unzip -tqq "$SAR_ZIP" >/dev/null 2>&1; then
    rm -rf data/eurosat_sar && mkdir -p data/eurosat_sar \
    && unzip -q "$SAR_ZIP" -d data/eurosat_sar -x '__MACOSX/*' && touch data/eurosat_sar/.unzipped
  else
    echo "EuroSAT-SAR zip missing or damaged. Manual route: download EuroSAT-SAR.zip from"
    echo "  https://huggingface.co/datasets/wangyi111/EuroSAT-SAR (Files tab) to $ROOT/$SAR_ZIP, then re-run."
    FAIL="$FAIL sar-download"
  fi
fi
if [ -f data/eurosat_sar/.unzipped ]; then "$PY" prepare_v4_data.py sar || FAIL="$FAIL sar-pairing"; fi

step "4/5  ESA CCI Biomass 2017, AGB + SD -> data/cci_biomass/"
"$PY" prepare_v4_data.py cci || FAIL="$FAIL cci"

step "5/5  Check"
"$PY" prepare_v4_data.py summary || FAIL="$FAIL summary"
echo
if [ -z "$FAIL" ]; then echo "SETUP v4 COMPLETE. Log: $LOG"
else echo "SETUP v4 INCOMPLETE:$FAIL. Re-run the same command; finished parts are skipped. Log: $LOG"; fi
sleep 1
