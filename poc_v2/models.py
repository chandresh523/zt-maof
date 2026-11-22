"""
models.py -- committee agents for PoC v2.

Every CNN agent is an nn.Module that contains its own input transform, so an
attacker who differentiates through an agent differentiates through that
agent's preprocessing as well.  All agents always receive the SAME tile; the
transform is part of the verifier, as it would be in a deployed oracle.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from config import (A6_MAX_DEPTH, A6_TREES, BATCH, EPOCHS, EVAL_BATCH, LR,
                    NUM_CLASSES)

torch.set_num_threads(max(1, torch.get_num_threads()))


# --------------------------------------------------------------------------
# Differentiable input transforms
# --------------------------------------------------------------------------
class Identity(nn.Module):
    def forward(self, x):
        return x


class HFlip(nn.Module):
    def forward(self, x):
        return torch.flip(x, dims=[-1])


class Blur3x3(nn.Module):
    def __init__(self, channels: int):
        super().__init__()
        self.channels = channels
        self.register_buffer("k", torch.full((channels, 1, 3, 3), 1.0 / 9.0))

    def forward(self, x):
        return F.conv2d(F.pad(x, (1, 1, 1, 1), mode="replicate"), self.k, groups=self.channels)


class GainJitter(nn.Module):
    """Fixed per-band gain in [0.95, 1.05]: a different radiometric convention."""

    def __init__(self, channels: int, seed: int):
        super().__init__()
        g = np.random.default_rng(seed).uniform(0.95, 1.05, size=channels).astype(np.float32)
        self.register_buffer("g", torch.from_numpy(g).view(1, channels, 1, 1))

    def forward(self, x):
        return torch.clamp(x * self.g, 0.0, 1.0)


def make_transform(name: str, channels: int, seed: int) -> nn.Module:
    return {"identity": lambda: Identity(), "hflip": lambda: HFlip(),
            "blur3x3": lambda: Blur3x3(channels),
            "gain_jitter": lambda: GainJitter(channels, seed)}[name]()


# --------------------------------------------------------------------------
# Small CNN (same family as src/simulation/model.py, any number of bands)
# --------------------------------------------------------------------------
class SmallCNN(nn.Module):
    def __init__(self, in_ch: int, base: int, layers: int, act: str, regression: bool = False):
        super().__init__()
        A = nn.ReLU if act == "relu" else nn.GELU
        chans = [in_ch, base, base * 2] + ([base * 4] if layers == 3 else [])
        blocks = []
        for i in range(layers):
            blocks += [nn.Conv2d(chans[i], chans[i + 1], 3, padding=1), nn.BatchNorm2d(chans[i + 1]), A(), nn.MaxPool2d(2)]
        self.features = nn.Sequential(*blocks)
        flat = chans[-1] * (64 // 2 ** layers) ** 2
        self.classifier = nn.Sequential(nn.Linear(flat, 64), A(), nn.Linear(64, NUM_CLASSES))
        self.regression = regression
        if regression:
            self.regressor = nn.Sequential(nn.Linear(flat, 32), A(), nn.Linear(32, 1), nn.Sigmoid())

    def forward(self, x):
        h = self.features(x).flatten(1)
        logits = self.classifier(h)
        if self.regression:
            return logits, self.regressor(h).squeeze(-1)
        return logits


class Agent(nn.Module):
    """transform -> CNN.  forward() returns logits (classification agents)."""

    def __init__(self, recipe: dict, in_ch: int, seed: int, regression: bool = False):
        super().__init__()
        torch.manual_seed(seed)
        self.name = recipe["name"]
        self.recipe = dict(recipe)
        self.transform = make_transform(recipe["transform"], in_ch, seed)
        self.net = SmallCNN(in_ch, recipe["base"], recipe["layers"], recipe["act"], regression)
        self.regression = regression

    def forward(self, x):
        return self.net(self.transform(x))

    def logits(self, x):
        out = self.forward(x)
        return out[0] if self.regression else out

    def quantity(self, x):
        assert self.regression
        return self.forward(x)[1]

    @property
    def describe(self) -> str:
        r = self.recipe
        s = f"ch{r['base']}_L{r['layers']}_{r['act']}+{r['transform']}"
        if "backbone" in r:
            s += f" (fine-tuned from {r['backbone']}, {r['regime']})"
        return s


def train_agent(agent: Agent, x: np.ndarray, y: np.ndarray, seed: int,
                q: np.ndarray | None = None, epochs: int = EPOCHS) -> list[float]:
    """Adam, cross-entropy (+0.5 * MSE on the quantity head if present)."""
    gen = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(agent.parameters(), lr=LR)
    X = torch.from_numpy(x)
    Y = torch.from_numpy(y)
    Q = torch.from_numpy(q.astype(np.float32)) if q is not None else None
    n = X.shape[0]
    losses = []
    agent.train()
    for _ in range(epochs):
        perm = torch.randperm(n, generator=gen)
        tot = 0.0
        for s in range(0, n, BATCH):
            idx = perm[s:s + BATCH]
            opt.zero_grad()
            out = agent(X[idx])
            if agent.regression:
                logits, qhat = out
                loss = F.cross_entropy(logits, Y[idx]) + (0.5 * F.mse_loss(qhat, Q[idx]) if Q is not None else 0.0)
            else:
                loss = F.cross_entropy(out, Y[idx])
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
        losses.append(tot / n)
    agent.eval()
    return losses


def clone_from_public(public: "Agent", spec: dict, in_ch: int, seed: int) -> "Agent":
    """A verifier fine-tuned from the public model P: same architecture, P's
    feature weights, a freshly initialized head, its own input transform."""
    recipe = dict(public.recipe)
    recipe.update(name=spec["name"], transform=spec["transform"], seed=spec["seed"],
                  regime=spec["regime"], backbone=public.name)
    agent = Agent(recipe, in_ch, seed)
    agent.net.features.load_state_dict(public.net.features.state_dict())
    return agent


def _blocks(features: nn.Sequential) -> list[nn.Sequential]:
    # conv, BN, activation, max-pool per block (see SmallCNN)
    return [features[i:i + 4] for i in range(0, len(features), 4)]


def train_finetune(agent: "Agent", x: np.ndarray, y: np.ndarray, seed: int, regime: str,
                   epochs: int, lr: float) -> list[float]:
    """head: features frozen; partial: last conv block + head; full: all layers.
    Frozen blocks stay in eval mode so their BatchNorm statistics remain P's."""
    blocks = _blocks(agent.net.features)
    if regime == "full":
        trainable, frozen = list(agent.parameters()), []
    elif regime == "partial":
        trainable = list(blocks[-1].parameters()) + list(agent.net.classifier.parameters())
        frozen = blocks[:-1]
    elif regime == "head":
        trainable, frozen = list(agent.net.classifier.parameters()), blocks
    else:
        raise ValueError(regime)
    for p in agent.parameters():
        p.requires_grad_(False)
    for p in trainable:
        p.requires_grad_(True)
    gen = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(trainable, lr=lr)
    X, Y = torch.from_numpy(x), torch.from_numpy(y)
    n = X.shape[0]
    losses = []
    for _ in range(epochs):
        agent.train()
        for b in frozen:
            b.eval()
        perm = torch.randperm(n, generator=gen)
        tot = 0.0
        for s in range(0, n, BATCH):
            idx = perm[s:s + BATCH]
            opt.zero_grad()
            loss = F.cross_entropy(agent(X[idx]), Y[idx])
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
        losses.append(tot / n)
    agent.eval()
    for p in agent.parameters():
        p.requires_grad_(True)
    return losses


