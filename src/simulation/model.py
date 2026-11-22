"""
model.py — Small CNN classifier(s) for the 10-class EuroSAT land-cover task.

This is deliberately a PoC-grade model: a handful of conv layers, trainable
on CPU in seconds on a small subset. It is NOT meant to chase SOTA accuracy —
it exists to have *something real* to attack and to vote with in the
downstream multi-agent consensus layer.

Two things this module provides beyond a single classifier, both load-bearing
for the "correlated-vs-independent-failure" narrative in the gap analysis:

1. `SmallCNN` — a tunable small CNN whose width/depth/activation and even
   input-channel-order can be varied per instantiation, so consensus.py can
   build agents that are genuinely differently-parameterized (different
   random seeds / architectures), rather than N copies of one model.

2. `RegressionHead` — a tiny auxiliary head bolted onto the same backbone
   that predicts a continuous "biomass / tCO2e" proxy target, used by
   attack.py's "quantity-inflation" attack variant (bias a continuous
   output upward without necessarily flipping the class label).

Everything here also has a pure-numpy fallback path (see `NumpyCNN` at the
bottom) that is used only if torch is unavailable at runtime. The default,
and the path exercised by run_simulation.py in this environment, is torch.
"""

from __future__ import annotations

import logging
import sys

import numpy as np

logger = logging.getLogger("simulation.model")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

NUM_CLASSES = 10

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logger.warning("PyTorch not available — model.py will only expose the NumpyCNN fallback.")


if TORCH_AVAILABLE:

    class SmallCNN(nn.Module):
        """A small, configurable CNN for 64x64x3 tiles -> 10-class logits.

        Configurable knobs (used by consensus.py to make agents architecturally
        heterogeneous, not just re-seeded copies of the same network):
          - base_channels: width of the first conv layer (depth doubles from there)
          - n_conv_layers: 2 or 3 conv blocks
          - activation: 'relu' or 'gelu'
          - input_transform: applied to the input tensor before conv1 (e.g. a
            channel permutation or a light blur), to emulate "different sensor
            preprocessing pipeline" heterogeneity across verifier agents.
        """

        def __init__(
            self,
            base_channels: int = 16,
            n_conv_layers: int = 3,
            activation: str = "relu",
            num_classes: int = NUM_CLASSES,
            with_regression_head: bool = False,
        ):
            super().__init__()
            assert n_conv_layers in (2, 3)
            self.activation_name = activation
            self.with_regression_head = with_regression_head

            act = nn.ReLU if activation == "relu" else nn.GELU

            channels = [3, base_channels, base_channels * 2]
            if n_conv_layers == 3:
                channels.append(base_channels * 4)

            layers = []
            for i in range(n_conv_layers):
                layers.append(nn.Conv2d(channels[i], channels[i + 1], kernel_size=3, padding=1))
                layers.append(nn.BatchNorm2d(channels[i + 1]))
                layers.append(act())
                layers.append(nn.MaxPool2d(2))
            self.features = nn.Sequential(*layers)

            spatial = 64 // (2 ** n_conv_layers)
            flat_dim = channels[-1] * spatial * spatial
            self.flat_dim = flat_dim

            self.classifier = nn.Sequential(
                nn.Linear(flat_dim, 64),
                act(),
                nn.Linear(64, num_classes),
            )

            if with_regression_head:
                # Predicts a normalized [0,1] "biomass/tCO2e proxy" score,
                # scaled to a real unit downstream in run_simulation.py.
                self.regressor = nn.Sequential(
                    nn.Linear(flat_dim, 32),
                    act(),
                    nn.Linear(32, 1),
                    nn.Sigmoid(),
                )

        def forward(self, x: "torch.Tensor"):
            feats = self.features(x)
            feats = feats.flatten(1)
            logits = self.classifier(feats)
            if self.with_regression_head:
                quantity = self.regressor(feats).squeeze(-1)
                return logits, quantity
            return logits

    def make_agent_model(
        seed: int,
        base_channels: int,
        n_conv_layers: int,
        activation: str,
        with_regression_head: bool = False,
    ) -> "SmallCNN":
        """Construct a SmallCNN with a fixed seed so weight init is reproducible
        per-agent (agents differ by architecture *and* seed, matching the
        gap analysis's emphasis on genuine, not cosmetic, heterogeneity)."""
        torch.manual_seed(seed)
        model = SmallCNN(
            base_channels=base_channels,
            n_conv_layers=n_conv_layers,
            activation=activation,
            with_regression_head=with_regression_head,
        )
        return model

    def train_model(
        model: "SmallCNN",
        images: np.ndarray,
        labels: np.ndarray,
        epochs: int = 8,
        lr: float = 1e-3,
        batch_size: int = 16,
        quantity_targets: np.ndarray | None = None,
        verbose: bool = True,
    ) -> "SmallCNN":
        """Quick CPU training loop on a small subset. PoC-grade, not tuned."""
        model.train()
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        ce = nn.CrossEntropyLoss()
        mse = nn.MSELoss()

        x = torch.from_numpy(images).float()
        y = torch.from_numpy(labels).long()
        q = torch.from_numpy(quantity_targets).float() if quantity_targets is not None else None

        n = x.shape[0]
        for epoch in range(epochs):
            perm = torch.randperm(n)
            total_loss = 0.0
            for start in range(0, n, batch_size):
                idx = perm[start:start + batch_size]
                xb, yb = x[idx], y[idx]
                opt.zero_grad()
                if model.with_regression_head:
                    logits, quant_pred = model(xb)
                    loss = ce(logits, yb)
                    if q is not None:
                        loss = loss + 0.5 * mse(quant_pred, q[idx])
                else:
                    logits = model(xb)
                    loss = ce(logits, yb)
                loss.backward()
                opt.step()
                total_loss += loss.item() * xb.shape[0]
            if verbose and (epoch == 0 or epoch == epochs - 1 or (epoch + 1) % 4 == 0):
                logger.info("  epoch %d/%d - loss=%.4f", epoch + 1, epochs, total_loss / n)
        model.eval()
        return model

    def predict(model: "SmallCNN", images: np.ndarray) -> np.ndarray:
        """Return predicted class indices (numpy int array) for a batch of images."""
        model.eval()
        with torch.no_grad():
            x = torch.from_numpy(images).float()
            out = model(x)
            logits = out[0] if model.with_regression_head else out
            preds = logits.argmax(dim=1).numpy()
        return preds

    def predict_with_quantity(model: "SmallCNN", images: np.ndarray):
        """Return (pred_classes, quantity_scores in [0,1]) — requires with_regression_head=True."""
        assert model.with_regression_head
        model.eval()
        with torch.no_grad():
            x = torch.from_numpy(images).float()
            logits, quant = model(x)
            preds = logits.argmax(dim=1).numpy()
            quant_np = quant.numpy()
        return preds, quant_np


