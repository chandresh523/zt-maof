#!/usr/bin/env python3
"""bench_devices_v4.py -- how fast each PoC v4 model runs on the CPU and on the Apple GPU (MPS).

Speed only: random weights and random tiles. Reads nothing from and writes nothing to results_v4/,
and changes none of the pre-registered (hash-locked) files.

    cd "$HOME/Research (Carbon Credits)/poc_v2"
    .venv/bin/python bench_devices_v4.py        # about 5 minutes; also saved to logs/bench_devices.txt
"""
import os

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")          # same setting as the real run
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import subprocess

try:                                                                # performance cores, as the CPU worker uses
    THREADS = int(subprocess.check_output(["sysctl", "-n", "hw.perflevel0.physicalcpu"]).strip())
except Exception:
    THREADS = os.cpu_count() or 4
os.environ.setdefault("OMP_NUM_THREADS", str(THREADS))
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", str(THREADS))

import copy
import time
import warnings

import numpy as np
import torch
import torch.nn.functional as F

from config import FOREST
from models_v4 import A6Proxy, Net

T_START = time.time()


torch.set_num_threads(THREADS)                                      # as the CPU worker runs
HAS_MPS = torch.backends.mps.is_available()
NAN = float("nan")
OUT = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def sync(*devs):
    if HAS_MPS and "mps" in devs:
        torch.mps.synchronize()


