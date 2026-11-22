"""
models_v4.py -- the seven verifiers of the reference design, built for real (PoC v4).

A1 ResNet-50, A2 DenseNet-121, A3 EfficientNet-B0 (ImageNet-1k checkpoints) and A4 ViT-B/16
(ImageNet-21k, run at 64 x 64 = 16 patches) are fine-tuned from public checkpoints.  A1t-A3t are
the same architectures from random init (from-scratch twins).  A5 MobileNetV3-Small and A7, a radar
CNN on Sentinel-1 VV/VH, start from random init.  A6 is the spectral-index forest of v3
(models.SpectralRuleAgent); A6d is a differentiable distillation of it, which is what an attacker
who stole the forest can differentiate through.

Every network takes [0, 1]-scaled input and normalises inside: (x - 0.5) / 0.25.  For 13-band
input the first convolution / patch embedding of a pretrained model is widened: RGB filters go to
B04/B03/B02, every other band gets the mean RGB filter, and all are scaled by 3/13.
"""
from __future__ import annotations

import math
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from config import NUM_CLASSES
from config_v4 import LR_BACKBONE, LR_NEW, VIT, WEIGHT_DECAY


# ------------------------------------------------------------------ builders
def _widen(conv: nn.Conv2d, band_idx: dict | None, in_ch: int, pretrained: bool) -> nn.Conv2d:
    new = nn.Conv2d(in_ch, conv.out_channels, conv.kernel_size, conv.stride, conv.padding,
                    conv.dilation, conv.groups, conv.bias is not None, padding_mode=conv.padding_mode)
    if pretrained:
        w = conv.weight.data                                   # (out, 3, k, k), RGB order
        W = w.mean(1, keepdim=True).repeat(1, in_ch, 1, 1).clone()
        W[:, band_idx["B04"]], W[:, band_idx["B03"]], W[:, band_idx["B02"]] = w[:, 0], w[:, 1], w[:, 2]
        new.weight.data.copy_(W * (3.0 / in_ch))
        if conv.bias is not None:
            new.bias.data.copy_(conv.bias.data)
    return new


class SarCNN(nn.Module):
    def __init__(self, in_ch: int = 2, width: int = 32):
        super().__init__()
        layers, c = [], in_ch
        for w in (width, width * 2, width * 4, width * 8):
            layers += [nn.Conv2d(c, w, 3, padding=1, bias=False), nn.BatchNorm2d(w), nn.ReLU(),
                       nn.Conv2d(w, w, 3, padding=1, bias=False), nn.BatchNorm2d(w), nn.ReLU(), nn.MaxPool2d(2)]
            c = w
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.2), nn.Linear(c, NUM_CLASSES))

    def forward(self, x):
        return self.head(self.features(x))


def build_core(arch: str, init: str, band_idx: dict | None, vit: str = "base", load_weights: bool = True):
    """-> (core module, names of parameter prefixes that count as new layers).  load_weights=False
    builds the same network without reading the public checkpoint (state is loaded afterwards)."""
    import torchvision.models as tvm
    pre = init == "public" and load_weights
    if arch == "resnet50":
        m = tvm.resnet50(weights=tvm.ResNet50_Weights.IMAGENET1K_V2 if pre else None)
        m.conv1 = _widen(m.conv1, band_idx, 13, pre)
        m.fc = nn.Linear(m.fc.in_features, NUM_CLASSES)
        new = ("conv1.", "fc.")
    elif arch == "densenet121":
        m = tvm.densenet121(weights=tvm.DenseNet121_Weights.IMAGENET1K_V1 if pre else None)
        m.features.conv0 = _widen(m.features.conv0, band_idx, 13, pre)
        m.classifier = nn.Linear(m.classifier.in_features, NUM_CLASSES)
        new = ("features.conv0.", "classifier.")
    elif arch == "efficientnet_b0":
        m = tvm.efficientnet_b0(weights=tvm.EfficientNet_B0_Weights.IMAGENET1K_V1 if pre else None)
        m.features[0][0] = _widen(m.features[0][0], band_idx, 13, pre)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, NUM_CLASSES)
        new = ("features.0.0.", "classifier.")
    elif arch == "vit":
        import timm
        m = timm.create_model(VIT[vit], pretrained=pre, img_size=64, num_classes=NUM_CLASSES)
        m.patch_embed.proj = _widen(m.patch_embed.proj, band_idx, 13, pre)
        new = ("patch_embed.proj.", "head.")
    elif arch == "mobilenet_v3_small":
        m = tvm.mobilenet_v3_small(weights=None, num_classes=NUM_CLASSES)
        c = m.features[0][0]
        m.features[0][0] = nn.Conv2d(13, c.out_channels, c.kernel_size, c.stride, c.padding, bias=False)
        new = ("",)
    elif arch == "sar_cnn":
        m, new = SarCNN(2, 32), ("",)
    elif arch == "sar_cnn_small":
        m, new = SarCNN(2, 24), ("",)
    else:
        raise ValueError(arch)
    if init != "public":
        new = ("",)                                            # every layer is new
    return m, new