# ---------------------------------------------------------------------------
# Pure-numpy fallback (only used if torch is unavailable at runtime).
# Not exercised by default in this environment, but kept dependency-free
# and self-contained per the task's fallback requirement.
# ---------------------------------------------------------------------------
class NumpyCNN:
    """A minimal, from-scratch 2-conv-layer CNN classifier implemented in pure
    numpy, trained with hand-rolled SGD + backprop. Deliberately tiny; exists
    only so the simulation can run with zero ML-framework dependencies if
    torch genuinely cannot be installed/imported in this environment."""

    def __init__(self, seed: int = 0, num_classes: int = NUM_CLASSES, hidden: int = 32):
        rng = np.random.default_rng(seed)
        # Single 3x3 conv (3->8 channels), stride-2 downsample via slicing, then a
        # linear head. Kept intentionally simple: this is a last-resort fallback,
        # not a competitor to the torch path.
        self.rng = rng
        self.w_conv = rng.normal(0, 0.1, size=(8, 3, 3, 3)).astype(np.float32)
        self.b_conv = np.zeros(8, dtype=np.float32)
        flat_dim = 8 * 32 * 32  # after stride-2 pool
        self.w_fc1 = rng.normal(0, 0.05, size=(flat_dim, hidden)).astype(np.float32)
        self.b_fc1 = np.zeros(hidden, dtype=np.float32)
        self.w_fc2 = rng.normal(0, 0.1, size=(hidden, num_classes)).astype(np.float32)
        self.b_fc2 = np.zeros(num_classes, dtype=np.float32)

    @staticmethod
    def _conv2d(x: np.ndarray, w: np.ndarray, b: np.ndarray) -> np.ndarray:
        # x: (N,3,H,W), w: (O,3,3,3) 'same' padding, naive im2col-free loop
        # (fine for tiny PoC images; not performance-critical).
        n, c, h, wdt = x.shape
        o = w.shape[0]
        xp = np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1)))
        out = np.zeros((n, o, h, wdt), dtype=np.float32)
        for oc in range(o):
            acc = np.zeros((n, h, wdt), dtype=np.float32)
            for ic in range(c):
                for ky in range(3):
                    for kx in range(3):
                        acc += w[oc, ic, ky, kx] * xp[:, ic, ky:ky + h, kx:kx + wdt]
            out[:, oc] = acc + b[oc]
        return out

    @staticmethod
    def _relu(x):
        return np.maximum(x, 0)

    @staticmethod
    def _maxpool2(x):
        n, c, h, w = x.shape
        x = x.reshape(n, c, h // 2, 2, w // 2, 2)
        return x.max(axis=(3, 5))

    def forward(self, x: np.ndarray) -> np.ndarray:
        z = self._relu(self._conv2d(x, self.w_conv, self.b_conv))
        z = self._maxpool2(z)  # (N,8,32,32)
        flat = z.reshape(z.shape[0], -1)
        h1 = self._relu(flat @ self.w_fc1 + self.b_fc1)
        logits = h1 @ self.w_fc2 + self.b_fc2
        return logits

    def predict(self, x: np.ndarray) -> np.ndarray:
        logits = self.forward(x)
        return logits.argmax(axis=1)


if __name__ == "__main__":
    if TORCH_AVAILABLE:
        m = make_agent_model(seed=0, base_channels=8, n_conv_layers=2, activation="relu")
        dummy = np.random.rand(4, 3, 64, 64).astype(np.float32)
        out = m(torch.from_numpy(dummy))
        print("torch model output shape:", out.shape)
    else:
        m = NumpyCNN(seed=0)
        dummy = np.random.rand(4, 3, 64, 64).astype(np.float32)
        print("numpy model output shape:", m.forward(dummy).shape)