def safe(f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:                                          # one failed cell must not stop the rest
        say(f"      ({type(e).__name__}: {str(e)[:150]})")
        return NAN


def pgd_ms(placement, steps=4, warm=2, batch=64):
    """placement: list of (model, device). Targeted PGD steps with per-model gradients summed, as in
    attacks_v4.pgd. Returns milliseconds per tile per step."""
    main = "mps" if any(d == "mps" for _, d in placement) else "cpu"
    devs = {d for _, d in placement} | {main}
    gen = torch.Generator().manual_seed(1)
    xa = torch.rand(batch, 13, 64, 64, generator=gen).to(main)
    tgt = {d: torch.full((batch,), FOREST, dtype=torch.long, device=d) for d in devs}
    t0 = time.perf_counter()
    for i in range(warm + steps):
        if i == warm:
            sync(*devs)
            t0 = time.perf_counter()
        grad = torch.zeros_like(xa)
        for m, d in placement:
            xi = xa.detach().to(d).requires_grad_(True)
            g, = torch.autograd.grad(F.cross_entropy(m.logits(xi), tgt[d]), xi)
            grad += g.to(main)
        xa = (xa - (2 / 255) * grad.sign()).clamp(0, 1)
    sync(*devs)
    return (time.perf_counter() - t0) * 1000 / (steps * batch)


def fwd_ms(m, d, n=3, warm=1, batch=256):
    x = torch.rand(batch, 13, 64, 64).to(d)
    t0 = time.perf_counter()
    with torch.no_grad():
        for i in range(warm + n):
            if i == warm:
                sync(d)
                t0 = time.perf_counter()
            m.logits(x)
    sync(d)
    return (time.perf_counter() - t0) * 1000 / (n * batch)


def row(name, c, g):
    tag = ""
    if not (np.isnan(c) or np.isnan(g)):
        tag = f"CPU, {g / c:.1f}x" if c < g else f"GPU, {c / g:.1f}x"
    return f"   {name:<36}{c:>9.2f}{g:>9.2f}   {tag}"


def plain_attention(m):
    v = copy.deepcopy(m)
    for mod in v.modules():
        if hasattr(mod, "fused_attn"):
            mod.fused_attn = False
    return v


BANDS = "B01 B02 B03 B04 B05 B06 B07 B08 B09 B10 B11 B12 B8A".split()
BI = {b: i for i, b in enumerate(BANDS)}
SPECS = [("A1", "ResNet-50", "resnet50"), ("A2", "DenseNet-121", "densenet121"),
         ("A3", "EfficientNet-B0", "efficientnet_b0"), ("A4", "ViT-B/16", "vit"),
         ("A5", "MobileNetV3-Small", "mobilenet_v3_small")]
KEYS = [k for k, _, _ in SPECS] + ["A6d"]
LABEL = {k: f"{k} {n}" for k, n, _ in SPECS}
LABEL["A6d"] = "A6d forest proxy (MLP)"

say(f"PoC v4 device benchmark: torch {torch.__version__}, {THREADS} CPU threads (performance cores), "
    f"Apple GPU {'available' if HAS_MPS else 'NOT available'}.")
say("Random weights and tiles: speed only. Nothing in results_v4/ is read or changed.")
say("Building models...")
torch.manual_seed(0)
cpu = {k: Net(k, arch, "scratch", BI, "base", load_weights=False).eval() for k, _, arch in SPECS}
cpu["A6d"] = A6Proxy(np.zeros(13), np.full(13, 10000.0), BI).eval()
gpu = {k: copy.deepcopy(m).to("mps").eval() for k, m in cpu.items()} if HAS_MPS else {}

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")

    say()
    say("1) One PGD step (forward + backward to the input), batch 64. Milliseconds per tile:")
    say(f"   {'model':<36}{'CPU':>9}{'GPU':>9}   faster")
    for k in KEYS:
        c = safe(pgd_ms, [(cpu[k], "cpu")])
        g = safe(pgd_ms, [(gpu[k], "mps")]) if HAS_MPS else NAN
        say(row(LABEL[k], c, g))
    vplain = plain_attention(gpu["A4"]) if HAS_MPS else None
    if HAS_MPS:
        p = safe(pgd_ms, [(vplain, "mps")])
        say(f"   {'A4 ViT-B/16, plain attention':<36}{'':>9}{p:>9.2f}   (GPU only; fused attention is the default)")

    say()
    say("2) Forward pass only (scoring tiles), batch 256. Milliseconds per tile:")
    say(f"   {'model':<36}{'CPU':>9}{'GPU':>9}   faster")
    for k in KEYS:
        c = safe(fwd_ms, cpu[k], "cpu")
        g = safe(fwd_ms, gpu[k], "mps") if HAS_MPS else NAN
        say(row(LABEL[k], c, g))

    if HAS_MPS:
        say()
        say("3) One PGD step through the whole white-box set (A1-A5 + A6d), batch 64. Milliseconds per tile:")
        a = safe(pgd_ms, [(cpu[k], "cpu") for k in KEYS], steps=3, warm=1)
        b = safe(pgd_ms, [(gpu[k], "mps") for k in KEYS], steps=3, warm=1)
        d = safe(pgd_ms, [((vplain, "mps") if k == "A4" else (gpu[k], "mps")) for k in KEYS], steps=3, warm=1)
        c = safe(pgd_ms, [((cpu[k], "cpu") if k == "A4" else (gpu[k], "mps")) for k in KEYS], steps=3, warm=1)
        say(f"   all on CPU (the CPU worker)                 {a:9.2f}")
        say(f"   all on GPU (the GPU worker)                 {b:9.2f}")
        say(f"   all on GPU, ViT with plain attention        {d:9.2f}   {b / d:.1f}x faster than all on GPU")
        say(f"   split: ViT-B on CPU, everything else on GPU {c:9.2f}   {b / c:.1f}x faster than all on GPU, "
            f"{a / c:.1f}x faster than all on CPU")

fell = sorted({str(w.message).split("'")[1] for w in caught
               if "fall back" in str(w.message) and str(w.message).count("'") >= 2})
say()
say("4) Operations the GPU could not run (silently done on the CPU instead): " + (", ".join(fell) if fell else "none"))
say()
say(f"Finished in {(time.time() - T_START) / 60:.1f} min.")
os.makedirs("logs", exist_ok=True)
open(os.path.join("logs", "bench_devices.txt"), "w").write("\n".join(OUT) + "\n")
print("Saved to logs/bench_devices.txt")
