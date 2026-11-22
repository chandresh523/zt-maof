"""
attack.py — "Green-spoofing" / "quantity-inflation" attack simulation.

Threat model (per council_gap_analysis.md, Adversarial ML researcher + ReFi
economist gaps): an attacker crafts an imperceptible Linf-bounded
perturbation to a satellite/aerial tile so that (a) a land-cover classifier
misreports the tile's class (e.g. "Forest"/"Pasture" -> a class an attacker
wants recognized, a classification-level green-spoof), and/or (b) a
continuous biomass/tCO2e regression head is biased upward without
necessarily changing the predicted class at all — the "quantity-inflation"
attack that four personas in the gap analysis flagged as entirely
unstudied in the literature (attacking regression heads, not just labels).

Primary path: `torchattacks.FGSM`, wrapped around a *single* "surrogate"
model the attacker is assumed to have (white-box access to one representative
verifier architecture — a realistic assumption per the gap analysis's point
that a real on-chain oracle's aggregation logic and, plausibly, at least one
verifier's architecture are public/inferable). The resulting adversarial
tiles are then transferred against the full heterogeneous agent committee in
consensus.py — this transfer step is exactly the "correlated failure via
transferability" mechanism the gap analysis identifies as the core unmodeled
risk.

Fallback path: if `torchattacks` is unavailable at import time, FGSM is
implemented manually inline (the textbook 3-line formula), so this module
still runs standalone with only torch (no torchattacks) as a dependency.

Quantity-inflation variant: a second FGSM attack targets the regression
head's output directly (gradient ascent on the predicted quantity), on a
model instantiated `with_regression_head=True`.
"""

from __future__ import annotations

import logging
import sys

import numpy as np

logger = logging.getLogger("simulation.attack")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

try:
    import torch
    import torch.nn as nn

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

TORCHATTACKS_AVAILABLE = False
if TORCH_AVAILABLE:
    try:
        import torchattacks  # noqa: F401

        TORCHATTACKS_AVAILABLE = True
    except ImportError:
        TORCHATTACKS_AVAILABLE = False
        logger.warning("torchattacks not importable — using manual FGSM fallback implementation.")


def _manual_fgsm_classification(model, images: "torch.Tensor", labels: "torch.Tensor", eps: float) -> "torch.Tensor":
    """Manual FGSM (the textbook 3-line formula), used only if torchattacks
    is unavailable. x_adv = clip(x + eps * sign(grad_x CE(model(x), y)))."""
    model.eval()
    images = images.clone().detach().requires_grad_(True)
    ce = nn.CrossEntropyLoss()
    logits = model(images)
    if isinstance(logits, tuple):
        logits = logits[0]
    loss = ce(logits, labels)
    grad = torch.autograd.grad(loss, images)[0]
    x_adv = images + eps * grad.sign()
    x_adv = torch.clamp(x_adv, 0.0, 1.0).detach()
    return x_adv


def generate_green_spoofing_attack(
    surrogate_model,
    images: np.ndarray,
    labels: np.ndarray,
    eps: float = 8 / 255,
) -> np.ndarray:
    """Classification-flip "green-spoofing" attack: perturb tiles so the
    surrogate (and hopefully, via transfer, the wider committee) misreports
    land-cover class.

    Returns adversarial images as a numpy array, same shape/dtype as input.
    """
    if not TORCH_AVAILABLE:
        raise RuntimeError(
            "torch is unavailable; classification FGSM attack requires torch. "
            "Use the numpy fallback pipeline in run_simulation.py instead."
        )

    x = torch.from_numpy(images).float()
    y = torch.from_numpy(labels).long()

    if TORCHATTACKS_AVAILABLE:
        logger.info("Using torchattacks.FGSM (eps=%.4f) for green-spoofing attack.", eps)
        attack = torchattacks.FGSM(surrogate_model, eps=eps)
        # torchattacks wraps models that return a single logits tensor;
        # our regression-head models return tuples, so guard with a thin
        # wrapper when needed.
        if getattr(surrogate_model, "with_regression_head", False):
            wrapped = _LogitsOnlyWrapper(surrogate_model)
            attack = torchattacks.FGSM(wrapped, eps=eps)
        x_adv = attack(x, y)
        return x_adv.detach().numpy()
    else:
        logger.info("Using manual FGSM fallback (eps=%.4f) for green-spoofing attack.", eps)
        x_adv = _manual_fgsm_classification(surrogate_model, x, y, eps)
        return x_adv.numpy()


class _LogitsOnlyWrapper(nn.Module if TORCH_AVAILABLE else object):
    """Adapts a (logits, quantity) model to a logits-only interface for
    torchattacks, which expects model(x) -> logits."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x):
        logits, _ = self.model(x)
        return logits


def generate_quantity_inflation_attack(
    surrogate_model,
    images: np.ndarray,
    eps: float = 8 / 255,
) -> np.ndarray:
    """Regression-targeted "quantity-inflation" attack: perturb tiles via
    gradient ASCENT on the predicted biomass/tCO2e proxy score, biasing the
    continuous output upward WITHOUT any classification-loss term at all.
    This targets the exact attack surface the gap analysis flags as
    unaddressed in the literature: continuous regression heads that set
    token quantity, distinct from the classification-label attack above.

    Requires `surrogate_model.with_regression_head == True`.
    """
    if not TORCH_AVAILABLE:
        raise RuntimeError("torch is unavailable; quantity-inflation attack requires torch.")
    assert getattr(surrogate_model, "with_regression_head", False), (
        "quantity-inflation attack requires a model instantiated with with_regression_head=True"
    )

    surrogate_model.eval()
    x = torch.from_numpy(images).float().clone().detach().requires_grad_(True)
    _, quantity = surrogate_model(x)
    # Maximize predicted quantity -> loss = -sum(quantity); FGSM ascent step.
    loss = -quantity.sum()
    grad = torch.autograd.grad(loss, x)[0]
    # Standard FGSM step in the *descent* direction of `loss` == ascent on quantity.
    x_adv = x - eps * grad.sign()
    x_adv = torch.clamp(x_adv, 0.0, 1.0).detach()
    logger.info(
        "Quantity-inflation attack (manual FGSM-ascent, eps=%.4f) applied to %d tiles.",
        eps, images.shape[0],
    )
    return x_adv.numpy()


if __name__ == "__main__":
    from model import make_agent_model, predict

    dummy_images = np.random.rand(4, 3, 64, 64).astype(np.float32)
    dummy_labels = np.array([0, 1, 2, 3], dtype=np.int64)
    surrogate = make_agent_model(seed=0, base_channels=8, n_conv_layers=2, activation="relu")

    adv = generate_green_spoofing_attack(surrogate, dummy_images, dummy_labels, eps=8 / 255)
    print("adv shape:", adv.shape, "max perturbation:", np.abs(adv - dummy_images).max())

    clean_preds = predict(surrogate, dummy_images)
    adv_preds = predict(surrogate, adv)
    print("clean preds:", clean_preds, "adv preds:", adv_preds)
