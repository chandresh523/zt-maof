"""
probe_device_v4.py -- decide once where v4 trains and crafts: Apple GPU (MPS) or CPU.

Per architecture, on the real v4 networks (public checkpoints widened to 13 bands; MobileNetV3 with
its BatchNorm statistics set on random tiles): logits and input gradients on MPS vs CPU (cosine,
sign agreement on non-negligible entries, max logit difference).  Then a timing of 5 PGD steps on
64 tiles through ResNet-50 + ViT.  Prints DEVICE=mps or DEVICE=cpu on the last line.
"""
from __future__ import annotations

import copy
import os
import platform
import sys
import time
import traceback

_here = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TORCH_HOME", os.path.join(_here, "models", "torch"))
os.environ.setdefault("HF_HOME", os.path.join(_here, "models", "hf"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
import torch
import torch.nn.functional as F

from attacks_v4 import OnDevice, grad_check, pgd
from models_v4 import Net

FOREST = 1
vit = sys.argv[1] if len(sys.argv) > 1 else "base"
band_idx = {f"B{i:02d}": i - 1 for i in range(1, 13)}
band_idx["B8A"] = 12
print(f"torch {torch.__version__}, macOS {platform.mac_ver()[0]}, machine {platform.machine()}, "
      f"MPS built {torch.backends.mps.is_built()}, available {torch.backends.mps.is_available()}", flush=True)
if not torch.backends.mps.is_available():
    print("DEVICE=cpu")
    sys.exit(0)
torch.manual_seed(0)
x = torch.from_numpy(np.random.default_rng(0).random((64, 13, 64, 64), dtype=np.float32))


worst_cos, worst_sign, ok_all, nets = 1.0, 1.0, True, {}
for arch, init in (("resnet50", "public"), ("densenet121", "public"), ("efficientnet_b0", "public"),
                   ("vit", "public"), ("mobilenet_v3_small", "scratch")):
    try:
        net = Net(arch, arch, init, band_idx, vit, load_weights=True)
        net.train()
        with torch.no_grad():                         # realistic BatchNorm statistics
            for _ in range(3):
                net(x[:32])
        net.eval()
        nets[arch] = net
        with torch.no_grad():
            dlog = float((net.logits(x[:16]) - copy.deepcopy(net).to("mps").logits(x[:16].to("mps")).cpu()).abs().max())
        r = grad_check([net], x[:16])
        cos, sign = r["cosine"], r["sign_agreement"]
        ok_all &= r["ok"]
        worst_cos, worst_sign = min(worst_cos, cos), min(worst_sign, sign)
        print(f"{arch:20s} cosine {cos:.5f}  sign agreement {sign:.5f}  max logit diff {dlog:.2e}  "
              f"{'ok' if r['ok'] else 'FAIL'}", flush=True)
    except Exception as e:
        ok_all = False
        print(f"{arch:20s} ERROR {type(e).__name__}: {e}", flush=True)
        traceback.print_exc()
print(f"worst cosine {worst_cos:.5f}, worst sign agreement {worst_sign:.5f}", flush=True)
if "resnet50" in nets and "vit" in nets:
    ens = [nets["resnet50"], nets["vit"]]
    xs = x.numpy()
    times = {}
    for d in ("cpu", "mps"):
        try:
            dev = OnDevice(d)
            pgd(ens, xs, seed=0, dev=dev, eps=8 / 255, steps=2)          # warm-up at the timed shape
            if d == "mps":
                torch.mps.synchronize()
            t0 = time.time()
            pgd(ens, xs, seed=0, dev=dev, eps=8 / 255, steps=5)
            if d == "mps":
                torch.mps.synchronize()
            times[d] = time.time() - t0
        except Exception as e:
            print(f"timing on {d} failed: {type(e).__name__}: {e}", flush=True)
    for d, s in times.items():
        print(f"{d}: 5 PGD steps x 64 tiles through ResNet-50 + ViT-{vit}: {s:.1f}s "
              f"({1000 * s / 320:.1f} ms per tile-step)", flush=True)
    if not ok_all or "mps" not in times:
        print("DEVICE=cpu")
    else:
        print("DEVICE=" + ("mps" if times["mps"] < times.get("cpu", 1e9) else "cpu"))
else:
    print("DEVICE=cpu")