@torch.no_grad()
def predict(agent, x: np.ndarray) -> np.ndarray:
    if isinstance(agent, SpectralRuleAgent):
        return agent.predict(x)
    agent.eval()
    out = []
    for s in range(0, x.shape[0], EVAL_BATCH):
        out.append(agent.logits(torch.from_numpy(x[s:s + EVAL_BATCH])).argmax(1).numpy())
    return np.concatenate(out)


@torch.no_grad()
def predict_quantity(agent: Agent, x: np.ndarray) -> np.ndarray:
    agent.eval()
    out = []
    for s in range(0, x.shape[0], EVAL_BATCH):
        out.append(agent.quantity(torch.from_numpy(x[s:s + EVAL_BATCH])).numpy())
    return np.concatenate(out)


# --------------------------------------------------------------------------
# A6: non-differentiable spectral-index rules (MS only)
# --------------------------------------------------------------------------
class SpectralRuleAgent:
    """Threshold rules over tile statistics of NDVI, NDWI, BSI and band means,
    learned as a random forest (an ensemble of axis-aligned threshold rules).
    No gradient path exists; attacks reach it only by transfer."""

    name = "A6"
    describe = "spectral-index threshold rules (random forest on NDVI/NDWI/BSI + band means)"

    def __init__(self, dataset, seed: int):
        from sklearn.ensemble import RandomForestClassifier
        self.ds = dataset
        self.clf = RandomForestClassifier(n_estimators=A6_TREES, max_depth=A6_MAX_DEPTH,
                                          random_state=seed, n_jobs=-1)

    def features(self, x: np.ndarray) -> np.ndarray:
        feats = []
        for s in range(0, x.shape[0], EVAL_BATCH):
            xb = x[s:s + EVAL_BATCH]
            idx = self.ds.indices(self.ds.dn_from_x(xb))
            f = [np.stack([v.reshape(len(xb), -1).mean(1), v.reshape(len(xb), -1).std(1)], 1)
                 for v in idx.values()]
            f.append(xb.reshape(len(xb), xb.shape[1], -1).mean(2))
            feats.append(np.concatenate(f, 1))
        return np.concatenate(feats).astype(np.float32)

    def fit(self, x: np.ndarray, y: np.ndarray):
        self.clf.fit(self.features(x), y)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.clf.predict(self.features(x)).astype(np.int64)


def balanced_accuracy(pred: np.ndarray, y: np.ndarray) -> float:
    recalls = [float((pred[y == c] == c).mean()) for c in np.unique(y)]
    return float(np.mean(recalls))
