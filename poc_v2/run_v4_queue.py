"""
run_v4_queue.py -- run PoC v4 seeds one after another on any machine (Windows, Linux, macOS).

    python run_v4_queue.py --device cuda --seeds 20                    # pilot on an NVIDIA GPU
    python run_v4_queue.py --device cuda --prereg                      # the seeds PREREGISTRATION_v4.md assigns
                                                                       # to this machine (SEEDS_GPU=...)
Resumable: finished seeds are skipped and finished stages inside a seed are kept.  Each seed logs to
logs/v4_seed<k>.log.  Results go to results_v4/.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT_PROTO = "--coal-tiles 30 --coal-steps 50 --select-tiles 10 --subset-tiles 10"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu", "mps"])
    ap.add_argument("--seeds", default="", help='e.g. "20" or "31 32 33" or "31-40"')
    ap.add_argument("--prereg", action="store_true", help="take seeds, ViT and protocol from PREREGISTRATION_v4.md")
    ap.add_argument("--craft-batch", type=int, default=256)
    a = ap.parse_args()
    os.chdir(HERE)
    env = dict(os.environ, TORCH_HOME=os.path.join(HERE, "models", "torch"), HF_HOME=os.path.join(HERE, "models", "hf"),
               HF_HUB_OFFLINE="1", PYTHONUNBUFFERED="1")
    vit, proto = "base", PILOT_PROTO
    if a.prereg:
        txt = open("PREREGISTRATION_v4.md", encoding="utf-8").read()
        bad = []
        for line in open("PREREGISTRATION_v4.sha256", encoding="utf-8"):
            h, f = line.split()
            with open(f, "rb") as fh:                     # line endings: compare the bytes as shipped
                if hashlib.sha256(fh.read()).hexdigest() != h:
                    bad.append(f)
        if bad and os.environ.get("ALLOW_CHANGED") != "1":
            sys.exit(f"Code differs from the pre-registered version: {', '.join(bad)}")
        key = "SEEDS_GPU" if a.device == "cuda" else "SEEDS_MAC"
        seeds_txt = re.search(rf"^{key}=(.*)$", txt, re.M).group(1)
        vit = re.search(r"^VIT=(.*)$", txt, re.M).group(1).strip()
        proto = re.search(r"^PROTOCOL_ARGS=(.*)$", txt, re.M).group(1).strip()
    else:
        seeds_txt = a.seeds
    seeds = []
    for part in seeds_txt.split():
        if "-" in part:
            lo, hi = map(int, part.split("-"))
            seeds += list(range(lo, hi + 1)) if lo <= hi else list(range(lo, hi - 1, -1))
        else:
            seeds.append(int(part))
    if not seeds:
        sys.exit("no seeds given")
    os.makedirs("logs", exist_ok=True)
    os.makedirs("results_v4", exist_ok=True)
    extra = ["--eval-device", "same", "--craft-batch", str(a.craft_batch)] if a.device != "cpu" else []
    t_all = time.time()
    for s in seeds:
        if os.path.exists(os.path.join("results_v4", f"seed{s}_v4.json")):
            print(f"seed {s}: already done", flush=True)
            continue
        cmd = [sys.executable, "run_v4.py", "--seed", str(s), "--device", a.device, "--vit", vit] + extra + proto.split()
        print(f"seed {s}: started {time.strftime('%a %H:%M')}  (progress: logs/v4_seed{s}.log)", flush=True)
        t0 = time.time()
        with open(os.path.join("logs", f"v4_seed{s}.log"), "a", encoding="utf-8") as log:
            log.write(f"=== start {time.ctime()} on {a.device}: {' '.join(cmd)}\n")
            log.flush()
            rc = subprocess.call(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        if rc != 0:
            sys.exit(f"seed {s}: FAILED after {(time.time() - t0) / 60:.0f} min (see logs/v4_seed{s}.log); "
                     f"run the same command again to resume")
        print(f"seed {s}: finished after {(time.time() - t0) / 60:.0f} min", flush=True)
    print(f"all done in {(time.time() - t_all) / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
