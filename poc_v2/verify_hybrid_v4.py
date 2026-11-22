#!/usr/bin/env python3
"""verify_hybrid_v4.py -- amendment 3 checks, run once by run_v4_mac.sh before the hybrid run.

1. Same arithmetic: the rewritten pgd() and pgd_joint() give bit-identical tiles to the pre-amendment
   code (results_v4/_stale/pre_amend3/attacks_v4.py) when every model sits on one device.
2. Hybrid placement (ViT-B on the CPU in a worker thread, every other model on the Apple GPU) matches
   the all-CPU result on nearly every pixel; the rest is float rounding, as between any two devices.
3. Speed of one PGD step through A1-A5 + A6d: all on the GPU vs hybrid.
4. A complete tiny run of run_v4.py --device hybrid (own output folder, smoke_hybrid/).
Writes results_v4/partial/hybrid_verified.txt when everything passes.  Option: --no-smoke."""
import os

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import importlib.util
import subprocess
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import attacks_v4 as new
from attacks_v4 import HybridDevice, OnDevice
from models_v4 import A6Proxy, Net

HERE = os.path.dirname(os.path.abspath(__file__))
OLD = os.path.join(HERE, "results_v4", "_stale", "pre_amend3", "attacks_v4.py")
MPS = torch.backends.mps.is_available()
GPU = "mps" if MPS else "cpu"
EPS = 8 / 255
T0 = time.time()
fails, lines = [], []


def say(s):
    print(s, flush=True)
    lines.append(s)


