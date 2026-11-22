"""
data.py -- EuroSAT loaders for PoC v2.

Two releases are supported and the run log always records which one was used:

* "ms"  : EuroSAT-MS, 13 Sentinel-2 bands, 64 x 64 GeoTIFF (uint16 DN).
          Per-band min-max scaling with 1st/99th-percentile limits fitted on the
          training split only, then clipped to [0, 1].
* "rgb" : EuroSAT RGB release (JPEG), divided by 255.  Used only as a pipeline
          smoke test: it has no NIR band, so neither NDVI, Eq. (1) nor A6 exist.

Both a .zip archive and an unpacked folder are accepted; the class of a tile is
the name of its parent directory.
"""
from __future__ import annotations

import io
import os
import re
import zipfile
from dataclasses import dataclass, field

import numpy as np

from config import (BETA_MAX_TC_HA, CLASSES, KAPPA, SPLIT_PER_CLASS, beta)

SPLIT_ORDER = ["train", "cal", "test", "surrogate"]
_NUM_RE = re.compile(r"(\d+)(?=\.\w+$)")


def _natural_key(name: str):
    m = _NUM_RE.search(name)
    return (os.path.dirname(name), int(m.group(1)) if m else -1, name)


def _index_files(path: str, exts: tuple[str, ...], manifest: set[str] | None = None) -> dict[str, list[str]]:
    """class name -> sorted member names (zip) or relative paths (folder).
    If a manifest is given, only the listed members are kept (fixed tile pool)."""
    found: dict[str, list[str]] = {c: [] for c in CLASSES}
    if os.path.isfile(path) and path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    else:
        names = []
        for root, _, files in os.walk(path):
            for f in files:
                names.append(os.path.relpath(os.path.join(root, f), path))
    for name in names:
        if not name.lower().endswith(exts):
            continue
        if manifest is not None and name.replace("\\", "/") not in manifest:
            continue
        parts = name.replace("\\", "/").split("/")
        if len(parts) >= 2 and parts[-2] in found:
            found[parts[-2]].append(name)
    for c in found:
        found[c].sort(key=_natural_key)
    return found


class _Reader:
    def __init__(self, path: str):
        self.path = path
        self.zip = zipfile.ZipFile(path) if (os.path.isfile(path) and path.lower().endswith(".zip")) else None

    def read(self, name: str) -> bytes:
        if self.zip is not None:
            return self.zip.read(name)
        with open(os.path.join(self.path, name), "rb") as fh:
            return fh.read()

    def close(self):
        if self.zip is not None:
            self.zip.close()


def _decode_rgb(raw: bytes) -> np.ndarray:
    from PIL import Image
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    arr = np.asarray(img, dtype=np.uint8)            # (64, 64, 3)
    return arr.transpose(2, 0, 1)                    # (3, 64, 64)


def _decode_ms(raw: bytes) -> np.ndarray:
    import tifffile
    arr = tifffile.imread(io.BytesIO(raw))
    if arr.ndim != 3:
        raise ValueError(f"unexpected MS tile shape {arr.shape}")
    if arr.shape[-1] == 13:                          # (64, 64, 13) -> (13, 64, 64)
        arr = arr.transpose(2, 0, 1)
    if arr.shape[0] != 13:
        raise ValueError(f"expected 13 bands, got shape {arr.shape}")
    return arr.astype(np.uint16)


@dataclass
class Split:
    x: np.ndarray                      # float32 (N, C, 64, 64) in [0, 1]
    y: np.ndarray                      # int64 (N,)
    dn: np.ndarray | None = None       # uint16 (N, 13, 64, 64), MS only
    cdi: np.ndarray | None = None      # float64 (N,), Eq. (1) in tC/ha, MS only
    members: list[str] = field(default_factory=list)


@dataclass
class Dataset:
    kind: str                           # "ms" | "rgb"
    source: str
    splits: dict[str, Split]
    lo: np.ndarray | None = None        # per-band scaling limits (MS)
    hi: np.ndarray | None = None
    band_idx: dict[str, int] | None = None
    band_order_note: str = ""

    @property
    def channels(self) -> int:
        return self.splits["train"].x.shape[1]

    # ---- spectral indices (MS only) -------------------------------------
    def dn_from_x(self, x: np.ndarray) -> np.ndarray:
        """Invert the scaling: normalized x in [0,1] -> DN (float32)."""
        lo = self.lo.reshape(1, -1, 1, 1)
        hi = self.hi.reshape(1, -1, 1, 1)
        return (lo + x * (hi - lo)).astype(np.float32)

    def indices(self, dn: np.ndarray) -> dict[str, np.ndarray]:
        """Per-pixel NDVI, NDWI (McFeeters) and BSI from DN, shape (N, 64, 64)."""
        b = self.band_idx
        blue, green, red = dn[:, b["B02"]], dn[:, b["B03"]], dn[:, b["B04"]]
        nir, swir1 = dn[:, b["B08"]], dn[:, b["B11"]]
        eps = 1e-6
        ndvi = (nir - red) / (nir + red + eps)
        ndwi = (green - nir) / (green + nir + eps)
        bsi = ((swir1 + red) - (nir + blue)) / ((swir1 + red) + (nir + blue) + eps)
        return {"ndvi": ndvi, "ndwi": ndwi, "bsi": bsi}