class Net(nn.Module):
    """[0,1] input -> normalise -> core.  logits() is what the attacks differentiate."""

    def __init__(self, name: str, arch: str, init: str, band_idx: dict | None, vit: str = "base",
                 load_weights: bool = True):
        super().__init__()
        self.name, self.arch, self.init = name, arch, init
        self.input = "sar" if arch.startswith("sar") else "ms"
        self.core, self.new_prefixes = build_core(arch, init, band_idx, vit, load_weights)

    def forward(self, x):
        return self.core((x - 0.5) / 0.25)

    def logits(self, x):
        return self.forward(x)

    def param_groups(self, wd: float = WEIGHT_DECAY):
        new, old = [], []
        for n, p in self.core.named_parameters():
            (new if any(n.startswith(pfx) for pfx in self.new_prefixes) else old).append(p)
        groups = [{"params": new, "lr": LR_NEW, "weight_decay": wd}]
        if old:
            groups.append({"params": old, "lr": LR_BACKBONE, "weight_decay": wd})
        return groups

    @property
    def describe(self) -> str:
        return f"{self.arch} ({'public checkpoint' if self.init == 'public' else 'random init'}, {self.input})"


# ------------------------------------------------------------------ training
def _augment(xb: torch.Tensor, gen: torch.Generator) -> torch.Tensor:
    """Per-tile horizontal flip, then one random multiple of 90 degrees for the batch."""
    flip = (torch.rand(xb.shape[0], generator=gen) < 0.5).view(-1, 1, 1, 1)
    xb = torch.where(flip, xb.flip(-1), xb)
    return torch.rot90(xb, int(torch.randint(0, 4, (1,), generator=gen).item()), dims=(-2, -1))


