"""
attacks_v4.py -- attacks for PoC v4.

* pgd(): targeted-to-Forest L_inf PGD as in v3 (random start, step eps/4, cross-entropy), but the
  input gradient is accumulated model by model so a seven-model ensemble fits in 8 GB.  An entry
  that is a tuple is an EOT group: one member is drawn at every step.  Optional momentum and input
  diversity (MI-DI) for transfer attacks.  Works for any number of input bands (radar too).
* pgd_joint(): spoof-then-inflate.  Pushes the ensemble to Forest and the regressor R up to a cap
  (the Forest band ceiling), each gradient normalised per tile before they are combined.
* cmaes_band_shift(): score-based search on a stolen A6 forest.  Per tile, CMA-ES over a uniform
  per-band shift s in [-eps, eps]^13 (s = eps * tanh(u)), maximising the forest's Forest
  probability, with restarts.  Batched over tiles and restarts.
* grad_check(), pick_device(): the MPS/CPU gradient check (scale-normalised; replaces v3's).
* random_sign(), perturbation_stats(); pgd_quantity, a6_band_shift, OnDevice from v3.
* HybridDevice (amendment 3): ViT-B input gradients on the CPU, every other model on the Apple GPU,
  the two sides of each PGD step at the same time.  Same attacks, same random draws.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F

import copy
from concurrent.futures import ThreadPoolExecutor

from attacks_v3 import OnDevice, _diverse, _grad, a6_band_shift, pgd_quantity  # noqa: F401
from config import FOREST, NUM_CLASSES


def grad_check(models, xb: torch.Tensor, device: str = "mps") -> dict:
    """MPS vs CPU input gradients per model.  Both gradients are divided by the CPU gradient's largest
    entry and compared in float64, so tiny or huge gradient scales cannot fake a mismatch (the v3
    check, cosine on raw float32 values, fails on networks whose input gradients are ~1e-6)."""
    t = torch.full((xb.shape[0],), FOREST, dtype=torch.long)
    per = {}
    for m in models:
        gc = _grad(m, xb, t).flatten().double()
        md = copy.deepcopy(m).to(device).eval()
        gm = _grad(md, xb.to(device), t.to(device)).cpu().flatten().double()
        del md
        s = gc.abs().max().clamp(min=1e-300)
        gc, gm = gc / s, gm / s
        cos = float(torch.dot(gc, gm) / (gc.norm() * gm.norm()).clamp(min=1e-300))
        big = gc.abs() > 1e-3
        sign = float((torch.sign(gc[big]) == torch.sign(gm[big])).double().mean())
        per[getattr(m, "name", type(m).__name__)] = (cos, sign)
    wc = min(v[0] for v in per.values())
    ws = min(v[1] for v in per.values())
    return {"per_model": per, "cosine": wc, "sign_agreement": ws, "ok": wc >= 0.99 and ws >= 0.97}


def pick_device(models, x_probe: np.ndarray, want: str = "auto", log=print) -> str:
    """want='mps' or 'cuda' aborts if that device fails the check, so devices never mix within a seed;
    'auto' tries CUDA, then MPS, then falls back to CPU."""
    if want == "cpu":
        return "cpu"
    if want == "cuda" or (want == "auto" and torch.cuda.is_available()):
        cand = "cuda"
        have = torch.cuda.is_available()
        if have:
            torch.backends.cuda.matmul.allow_tf32 = False          # full fp32, comparable with CPU
            torch.backends.cudnn.allow_tf32 = False
    else:
        cand = "mps"
        have = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    if not have:
        if want in ("mps", "cuda"):
            raise RuntimeError(f"{want} requested but not available")
        return "cpu"
    try:
        r = grad_check(models, torch.from_numpy(x_probe[:16]).float(), cand)
    except Exception as e:
        if want in ("mps", "cuda"):
            raise
        log(f"{cand} check failed ({type(e).__name__}: {e}); using CPU")
        return "cpu"
    log(f"{cand} vs CPU gradients: " + ", ".join(f"{k} cos {c:.4f} sign {g:.4f}" for k, (c, g) in r["per_model"].items()))
    if not r["ok"]:
        if want in ("mps", "cuda"):
            raise RuntimeError(f"{cand} gradients disagree with CPU: {r}")
        return "cpu"
    return cand


def empty_cache(device: str):
    if device == "mps":
        torch.mps.empty_cache()
    elif device == "cuda":
        torch.cuda.empty_cache()


def random_sign(x: np.ndarray, seed: int, eps: float) -> np.ndarray:
    s = np.random.default_rng(seed).choice(np.array([-1.0, 1.0], dtype=np.float32), size=x.shape)
    return np.clip(x + eps * s, 0, 1).astype(np.float32)


def perturbation_stats(x: np.ndarray, xa: np.ndarray) -> list[float]:
    d = (xa - x).reshape(len(x), -1)
    return [float(np.abs(d).max()) if d.size else 0.0, float(np.sqrt((d ** 2).sum(1)).mean()) if d.size else 0.0]


def _groups(ensemble, dev):
    return [[dev(m) for m in (e if isinstance(e, (list, tuple)) else [e])] for e in ensemble]


# ----------------------------------------------------------------- amendment 3: hybrid placement
class HybridDevice(OnDevice):
    """Crafting: ViT-B input gradients on the CPU (about 7x faster there than on the Apple GPU, whose
    ViT backward pass is slow), every other model on `device`; within a PGD step the CPU side runs in a
    worker thread while the GPU side runs here.  Votes: votes_copy() is a `device` copy of every model,
    ViT-B included (its forward pass is faster on the GPU)."""

    CPU_ARCH = ("vit",)

    def __init__(self, device: str = "mps"):
        super().__init__(device)
        self.pool = ThreadPoolExecutor(max_workers=1)

    def on_cpu(self, m) -> bool:
        return getattr(m, "arch", None) in self.CPU_ARCH

    def __call__(self, m):
        return m.eval() if self.on_cpu(m) else super().__call__(m)

    def votes_copy(self, m):
        return super().__call__(m)


def _di_draw(gen):
    """The random draws of attacks_v3._diverse, in the same order, without applying them."""
    if torch.rand(1, generator=gen).item() >= 0.7:
        return None
    k = int(torch.randint(52, 64, (1,), generator=gen).item())
    pl = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
    pt = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
    return k, pl, pt


def _di_apply(x, p):
    if p is None:
        return x
    k, pl, pt = p
    xr = F.interpolate(x, size=(k, k), mode="bilinear", align_corners=False)
    return F.pad(xr, (pl, 64 - k - pl, pt, 64 - k - pt))


def _xent_grad(m, x, t, p):
    xi = x.detach().requires_grad_(True)
    g, = torch.autograd.grad(F.cross_entropy(m.logits(_di_apply(xi, p)), t), xi)
    return g


def _sum_grads(models, x, t, p):
    g = torch.zeros_like(x)
    for m in models:
        g += _xent_grad(m, x, t, p)
    return g


def _ens_grad(picks, xa, t, p, dev):
    """Sum of the per-model input gradients, one graph in memory at a time.  With a HybridDevice the
    CPU-side models run in the worker thread, at the same time as the GPU-side models."""
    hyb = isinstance(dev, HybridDevice)
    cpu_side = [m for m in picks if hyb and dev.on_cpu(m)]
    fut = dev.pool.submit(_sum_grads, cpu_side, xa.detach().cpu(), t.cpu(), p) if cpu_side else None
    grad = torch.zeros_like(xa)
    for m in picks:
        if not (hyb and dev.on_cpu(m)):
            grad += _xent_grad(m, xa, t, p)
    if fut is not None:
        grad += fut.result().to(xa.device)
    return grad


def pgd(ensemble, x: np.ndarray, seed: int, dev: OnDevice, eps: float, steps: int = 100,
        alpha: float | None = None, mi: float = 0.0, di: bool = False, batch: int = 64) -> np.ndarray:
    alpha = eps / 4 if alpha is None else alpha
    groups = _groups(ensemble, dev)
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for s in range(0, len(x), batch):
        x0 = torch.from_numpy(x[s:s + batch]).to(dev.device)
        t = torch.full((x0.shape[0],), FOREST, dtype=torch.long, device=dev.device)
        xa = (x0 + ((torch.rand(x0.shape, generator=gen) * 2 - 1) * eps).to(dev.device)).clamp(0, 1)
        gm = torch.zeros_like(x0)
        for _ in range(steps):
            p = _di_draw(gen) if di else None                   # v3's input-diversity draws, same order
            picks = [g[int(torch.randint(0, len(g), (1,), generator=gen).item())] if len(g) > 1 else g[0]
                     for g in groups]
            grad = _ens_grad(picks, xa, t, p, dev)
            if mi > 0:
                gm = mi * gm + grad / grad.abs().flatten(1).mean(1).clamp(min=1e-12).view(-1, 1, 1, 1)
                grad = gm
            xa = xa.detach() - alpha * grad.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
        out[s:s + batch] = xa.detach().cpu().numpy()
    empty_cache(dev.device)
    return out


def pgd_joint(ensemble, R, x: np.ndarray, cap_q: float, seed: int, dev: OnDevice, eps: float,
              steps: int = 100, batch: int = 64) -> np.ndarray:
    """Descend the ensemble's Forest cross-entropy and ascend min(R(x), cap_q) at once; the two
    gradients are L1-normalised per tile and summed with equal weight."""
    alpha = eps / 4
    groups = _groups(ensemble, dev)
    Rd = dev(R)
    gen = torch.Generator().manual_seed(seed)
    out = np.empty_like(x)
    for s in range(0, len(x), batch):
        x0 = torch.from_numpy(x[s:s + batch]).to(dev.device)
        t = torch.full((x0.shape[0],), FOREST, dtype=torch.long, device=dev.device)
        xa = (x0 + ((torch.rand(x0.shape, generator=gen) * 2 - 1) * eps).to(dev.device)).clamp(0, 1)
        for _ in range(steps):
            picks = [g[int(torch.randint(0, len(g), (1,), generator=gen).item())] if len(g) > 1 else g[0]
                     for g in groups]
            g_ce = _ens_grad(picks, xa, t, None, dev)
            xq = xa.detach().requires_grad_(True)
            g_q, = torch.autograd.grad(torch.clamp(Rd.quantity(xq), max=cap_q).sum(), xq)
            n1 = lambda g: g / g.abs().flatten(1).sum(1).clamp(min=1e-12).view(-1, 1, 1, 1)
            step = n1(g_ce) - n1(g_q)                            # descend CE, ascend quantity
            xa = xa.detach() - alpha * step.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
        out[s:s + batch] = xa.detach().cpu().numpy()
    return out


def cmaes_band_shift(a6, x: np.ndarray, eps: float, seed: int, restarts: int = 20, gens: int = 30,
                     chunk: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Returns (perturbed tiles, best Forest probability per tile).  Standard (mu/mu_w, lambda)
    CMA-ES (Hansen's tutorial constants), n = bands, lambda = 4 + floor(3 ln n)."""
    n = x.shape[1]
    lam = 4 + int(3 * np.log(n))
    mu = lam // 2
    w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1))
    w /= w.sum()
    mueff = 1.0 / (w ** 2).sum()
    cs = (mueff + 2) / (n + mueff + 5)
    ds_ = 1 + 2 * max(0.0, np.sqrt((mueff - 1) / (n + 1)) - 1) + cs
    cc = (4 + mueff / n) / (n + 4 + 2 * mueff / n)
    c1 = 2 / ((n + 1.3) ** 2 + mueff)
    cmu = min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((n + 2) ** 2 + mueff))
    chin = np.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    fi = list(a6.clf.classes_).index(FOREST)
    rng = np.random.default_rng(seed)
    best_s = np.zeros((len(x), n), dtype=np.float32)
    best_f = np.full(len(x), -1.0)

    def fitness(xc, U):                                   # xc (T,n,64,64), U (T,B,n) -> (T,B)
        T_, B_ = U.shape[:2]
        S = (eps * np.tanh(U)).astype(np.float32)
        xs = np.clip(xc[:, None] + S[..., None, None], 0, 1).reshape(T_ * B_, n, *xc.shape[2:])
        p = a6.clf.predict_proba(a6.features(xs))[:, fi]
        return p.reshape(T_, B_), S

    for c0 in range(0, len(x), chunk):
        xc = x[c0:c0 + chunk]
        T_ = len(xc)
        R_ = restarts
        m = np.concatenate([np.zeros((T_, 1, n)), rng.uniform(-1.5, 1.5, size=(T_, R_ - 1, n))], 1)
        sig = np.full((T_, R_), 0.5)
        C = np.tile(np.eye(n), (T_, R_, 1, 1))
        ps, pc = np.zeros((T_, R_, n)), np.zeros((T_, R_, n))
        Bm, Dv = np.tile(np.eye(n), (T_, R_, 1, 1)), np.ones((T_, R_, n))
        f0, S0 = fitness(xc, m)
        for t in range(T_):
            j = int(f0[t].argmax())
            if f0[t, j] > best_f[c0 + t]:
                best_f[c0 + t], best_s[c0 + t] = f0[t, j], S0[t, j]
        for g in range(gens):
            z = rng.standard_normal((T_, R_, lam, n))
            y = np.einsum("trij,trkj->trki", Bm * Dv[:, :, None, :], z)        # B D z
            u = m[:, :, None, :] + sig[:, :, None, None] * y
            f, S = fitness(xc, u.reshape(T_, R_ * lam, n))
            f, S = f.reshape(T_, R_, lam), S.reshape(T_, R_, lam, n)
            for t in range(T_):
                r, k = np.unravel_index(int(f[t].argmax()), f[t].shape)
                if f[t, r, k] > best_f[c0 + t]:
                    best_f[c0 + t], best_s[c0 + t] = f[t, r, k], S[t, r, k]
            order = np.argsort(-f, axis=2)[..., :mu]                          # maximise
            ysel = np.take_along_axis(y, order[..., None], axis=2)            # (T,R,mu,n)
            yw = (w[None, None, :, None] * ysel).sum(2)
            m = m + sig[..., None] * yw
            Cinvh = np.einsum("trij,trj,trkj->trik", Bm, 1.0 / Dv, Bm)
            ps = (1 - cs) * ps + np.sqrt(cs * (2 - cs) * mueff) * np.einsum("trij,trj->tri", Cinvh, yw)
            nps = np.linalg.norm(ps, axis=-1)
            hs = (nps / np.sqrt(1 - (1 - cs) ** (2 * (g + 1))) < (1.4 + 2 / (n + 1)) * chin).astype(float)
            pc = (1 - cc) * pc + hs[..., None] * np.sqrt(cc * (2 - cc) * mueff) * yw
            rank_mu = np.einsum("k,trki,trkj->trij", w, ysel, ysel)
            C = ((1 - c1 - cmu) * C + c1 * (np.einsum("tri,trj->trij", pc, pc)
                 + ((1 - hs) * cc * (2 - cc))[..., None, None] * C) + cmu * rank_mu)
            sig = sig * np.exp((cs / ds_) * (nps / chin - 1))
            sig = np.clip(sig, 1e-3, 3.0)
            C = (C + np.swapaxes(C, -1, -2)) / 2
            ev, Bm = np.linalg.eigh(C)
            Dv = np.sqrt(np.clip(ev, 1e-12, None))
    xa = np.clip(x + best_s[:, :, None, None], 0, 1).astype(np.float32)
    return xa, best_f