def _detect_band_order(dn_train: np.ndarray) -> tuple[dict[str, int], str]:
    """EuroSAT-MS ships 13 bands; B8A sits either 9th or 13th depending on the
    tooling that wrote the files.  B10 (cirrus) has by far the lowest DN over
    land, so its position tells the two orders apart."""
    med = np.median(dn_train.reshape(dn_train.shape[0], 13, -1), axis=(0, 2))
    b10 = int(np.argmin(med))
    if b10 == 9:     # B01..B12, B8A
        order = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B09", "B10", "B11", "B12", "B8A"]
    elif b10 == 10:  # B01..B08, B8A, B09..B12
        order = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B8A", "B09", "B10", "B11", "B12"]
    else:
        order = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B09", "B10", "B11", "B12", "B8A"]
        return ({n: i for i, n in enumerate(order)},
                f"WARNING: lowest-median band at index {b10}; defaulted to B01..B12,B8A order")
    return {n: i for i, n in enumerate(order)}, f"B10 (cirrus) at index {b10}; order {'-'.join(order)}"


def cdi_eq1(ndvi_pixels: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Eq. (1) at tile level, in tC/ha.

    ndvi_t = mean over pixels of clip(NDVI, 0, 1)
    mu_t   = beta(c_t) * ndvi_t
    eta_t ~ N(0, (KAPPA * mu_t)^2)            (heteroscedastic: sd proportional to mu)
    CDI_t  = clip(mu_t + eta_t, 0, beta(c_t))
    """
    ndvi_t = np.clip(ndvi_pixels, 0.0, 1.0).reshape(ndvi_pixels.shape[0], -1).mean(axis=1)
    b = np.array([beta(int(c)) for c in y], dtype=np.float64)
    mu = b * ndvi_t
    eta = rng.normal(0.0, 1.0, size=mu.shape) * (KAPPA * mu)
    return np.clip(mu + eta, 0.0, b)


def load(kind: str, path: str, run_seed: int, per_class: dict[str, int] | None = None,
         manifest_path: str | None = None) -> Dataset:
    """Load a stratified, disjoint train/cal/test/surrogate sample.

    The same run_seed (and the same manifest) always selects the same tiles.
    """
    kind = kind.lower()
    assert kind in ("ms", "rgb")
    per_class = per_class or SPLIT_PER_CLASS
    exts = (".tif", ".tiff") if kind == "ms" else (".jpg", ".jpeg", ".png")
    manifest = None
    if manifest_path:
        with open(manifest_path) as fh:
            manifest = {ln.strip() for ln in fh if ln.strip()}
    index = _index_files(path, exts, manifest)
    missing = [c for c, v in index.items() if not v]
    if missing:
        raise FileNotFoundError(f"no {kind} tiles found for classes {missing} under {path}")

    need = sum(per_class[s] for s in SPLIT_ORDER)
    rng = np.random.default_rng(10_000 + run_seed)
    picked: dict[str, list[tuple[str, int]]] = {s: [] for s in SPLIT_ORDER}
    for ci, cname in enumerate(CLASSES):
        files = index[cname]
        if len(files) < need:
            raise ValueError(f"class {cname} has {len(files)} tiles, need {need}")
        order = rng.permutation(len(files))
        start = 0
        for s in SPLIT_ORDER:
            for j in order[start:start + per_class[s]]:
                picked[s].append((files[j], ci))
            start += per_class[s]

    reader = _Reader(path)
    decode = _decode_ms if kind == "ms" else _decode_rgb
    raw_splits = {}
    for s in SPLIT_ORDER:
        arrs = [decode(reader.read(m)) for m, _ in picked[s]]
        raw_splits[s] = (np.stack(arrs), np.array([c for _, c in picked[s]], dtype=np.int64),
                         [m for m, _ in picked[s]])
    reader.close()

    if kind == "rgb":
        splits = {s: Split(x=(a.astype(np.float32) / 255.0), y=y, members=m)
                  for s, (a, y, m) in raw_splits.items()}
        return Dataset(kind="rgb", source=path, splits=splits)

    dn_train = raw_splits["train"][0]
    band_idx, note = _detect_band_order(dn_train)
    flat = dn_train.transpose(1, 0, 2, 3).reshape(13, -1).astype(np.float32)
    lo = np.percentile(flat, 1.0, axis=1).astype(np.float32)
    hi = np.percentile(flat, 99.0, axis=1).astype(np.float32)
    hi = np.maximum(hi, lo + 1.0)
    ds = Dataset(kind="ms", source=path, splits={}, lo=lo, hi=hi, band_idx=band_idx, band_order_note=note)
    cdi_rng = np.random.default_rng(20_000 + run_seed)
    for s in SPLIT_ORDER:
        a, y, m = raw_splits[s]
        x = (a.astype(np.float32) - lo.reshape(1, -1, 1, 1)) / (hi - lo).reshape(1, -1, 1, 1)
        x = np.clip(x, 0.0, 1.0).astype(np.float32)
        ndvi = ds.indices(a.astype(np.float32))["ndvi"]
        ds.splits[s] = Split(x=x, y=y, dn=a, cdi=cdi_eq1(ndvi, y, cdi_rng), members=m)
    return ds


def cdi_target_scale() -> float:
    """Regressor targets are CDI / BETA_MAX so they live in [0, 1]."""
    return BETA_MAX_TC_HA
