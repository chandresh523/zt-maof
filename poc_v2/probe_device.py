"""
probe_device.py -- decide once, for every seed, where attacks are crafted.

Checks that Apple-GPU (MPS) input gradients agree with CPU in sign and
direction, then times a short PGD run on both.  Prints one final line:
    DEVICE=mps  or  DEVICE=cpu
Uses randomly initialized committee-shaped models and random tiles: the test is
numerical and about speed, it needs no data.
"""
from __future__ import annotations

import time

import numpy as np
import torch

from attacks_v3 import OnDevice, grad_agreement, pgd
from config import AGENT_RECIPES, PUBLIC_RECIPE
from models import Agent

C = 13


def build():
    ms = [Agent(AGENT_RECIPES[0], C, 1), Agent(PUBLIC_RECIPE, C, 2)]
    for tr, s in (("hflip", 3), ("blur3x3", 4), ("gain_jitter", 5)):
        r = dict(PUBLIC_RECIPE, name=f"P_{tr}", transform=tr)
        ms.append(Agent(r, C, s))
    for m in ms:
        m.eval()
    return ms


def main():
    torch.manual_seed(0)
    ms = build()
    x = np.random.default_rng(0).random((256, C, 64, 64), dtype=np.float32)
    have = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    if not have:
        print("No Apple GPU (MPS) in this PyTorch build.")
        print("DEVICE=cpu")
        return
    try:
        r = grad_agreement(ms, torch.from_numpy(x[:16]))
    except Exception as e:
        print(f"MPS gradient check raised {type(e).__name__}: {e}")
        print("DEVICE=cpu")
        return
    print(f"MPS vs CPU input gradients: cosine {r['cosine']:.4f}, sign agreement {r['sign_agreement']:.4f}")
    if not r["ok"]:
        print("MPS gradients disagree with CPU; crafting stays on CPU.")
        print("DEVICE=cpu")
        return
    ens = ms[1:4]                                   # three backbone-sized models, like C1
    times = {}
    for dev in ("cpu", "mps"):
        d = OnDevice(dev)
        pgd(ens, x[:64], seed=0, dev=d, steps=1)     # warm-up
        if dev == "mps":
            torch.mps.synchronize()
        t0 = time.time()
        pgd(ens, x, seed=0, dev=d, steps=5)
        if dev == "mps":
            torch.mps.synchronize()
        times[dev] = time.time() - t0
    sp = times["cpu"] / times["mps"]
    print(f"PGD timing on 256 tiles x 5 steps x 3 models: CPU {times['cpu']:.1f}s, MPS {times['mps']:.1f}s "
          f"({sp:.1f}x)")
    print("DEVICE=mps" if sp >= 1.5 else "DEVICE=cpu")


if __name__ == "__main__":
    main()
