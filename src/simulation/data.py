"""
data.py — Data ingestion layer for the Zero-Trust Multi-Agent Oracle PoC.

Loads EuroSAT (10-class land-cover classification, 64x64x3 RGB tiles) via
``torchvision.datasets.EuroSAT(root=..., download=True)``.

This environment may have no internet access, or the download host may be
unreachable/rate-limited at run time. Because the rest of the pipeline
(model training, attack simulation, consensus voting) must always have
*something* to run on, this module implements a deterministic, procedurally
generated SYNTHETIC fallback that mimics the same 10 EuroSAT classes as
simple textures/colors + noise on 64x64x3 tiles.

Whichever path is actually taken is loudly logged so downstream artifacts
(and the JSON output log) can be traced back to a known data provenance —
this matters for the PoC's "trust" narrative: an oracle framework should
never silently swap its ground truth without saying so.

Public API
----------
EUROSAT_CLASSES : list[str]      -- canonical 10 class names, fixed order
load_eurosat_subset(...)         -- returns (images, labels, source_tag)
    images: np.ndarray float32, shape (N, 3, 64, 64), values in [0, 1]
    labels: np.ndarray int64,   shape (N,)
    source_tag: str, one of {"real:EuroSAT", "synthetic:procedural"}
"""

from __future__ import annotations

import logging
import sys
from typing import Tuple

import numpy as np

logger = logging.getLogger("simulation.data")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

# Canonical EuroSAT class order (matches torchvision.datasets.EuroSAT.classes)
EUROSAT_CLASSES = [
    "AnnualCrop",
    "Forest",
    "HerbaceousVegetation",
    "Highway",
    "Industrial",
    "Pasture",
    "PermanentCrop",
    "Residential",
    "River",
    "SeaLake",
]

TILE_SIZE = 64
NUM_CHANNELS = 3
NUM_CLASSES = len(EUROSAT_CLASSES)

# Illustrative $/tCO2e conversion factors per class, used downstream by
# run_simulation.py to translate a "biomass/quantity" estimate into a
# dollar exposure figure for fraudulently-mintable-value reporting.
# These are simple, PoC-illustrative numbers, NOT real methodology values.
CLASS_BASE_TCO2E = {
    "AnnualCrop": 5.0,
    "Forest": 45.0,              # highest carbon-stock class -> juiciest spoofing target
    "HerbaceousVegetation": 12.0,
    "Highway": 0.5,
    "Industrial": 0.2,
    "Pasture": 8.0,
    "PermanentCrop": 15.0,
    "Residential": 1.0,
    "River": 3.0,
    "SeaLake": 2.0,
}


def _try_load_real_eurosat(root: str, max_per_class: int) -> Tuple[np.ndarray, np.ndarray] | None:
    """Attempt to load the real EuroSAT dataset via torchvision.

    Returns (images, labels) as numpy arrays, or None if unavailable for any
    reason (no internet, download failure, corrupted cache, missing deps).
    """
    try:
        import torch  # noqa: F401
        from torchvision.datasets import EuroSAT
        from torchvision import transforms
    except ImportError as exc:
        logger.warning("torchvision not importable (%s); cannot attempt real EuroSAT load.", exc)
        return None

    try:
        logger.info("Attempting real EuroSAT load/download from root=%s ...", root)
        tfm = transforms.Compose(
            [
                transforms.Resize((TILE_SIZE, TILE_SIZE)),
                transforms.ToTensor(),  # -> float32 in [0,1], shape (C,H,W)
            ]
        )
        ds = EuroSAT(root=root, download=True, transform=tfm)
    except Exception as exc:  # noqa: BLE001 - deliberately broad: any failure -> fallback
        logger.warning("Real EuroSAT load failed (%s: %s); will fall back to synthetic data.",
                        type(exc).__name__, exc)
        return None

    if ds.classes != EUROSAT_CLASSES:
        logger.warning(
            "EuroSAT class order mismatch (got %s); remapping labels defensively.",
            ds.classes,
        )

    # torchvision's ds.classes is authoritative for label ints; build a
    # remap table into our canonical EUROSAT_CLASSES order just in case.
    remap = {i: EUROSAT_CLASSES.index(name) for i, name in enumerate(ds.classes)}

    # Sample up to max_per_class per class, deterministically (first-seen order).
    per_class_count = {c: 0 for c in range(NUM_CLASSES)}
    images = []
    labels = []
    for img_tensor, raw_label in ds:
        label = remap[raw_label]
        if per_class_count[label] >= max_per_class:
            continue
        images.append(img_tensor.numpy().astype(np.float32))
        labels.append(label)
        per_class_count[label] += 1
        if all(v >= max_per_class for v in per_class_count.values()):
            break

    if not images:
        logger.warning("Real EuroSAT dataset loaded but yielded zero usable samples.")
        return None

    images_arr = np.stack(images, axis=0)
    labels_arr = np.array(labels, dtype=np.int64)
    logger.info(
        "Real EuroSAT load succeeded: %d tiles across %d classes (up to %d/class).",
        len(labels_arr), NUM_CLASSES, max_per_class,
    )
    return images_arr, labels_arr


