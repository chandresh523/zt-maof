"""
attacks_v3.py -- saturated attacks for PoC v3.

* pgd(): targeted-to-Forest L_inf PGD (default 100 steps, step eps/4, CE loss,
  random start).  An ensemble entry may be a list of models: one of them is
  drawn at every step (expectation over transformation, EOT), which is how an
  attacker who knows the public backbone and the verifiers' public input
  transforms attacks them all at the cost of one model.
  Optional momentum + input diversity (MI-DI) for transfer attacks.
* pgd_quantity(): CDI-inflation attack on the regressor R, either gate-blind
  (maximize CDI) or gate-aware (stop at the G5 band ceiling of the tile's class).
* a6_band_shift(): closed-form attack on the spectral-rule agent A6, whose
  features are tile means/stds of NDVI/NDWI/BSI and band means: a uniform
  +/-eps shift per band, signs chosen greedily to raise A6's Forest probability.
* pick_device(): Apple GPU (MPS) for crafting if it passes a gradient self-test
  against CPU, else CPU.  Crafting device does not change what is evaluated:
  perturbed tiles are scored by the CPU models.
"""
from __future__ import annotations

import copy

import numpy as np
import torch
import torch.nn.functional as F

from config import EPS, FOREST


# ----------------------------------------------------------------- device
def grad_agreement(models, xb: torch.Tensor) -> dict:
    """CPU vs MPS input gradients.  PGD uses only sign(grad), so the test is the
    sign agreement on non-negligible entries plus cosine similarity.  (Max-pool
    ties are routed differently by the two backends, so an elementwise max
    difference is not a useful criterion; that was the v3.0 test, amended.)"""
    t = torch.full((xb.shape[0],), FOREST, dtype=torch.long)
    worst_cos, worst_sign = 1.0, 1.0
    for m in models:
        gc = _grad(m, xb, t).flatten()
        md = copy.deepcopy(m).to("mps").eval()
        gm = _grad(md, xb.to("mps"), t.to("mps")).cpu().flatten()
        cos = float(F.cosine_similarity(gc, gm, dim=0))
        big = gc.abs() > 1e-3 * gc.abs().max()
        sign = float((torch.sign(gc[big]) == torch.sign(gm[big])).float().mean())
        worst_cos, worst_sign = min(worst_cos, cos), min(worst_sign, sign)
    return {"cosine": worst_cos, "sign_agreement": worst_sign,
            "ok": worst_cos >= 0.99 and worst_sign >= 0.97}


def pick_device(models, x_probe: np.ndarray, want: str = "auto", log=print) -> str:
    """want='cpu' or 'mps' is a decision already taken by the runner for every
    seed: 'mps' aborts if the check fails, so devices never mix across seeds."""
    if want == "cpu":
        return "cpu"
    have = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    if not have:
        if want == "mps":
            raise RuntimeError("MPS requested but not available")
        return "cpu"
    try:
        r = grad_agreement(models, torch.from_numpy(x_probe[:16]).float())
    except Exception as e:                       # unsupported op, driver problem, ...
        if want == "mps":
            raise
        log(f"MPS check failed ({type(e).__name__}: {e}); using CPU")
        return "cpu"
    log(f"MPS vs CPU gradients: cosine {r['cosine']:.4f}, sign agreement {r['sign_agreement']:.4f}")
    if not r["ok"]:
        if want == "mps":
            raise RuntimeError(f"MPS gradients disagree with CPU: {r}")
        return "cpu"
    return "mps"


def _grad(m, xb, t):
    xb = xb.clone().requires_grad_(True)
    g, = torch.autograd.grad(F.cross_entropy(m.logits(xb), t), xb)
    return g


class OnDevice:
    """Caches one device copy per model for crafting."""

    def __init__(self, device: str):
        self.device, self.cache = device, {}

    def __call__(self, m):
        if self.device == "cpu":
            return m
        k = id(m)
        if k not in self.cache:
            self.cache[k] = copy.deepcopy(m).to(self.device).eval()
        return self.cache[k]


# ----------------------------------------------------------------- PGD
def _diverse(x, gen):
    if torch.rand(1, generator=gen).item() >= 0.7:
        return x
    k = int(torch.randint(52, 64, (1,), generator=gen).item())
    xr = F.interpolate(x, size=(k, k), mode="bilinear", align_corners=False)
    pl = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
    pt = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
    return F.pad(xr, (pl, 64 - k - pl, pt, 64 - k - pt))


