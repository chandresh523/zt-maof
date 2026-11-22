"""
attacks.py -- L_inf-bounded attacks in [0,1]-normalized input units.

All attacks return x_adv with ||x_adv - x||_inf <= eps and x_adv in [0, 1].
Targeted attacks minimize cross-entropy to the target class (green-spoofing
targets Forest).  The perturbation is computed once per tile and the SAME
perturbed tile is shown to every committee member.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F

from config import ATTACK_BATCH, EPS, PGD_ALPHA, PGD_STEPS


def _batches(n: int, size: int = ATTACK_BATCH):
    for s in range(0, n, size):
        yield slice(s, min(n, s + size))


def _ce_targeted(models, xb, tb):
    # mean cross-entropy over one or more models (joint / ensemble attacker)
    return sum(F.cross_entropy(m.logits(xb), tb) for m in models) / len(models)


def fgsm_targeted(models, x: np.ndarray, target: int, eps: float = EPS) -> np.ndarray:
    models = models if isinstance(models, (list, tuple)) else [models]
    for m in models:
        m.eval()
    out = np.empty_like(x)
    for sl in _batches(x.shape[0]):
        xb = torch.from_numpy(x[sl]).clone().requires_grad_(True)
        tb = torch.full((xb.shape[0],), target, dtype=torch.long)
        g, = torch.autograd.grad(_ce_targeted(models, xb, tb), xb)
        out[sl] = (xb.detach() - eps * g.sign()).clamp(0.0, 1.0).numpy()
    return out


def pgd_targeted(models, x: np.ndarray, target: int, seed: int, eps: float = EPS,
                 alpha: float = PGD_ALPHA, steps: int = PGD_STEPS) -> np.ndarray:
    models = models if isinstance(models, (list, tuple)) else [models]
    for m in models:
        m.eval()
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for sl in _batches(x.shape[0]):
        x0 = torch.from_numpy(x[sl])
        tb = torch.full((x0.shape[0],), target, dtype=torch.long)
        delta = (torch.rand(x0.shape, generator=gen) * 2 - 1) * eps
        xa = (x0 + delta).clamp(0.0, 1.0)
        for _ in range(steps):
            xa.requires_grad_(True)
            g, = torch.autograd.grad(_ce_targeted(models, xa, tb), xa)
            xa = xa.detach() - alpha * g.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0.0, 1.0)
        out[sl] = xa.detach().numpy()
    return out


def pgd_quantity_ascent(regressor, x: np.ndarray, seed: int, eps: float = EPS,
                        alpha: float = PGD_ALPHA, steps: int = PGD_STEPS) -> np.ndarray:
    """Quantity-inflation: maximize the regressor's CDI output (white-box)."""
    regressor.eval()
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for sl in _batches(x.shape[0]):
        x0 = torch.from_numpy(x[sl])
        delta = (torch.rand(x0.shape, generator=gen) * 2 - 1) * eps
        xa = (x0 + delta).clamp(0.0, 1.0)
        for _ in range(steps):
            xa.requires_grad_(True)
            g, = torch.autograd.grad(regressor.quantity(xa).sum(), xa)
            xa = xa.detach() + alpha * g.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0.0, 1.0)
        out[sl] = xa.detach().numpy()
    return out


def random_sign(x: np.ndarray, seed: int, eps: float = EPS) -> np.ndarray:
    """Null perturbation: every input value moved by +/- eps at random."""
    rng = np.random.default_rng(seed)
    s = rng.integers(0, 2, size=x.shape).astype(np.float32) * 2 - 1
    return np.clip(x + eps * s, 0.0, 1.0).astype(np.float32)


def perturbation_stats(x: np.ndarray, x_adv: np.ndarray) -> dict:
    d = (x_adv - x).reshape(x.shape[0], -1)
    return {"linf_max": float(np.abs(d).max()),
            "l2_mean": float(np.linalg.norm(d, axis=1).mean()),
            "l2_max": float(np.linalg.norm(d, axis=1).max()),
            "dim": int(d.shape[1])}
