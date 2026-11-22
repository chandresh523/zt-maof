#!/bin/bash
# PoC v4 on a second Mac (amendment 4): installs Python once, then runs seeds 39, 38, 37, ... in hybrid
# mode (ViT-B on the CPU, everything else on the Apple GPU), after its own one-time check.
#
#   cd ~/zt_maof_v4 && bash start_second_mac.sh          # start, or resume after Ctrl-C
#   bash start_second_mac.sh pack                          # at the cutoff: results_second_mac.zip
#
# Cutoff: 10 Oct 2026, 12:00 IST. Seeds finishing later are not used.
set -u
cd "$(dirname "$0")"
if [ "${1:-}" = "pack" ]; then
  zip -q -r results_second_mac.zip results_v4/seed*_v4.json results_v4/votes_v4_seed*.npz \
      results_v4/partial/device_seed*.txt results_v4/partial/hybrid_verified.txt logs/v4_seed*.log \
      logs/verify_hybrid.txt logs/probe_v4.txt 2>/dev/null
  echo "Wrote results_second_mac.zip ($(du -h results_second_mac.zip | cut -f1))."
  echo "Copy it into the poc_v2 folder on the first Mac and tell Claude."
  exit 0
fi
if [ ! -x .venv/bin/python ]; then
  echo "First run: installing Python 3.11.16 and the same package versions as the first Mac (5-10 minutes)..."
  if ! command -v uv >/dev/null 2>&1; then
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v uv >/dev/null 2>&1; then
      echo "Installing uv (the Python installer the first Mac uses)..."
      curl -LsSf https://astral.sh/uv/install.sh | sh || { echo "Could not install uv: see https://docs.astral.sh/uv/"; exit 1; }
    fi
  fi
  uv python install 3.11.16 || exit 1
  uv venv --python 3.11.16 .venv || exit 1
  uv pip install --python .venv/bin/python torch==2.14.1 torchvision==0.29.1 timm==1.0.30 rasterio==1.4.4 \
      scikit-learn==1.9.1 scipy==1.17.1 numpy==2.4.6 networkx==3.6.1 tifffile==2026.3.3 \
      huggingface_hub==2.1.1 safetensors==0.8.0 pillow==12.3.0 pyyaml==6.0.3 || exit 1
fi
.venv/bin/python -c "import torch, timm; print('torch', torch.__version__, '| Apple GPU:', torch.backends.mps.is_available())" || exit 1
MEM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
[ "$MEM_GB" -lt 16 ] && echo "Warning: ${MEM_GB} GB of memory; 16 GB or more is recommended."
export V4_ROLE=second
exec caffeinate -ims bash run_v4_mac.sh