def pgd(ensemble, x: np.ndarray, seed: int, dev: OnDevice, eps: float = EPS, steps: int = 100,
        alpha: float | None = None, mi: float = 0.0, di: bool = False, batch: int = 256) -> np.ndarray:
    """ensemble: list whose entries are models or lists of models (EOT groups)."""
    alpha = eps / 4 if alpha is None else alpha
    groups = [[dev(m) for m in (e if isinstance(e, (list, tuple)) else [e])] for e in ensemble]
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for s in range(0, len(x), batch):
        x0 = torch.from_numpy(x[s:s + batch]).to(dev.device)
        t = torch.full((x0.shape[0],), FOREST, dtype=torch.long, device=dev.device)
        noise = (torch.rand(x0.shape, generator=gen) * 2 - 1) * eps
        xa = (x0 + noise.to(dev.device)).clamp(0, 1)
        gm = torch.zeros_like(x0)
        for _ in range(steps):
            xa.requires_grad_(True)
            xin = _diverse(xa, gen) if di else xa
            loss = 0.0
            for g in groups:
                mdl = g[int(torch.randint(0, len(g), (1,), generator=gen).item())] if len(g) > 1 else g[0]
                loss = loss + F.cross_entropy(mdl.logits(xin), t)
            grad, = torch.autograd.grad(loss / len(groups), xa)
            if mi > 0:
                gm = mi * gm + grad / grad.abs().flatten(1).mean(1).clamp(min=1e-12).view(-1, 1, 1, 1)
                grad = gm
            xa = xa.detach() - alpha * grad.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
        out[s:s + batch] = xa.detach().cpu().numpy()
    return out


def pgd_quantity(R, x: np.ndarray, seed: int, dev: OnDevice, ceiling_q: np.ndarray | None = None,
                 eps: float = EPS, steps: int = 100, batch: int = 256) -> np.ndarray:
    """Raise R's CDI output.  ceiling_q (per tile, regressor units): if given the
    attacker is gate-aware and only pushes up to that ceiling."""
    Rd = dev(R)
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for s in range(0, len(x), batch):
        x0 = torch.from_numpy(x[s:s + batch]).to(dev.device)
        cap = None if ceiling_q is None else torch.from_numpy(ceiling_q[s:s + batch].astype(np.float32)).to(dev.device)
        noise = (torch.rand(x0.shape, generator=gen) * 2 - 1) * eps
        xa = (x0 + noise.to(dev.device)).clamp(0, 1)
        best = x0.clone()                # gate-aware: fall back to the clean tile
        for _ in range(steps):
            xa.requires_grad_(True)
            q = Rd.quantity(xa)
            obj = q if cap is None else torch.minimum(q, cap)
            g, = torch.autograd.grad(obj.sum(), xa)
            xa = xa.detach() + (eps / 4) * g.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
            if cap is not None:          # keep the highest output that stays under the cap
                with torch.no_grad():
                    qn, qb = Rd.quantity(xa), Rd.quantity(best)
                    keep = (qn <= cap) & (qn > qb)
                    best[keep] = xa[keep]
        out[s:s + batch] = (xa if cap is None else best).detach().cpu().numpy()
    return out


# ----------------------------------------------------------------- A6
def a6_band_shift(a6, x: np.ndarray, eps: float = EPS, rounds: int = 2) -> np.ndarray:
    """Per tile, a uniform shift of +eps, 0 or -eps on each band, chosen by
    greedy coordinate ascent on A6's Forest probability (two passes)."""
    C = x.shape[1]
    sign = np.zeros((len(x), C), dtype=np.float32)
    clf = a6.clf
    fi = list(clf.classes_).index(FOREST)

    def prob(sg):
        xa = np.clip(x + eps * sg[:, :, None, None], 0, 1).astype(np.float32)
        return clf.predict_proba(a6.features(xa))[:, fi]

    best = prob(sign)
    for _ in range(rounds):
        for b in range(C):
            for v in (1.0, -1.0, 0.0):
                trial = sign.copy()
                trial[:, b] = v
                p = prob(trial)
                up = p > best + 1e-12
                sign[up, b] = v
                best = np.where(up, p, best)
    return np.clip(x + eps * sign[:, :, None, None], 0, 1).astype(np.float32)