def _generate_synthetic_tile(rng: np.random.Generator, class_idx: int) -> np.ndarray:
    """Procedurally generate one deterministic synthetic 64x64x3 tile for a class.

    Each class gets a distinctive base color + a distinctive spatial texture
    pattern (stripes, blobs, grid, gradient, speckle...) so a small CNN has
    genuine, learnable per-class signal, plus independent per-pixel Gaussian
    noise so the task isn't trivially separable by a single mean-color check.
    """
    h = w = TILE_SIZE

    # Distinctive base RGB per class (roughly analogous to real land-cover hue).
    base_colors = {
        0: (0.75, 0.70, 0.30),   # AnnualCrop - dry yellow-green
        1: (0.10, 0.45, 0.12),   # Forest - deep green
        2: (0.45, 0.65, 0.25),   # HerbaceousVegetation - light green
        3: (0.55, 0.55, 0.58),   # Highway - grey
        4: (0.60, 0.45, 0.45),   # Industrial - dull red-grey
        5: (0.55, 0.72, 0.35),   # Pasture - grass green
        6: (0.35, 0.55, 0.20),   # PermanentCrop - olive green
        7: (0.75, 0.60, 0.50),   # Residential - tan/rooftop
        8: (0.25, 0.45, 0.65),   # River - blue
        9: (0.10, 0.30, 0.55),   # SeaLake - deep blue
    }
    r0, g0, b0 = base_colors[class_idx]

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / TILE_SIZE

    # Distinctive spatial texture per class, deterministic given rng state.
    if class_idx == 0:  # AnnualCrop: horizontal furrow stripes
        texture = 0.15 * np.sin(2 * np.pi * yy * 10)
    elif class_idx == 1:  # Forest: blobby canopy clusters
        texture = 0.0
        for _ in range(12):
            cx, cy = rng.uniform(0, w), rng.uniform(0, h)
            r = rng.uniform(4, 9)
            d = np.sqrt((xx * w - cx) ** 2 + (yy * h - cy) ** 2)
            texture = texture + 0.25 * np.exp(-(d ** 2) / (2 * r ** 2))
        texture -= texture.mean()
    elif class_idx == 2:  # HerbaceousVegetation: fine speckle
        texture = 0.12 * rng.standard_normal((h, w)).astype(np.float32)
    elif class_idx == 3:  # Highway: a straight bright lane through the tile
        lane_center = w / 2 + rng.uniform(-4, 4)
        texture = 0.5 * np.exp(-((xx * w - lane_center) ** 2) / (2 * 3.0 ** 2))
        texture -= texture.mean()
    elif class_idx == 4:  # Industrial: rectangular grid (rooftops)
        texture = 0.2 * (((xx * w) % 10 < 1).astype(np.float32) + ((yy * h) % 10 < 1).astype(np.float32))
        texture -= texture.mean()
    elif class_idx == 5:  # Pasture: gentle low-freq rolling variation
        texture = 0.15 * np.sin(2 * np.pi * xx * 2) * np.cos(2 * np.pi * yy * 2)
    elif class_idx == 6:  # PermanentCrop: regular orchard-row grid dots
        texture = 0.0
        step = 8
        for gy in range(0, h, step):
            for gx in range(0, w, step):
                d = np.sqrt((xx * w - gx) ** 2 + (yy * h - gy) ** 2)
                texture = texture + 0.3 * np.exp(-(d ** 2) / (2 * 2.0 ** 2))
        texture -= texture.mean()
    elif class_idx == 7:  # Residential: irregular block grid
        texture = 0.18 * (((xx * w).astype(int) % 7 == 0).astype(np.float32) - 0.14)
        texture += 0.18 * (((yy * h).astype(int) % 7 == 0).astype(np.float32) - 0.14)
    elif class_idx == 8:  # River: diagonal meandering band
        band_center = 0.5 + 0.25 * np.sin(2 * np.pi * yy[:, 0] * 1.5)
        texture = 0.4 * np.exp(-((xx - band_center[:, None]) ** 2) / (2 * 0.06 ** 2))
        texture -= texture.mean()
    else:  # SeaLake (9): smooth low-freq wave pattern, very uniform
        texture = 0.08 * np.sin(2 * np.pi * xx * 3 + 2 * np.pi * yy * 3)

    noise = rng.normal(loc=0.0, scale=0.05, size=(h, w)).astype(np.float32)

    tile = np.zeros((3, h, w), dtype=np.float32)
    tile[0] = r0 + texture + noise
    tile[1] = g0 + texture + noise
    tile[2] = b0 + texture + noise
    tile = np.clip(tile, 0.0, 1.0)
    return tile