def check(name, ok, detail=""):
    say(f"  [{'pass' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def agree(a, b):
    return float((np.abs(a - b) <= 1e-6).mean())


spec = importlib.util.spec_from_file_location("attacks_v4_pre_amend3", OLD)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

BANDS = "B01 B02 B03 B04 B05 B06 B07 B08 B09 B10 B11 B12 B8A".split()
BI = {b: i for i, b in enumerate(BANDS)}
torch.manual_seed(0)
M = {k: Net(k, arch, "scratch", BI, "base", load_weights=False).eval()
     for k, arch in (("A1", "resnet50"), ("A2", "densenet121"), ("A3", "efficientnet_b0"),
                     ("A4", "vit"), ("A5", "mobilenet_v3_small"))}
M["A6d"] = A6Proxy(np.zeros(13), np.full(13, 10000.0), BI).eval()


class Rq(nn.Module):
    """Stand-in for the regressor R (same .quantity() interface)."""

    def __init__(self):
        super().__init__()
        self.c, self.l = nn.Conv2d(13, 8, 3), nn.Linear(8, 1)

    def quantity(self, x):
        return self.l(F.relu(self.c(x)).mean((2, 3))).squeeze(1)


R = Rq().eval()
x = np.random.default_rng(0).random((12, 13, 64, 64), dtype=np.float32)
cpu = OnDevice("cpu")

say("1) Same arithmetic as the pre-amendment code (every model on the CPU)")
cases = [("plain PGD, A1 + A4", [M["A1"], M["A4"]], {}),
         ("MI-DI with an EOT group (A3 | A4) + A5 + A6d", [(M["A3"], M["A4"]), M["A5"], M["A6d"]],
          {"mi": 1.0, "di": True}),
         ("single model", [M["A5"]], {})]
for name, ens, kw in cases:
    a = old.pgd(ens, x, seed=11, dev=cpu, eps=EPS, steps=4, batch=8, **kw)
    b = new.pgd(ens, x, seed=11, dev=cpu, eps=EPS, steps=4, batch=8, **kw)
    check(name, np.array_equal(a, b), f"max |diff| {np.abs(a - b).max():.1e}")
ens_j = [M["A5"], (M["A3"], M["A4"])]
a = old.pgd_joint(ens_j, R, x, cap_q=0.5, seed=12, dev=cpu, eps=EPS, steps=3, batch=8)
b = new.pgd_joint(ens_j, R, x, cap_q=0.5, seed=12, dev=cpu, eps=EPS, steps=3, batch=8)
check("spoof-then-inflate (pgd_joint)", np.array_equal(a, b), f"max |diff| {np.abs(a - b).max():.1e}")

say(f"2) Hybrid placement (ViT-B on the CPU in a worker thread, the rest on {GPU})")
hyb = HybridDevice(GPU)
check("ViT-B crafts on the CPU", next(hyb(M["A4"]).parameters()).device.type == "cpu")
check(f"ResNet-50 crafts on {GPU}", next(hyb(M["A1"]).parameters()).device.type == GPU)
check(f"votes: ViT-B copy on {GPU}", next(hyb.votes_copy(M["A4"]).parameters()).device.type == GPU)


class _SyncPool:
    """Runs the CPU side at once: the same placement without the worker thread."""

    def submit(self, f, *a):
        v = f(*a)
        return type("Done", (), {"result": lambda self: v})()


ens = [M["A1"], M["A4"], (M["A2"], M["A4"]), M["A5"], M["A6d"]]
kw = dict(seed=13, eps=EPS, steps=5, batch=8, mi=1.0, di=True)
ref = new.pgd(ens, x, dev=cpu, **kw)                                  # every model on the CPU
hy = new.pgd(ens, x, dev=hyb, **kw)
hy2 = new.pgd(ens, x, dev=hyb, **kw)
seq = HybridDevice(GPU)
seq.pool = _SyncPool()
sq = new.pgd(ens, x, dev=seq, **kw)
check("the worker thread changes nothing (vs the same placement without it)", agree(hy, sq) >= agree(hy, hy2) - 0.01,
      f"{100 * agree(hy, sq):.2f}% of pixels identical; same run twice {100 * agree(hy, hy2):.2f}%")
check("perturbation within eps", float(np.abs(hy - x).max()) <= EPS + 1e-6, f"max {255 * np.abs(hy - x).max():.3f}/255")
ja = new.pgd_joint(ens_j, R, x, cap_q=0.5, seed=14, dev=cpu, eps=EPS, steps=3, batch=8)
jb = new.pgd_joint(ens_j, R, x, cap_q=0.5, seed=14, dev=hyb, eps=EPS, steps=3, batch=8)
if MPS:                                    # rounding: compare with the pre-registered GPU worker (all on MPS)
    gpu_all = OnDevice("mps")
    al = new.pgd(ens, x, dev=gpu_all, **kw)
    check("PGD (MI-DI, EOT group): drift from the all-CPU result no larger than the GPU worker's",
          agree(hy, ref) >= agree(al, ref) - 0.01,
          f"pixels identical to all-CPU: hybrid {100 * agree(hy, ref):.2f}%, all on the GPU {100 * agree(al, ref):.2f}%")
    jc = new.pgd_joint(ens_j, R, x, cap_q=0.5, seed=14, dev=gpu_all, eps=EPS, steps=3, batch=8)
    check("spoof-then-inflate: drift no larger than the GPU worker's", agree(jb, ja) >= agree(jc, ja) - 0.01,
          f"hybrid {100 * agree(jb, ja):.2f}%, all on the GPU {100 * agree(jc, ja):.2f}%")
else:
    check("PGD (MI-DI, EOT group): identical to the all-CPU result", agree(hy, ref) >= 0.999, f"{100 * agree(hy, ref):.2f}%")
    check("spoof-then-inflate: identical to the all-CPU result", agree(jb, ja) >= 0.999, f"{100 * agree(jb, ja):.2f}%")

say("3) Speed: one PGD step through A1-A5 + A6d, batch 64")
if MPS:
    xb = np.random.default_rng(1).random((64, 13, 64, 64), dtype=np.float32)
    wb = [M[k] for k in ("A1", "A2", "A3", "A4", "A5", "A6d")]
    for d in (gpu_all, hyb):
        new.pgd(wb, xb, seed=1, dev=d, eps=EPS, steps=1, batch=64)          # warm-up
    t = {}
    for name, d in (("all on the GPU", gpu_all), ("hybrid", hyb)):
        t0 = time.perf_counter()
        new.pgd(wb, xb, seed=2, dev=d, eps=EPS, steps=4, batch=64)
        t[name] = (time.perf_counter() - t0) * 1000 / (4 * 64)
        say(f"     {name:<16}{t[name]:8.2f} ms per tile-step")
    check("hybrid faster than all on the GPU", t["hybrid"] < t["all on the GPU"],
          f"{t['all on the GPU'] / t['hybrid']:.1f}x")
else:
    say("     no Apple GPU here: skipped")

if "--no-smoke" not in sys.argv:
    say("4) A complete tiny run of run_v4.py --device hybrid (output in smoke_hybrid/)")
    out = os.path.join(HERE, "smoke_hybrid", time.strftime("%Y%m%d_%H%M%S"))
    cmd = [sys.executable, "run_v4.py", "--seed", "99", "--device", "hybrid", "--eval-device", "same",
           "--tiles", "4", "--epochs-scale", "0.03", "--steps", "2", "--coal-steps", "2", "--select-steps", "1",
           "--coal-tiles", "2", "--select-tiles", "2", "--subset-tiles", "2", "--acc-floor", "0", "--out", out]
    os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
    t0 = time.time()
    with open(os.path.join(HERE, "logs", "smoke_hybrid.log"), "w") as lf:
        rc = subprocess.call(cmd, cwd=HERE, stdout=lf, stderr=subprocess.STDOUT)
    ok = rc == 0 and os.path.exists(os.path.join(out, "seed99_smoke4_v4.json"))
    check("tiny end-to-end run", ok, f"exit {rc}, {time.time() - t0:.0f} s, log: logs/smoke_hybrid.log")

say(f"{'ALL CHECKS PASSED' if not fails else 'FAILED: ' + '; '.join(fails)} ({time.time() - T0:.0f} s)")
if not fails and "--no-smoke" not in sys.argv:
    os.makedirs(os.path.join(HERE, "results_v4", "partial"), exist_ok=True)
    with open(os.path.join(HERE, "results_v4", "partial", "hybrid_verified.txt"), "w") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S %Z") + "\n" + "\n".join(lines) + "\n")
sys.exit(1 if fails else 0)