def fit(net: Net, x: np.ndarray, y: np.ndarray, epochs: int, seed: int, device: str = "cpu",
        batch: int = 64, log=print) -> dict:
    """AdamW (new layers 1e-3, pretrained layers 1e-4), linear warm-up then cosine decay, flips and
    90-degree rotations.  Trains on `device`, returns the model on CPU in eval mode."""
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    net.to(device).train()
    opt = torch.optim.AdamW(net.param_groups())
    n = len(x)
    per_epoch = max(1, n // batch)
    total = epochs * per_epoch
    warm = max(1, per_epoch // 2)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min(1.0, (s + 1) / warm) * 0.5 * (1 + math.cos(math.pi * min(s, total) / total)))
    X, Y = torch.from_numpy(x), torch.from_numpy(y)
    t0, losses = time.time(), []
    for _ in range(epochs):
        perm = torch.randperm(n, generator=gen)
        tot, cnt = 0.0, 0
        for s in range(0, per_epoch * batch, batch):          # drop the last partial batch (BatchNorm)
            idx = perm[s:s + batch]
            xb = _augment(X[idx], gen).to(device)
            loss = F.cross_entropy(net(xb), Y[idx].to(device))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            tot += float(loss.detach()) * len(idx)
            cnt += len(idx)
        losses.append(tot / max(1, cnt))
    net.to("cpu").eval()
    if device == "mps":
        torch.mps.empty_cache()
    elif device == "cuda":
        torch.cuda.empty_cache()
    return {"epochs": epochs, "final_loss": losses[-1], "losses": losses, "seconds": time.time() - t0,
            "device": device}


@torch.no_grad()
def predict(model, x: np.ndarray, batch: int = 256) -> np.ndarray:
    if hasattr(model, "clf"):                                  # the A6 forest
        return model.predict(x)
    model.eval()
    return np.concatenate([model.logits(torch.from_numpy(x[s:s + batch])).argmax(1).numpy()
                           for s in range(0, len(x), batch)]).astype(np.int64)


# ------------------------------------------------------------------ A6d: differentiable copy of the forest
class A6Proxy(nn.Module):
    """Same 19 features as models.SpectralRuleAgent (mean and std of NDVI, NDWI, BSI computed from
    DN, then the 13 band means of the scaled tile), computed in torch, followed by an MLP trained
    to reproduce the forest's class probabilities."""

    def __init__(self, lo: np.ndarray, hi: np.ndarray, band_idx: dict):
        super().__init__()
        self.name = "A6d"
        self.register_buffer("lo", torch.from_numpy(lo.astype(np.float32)).view(1, -1, 1, 1))
        self.register_buffer("hi", torch.from_numpy(hi.astype(np.float32)).view(1, -1, 1, 1))
        self.register_buffer("mu", torch.zeros(19))
        self.register_buffer("sd", torch.ones(19))
        self.b = {k: band_idx[k] for k in ("B02", "B03", "B04", "B08", "B11")}
        self.mlp = nn.Sequential(nn.Linear(19, 128), nn.ReLU(), nn.Linear(128, 128), nn.ReLU(),
                                 nn.Linear(128, NUM_CLASSES))

    def feats(self, x):
        dn = self.lo + x * (self.hi - self.lo)
        b = self.b
        blue, green, red, nir, swir = (dn[:, b["B02"]], dn[:, b["B03"]], dn[:, b["B04"]],
                                       dn[:, b["B08"]], dn[:, b["B11"]])
        e = 1e-6
        idx = [(nir - red) / (nir + red + e), (green - nir) / (green + nir + e),
               ((swir + red) - (nir + blue)) / ((swir + red) + (nir + blue) + e)]
        f = []
        for v in idx:
            v = v.flatten(1)
            f += [v.mean(1), v.std(1, unbiased=False)]
        return torch.cat([torch.stack(f, 1), x.flatten(2).mean(2)], 1)

    def forward(self, x):
        return self.mlp((self.feats(x) - self.mu) / self.sd)

    def logits(self, x):
        return self.forward(x)


def distil_a6(a6, ds, x_train: np.ndarray, seed: int, epochs: int, eps: float, log=print) -> tuple:
    """Fit A6d to the forest's probabilities on training tiles, the same tiles shifted per band
    (uniform in +-2 eps) and the same tiles under random-sign noise (+-eps)."""
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    proxy = A6Proxy(ds.lo, ds.hi, ds.band_idx)
    feats, probs = [], []
    for variant in ("clean", "shift", "noise"):                # processed in chunks: no 1 GB copies
        for s in range(0, len(x_train), 500):
            xb = x_train[s:s + 500]
            if variant == "shift":
                xb = np.clip(xb + rng.uniform(-2 * eps, 2 * eps, size=(len(xb), xb.shape[1], 1, 1)), 0, 1)
            elif variant == "noise":
                xb = np.clip(xb + eps * rng.choice([-1.0, 1.0], size=xb.shape), 0, 1)
            xb = xb.astype(np.float32)
            p = np.zeros((len(xb), NUM_CLASSES), dtype=np.float32)
            p[:, a6.clf.classes_] = a6.clf.predict_proba(a6.features(xb))
            probs.append(p)
            with torch.no_grad():
                feats.append(proxy.feats(torch.from_numpy(xb)))
    full = np.concatenate(probs)
    Fx = torch.cat(feats)
    proxy.mu.copy_(Fx.mean(0))
    proxy.sd.copy_(Fx.std(0).clamp(min=1e-6))
    Z = (Fx - proxy.mu) / proxy.sd
    T = torch.from_numpy(full)
    opt = torch.optim.Adam(proxy.mlp.parameters(), lr=1e-3)
    gen = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        perm = torch.randperm(len(Z), generator=gen)
        for s in range(0, len(Z), 256):
            i = perm[s:s + 256]
            loss = -(T[i] * F.log_softmax(proxy.mlp(Z[i]), 1)).sum(1).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    proxy.eval()
    return proxy, float(loss)


def fit_regressor(R, x: np.ndarray, y: np.ndarray, target: np.ndarray, epochs: int, seed: int) -> dict:
    """R is a v3 Agent with a regression head.  Loss: MSE on the target scaled by its variance plus
    0.2 x cross-entropy (keeps the features class-aware); Adam 1e-3; flips and rotations; CPU."""
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(R.parameters(), lr=1e-3)
    X, Y, T = torch.from_numpy(x), torch.from_numpy(y), torch.from_numpy(target.astype(np.float32))
    var = float(T.var()) + 1e-6
    n, t0 = len(x), time.time()
    R.train()
    for _ in range(epochs):
        perm = torch.randperm(n, generator=gen)
        for s in range(0, max(1, n // 64) * 64, 64):
            i = perm[s:s + 64]
            logits, q = R(_augment(X[i], gen))
            loss = F.mse_loss(q, T[i]) / var + 0.2 * F.cross_entropy(logits, Y[i])
            opt.zero_grad()
            loss.backward()
            opt.step()
    R.eval()
    return {"epochs": epochs, "final_loss": float(loss), "seconds": time.time() - t0, "device": "cpu"}


@torch.no_grad()
def predict_on(model, x: np.ndarray, device: str, batch: int = 512) -> np.ndarray:
    """Votes from a model copy already on `device` (used only with --eval-device same)."""
    model.eval()
    return np.concatenate([model.logits(torch.from_numpy(x[s:s + batch]).to(device)).argmax(1).cpu().numpy()
                           for s in range(0, len(x), batch)]).astype(np.int64)