def _generate_synthetic_dataset(n_per_class: int, seed: int = 1234) -> Tuple[np.ndarray, np.ndarray]:
    """Deterministically generate a synthetic EuroSAT-analog dataset."""
    rng = np.random.default_rng(seed)
    images = []
    labels = []
    for class_idx in range(NUM_CLASSES):
        for _ in range(n_per_class):
            images.append(_generate_synthetic_tile(rng, class_idx))
            labels.append(class_idx)
    images_arr = np.stack(images, axis=0)
    labels_arr = np.array(labels, dtype=np.int64)
    logger.info(
        "Synthetic dataset generated: %d tiles across %d classes (%d/class), seed=%d.",
        len(labels_arr), NUM_CLASSES, n_per_class, seed,
    )
    return images_arr, labels_arr


def load_eurosat_subset(
    root: str = "./data_cache",
    max_per_class: int = 40,
    synthetic_seed: int = 1234,
    force_synthetic: bool = False,
) -> Tuple[np.ndarray, np.ndarray, str]:
    """Load a small EuroSAT-analog subset, real if possible, else synthetic.

    Parameters
    ----------
    root : where to cache/download the real dataset.
    max_per_class : cap per class (keeps this a fast CPU PoC, not SOTA training).
    synthetic_seed : RNG seed for the deterministic synthetic fallback.
    force_synthetic : skip the real-data attempt entirely (for testing / offline runs).

    Returns
    -------
    (images, labels, source_tag)
    """
    if not force_synthetic:
        result = _try_load_real_eurosat(root, max_per_class)
        if result is not None:
            images, labels = result
            source_tag = "real:EuroSAT"
            logger.info("DATA SOURCE IN USE: %s", source_tag)
            return images, labels, source_tag
        logger.warning("Falling back to deterministic SYNTHETIC data generator.")
    else:
        logger.info("force_synthetic=True: skipping real-data attempt by request.")

    images, labels = _generate_synthetic_dataset(n_per_class=max_per_class, seed=synthetic_seed)
    source_tag = "synthetic:procedural"
    logger.info("DATA SOURCE IN USE: %s", source_tag)
    return images, labels, source_tag


if __name__ == "__main__":
    imgs, lbls, tag = load_eurosat_subset(max_per_class=5)
    print(f"source={tag} images.shape={imgs.shape} labels.shape={lbls.shape}")
    print("class counts:", np.bincount(lbls))
