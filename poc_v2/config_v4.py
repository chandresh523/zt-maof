"""
config_v4.py -- every constant of PoC v4 (the seven-agent committee), in one place.

v3 constants (classes, Eq. (1), splits, the v3 small models) stay in config.py and are
imported where needed.  Values marked PROVISIONAL are fixed in PREREGISTRATION_v4.md
after the one-seed timing pilot and before any confirmatory seed is run.
"""
from __future__ import annotations

import zlib

from config import CLASSES, FOREST, NUM_CLASSES, SPLIT_PER_CLASS  # noqa: F401  (re-exported)

SCHEMA = "zt-maof-poc-v4/1"
PASTURE = CLASSES.index("Pasture")
HERB = CLASSES.index("HerbaceousVegetation")

# ------------------------------------------------------------------ threat model
EPS = 8.0 / 255.0
EPS_SWEEP = (4.0 / 255.0, 16.0 / 255.0)          # extra budgets on the main conditions
PGD_STEPS = 100                                   # test-time attacks and audit (PROVISIONAL)
SELECT_STEPS = 20                                 # greedy coalition search, calibration tiles
SELECT_PER_CLASS = 20                             # calibration tiles per non-forest class for the search
SUBSET_PER_CLASS = 30                             # test tiles per class: A6 search, joint attack
CRAFT_BATCH = 64                                  # tiles per crafting batch (8 GB unified memory)

# ------------------------------------------------------------------ audit and voting
ACC_FLOOR = 0.60          # admission: calibration balanced accuracy
TAU = 0.10                # pairwise audit, bidirectional ('min') rule on UCB - null
TAU_P = 0.04              # public-ancestor probe: Forest transfer rate on clean-correct calibration tiles
K_MIN = 4                 # CFA-BFT halts below this many clusters
LIVENESS_TARGET = 0.85    # PROVISIONAL: plain threshold t* = largest t with clean calibration correct-mint rate >= this

# ------------------------------------------------------------------ training
FT_EPOCHS = 8             # fine-tunes of public checkpoints (A1-A4, P1-P4)
SCRATCH_EPOCHS = 30       # random-init networks (A1t-A3t, A5, A7, S, S7, R)
BATCH = 64
LR_NEW = 1e-3             # new layers: widened stem / patch embedding, classifier head, every scratch model
LR_BACKBONE = 1e-4        # pretrained layers
WEIGHT_DECAY = 0.01
A6D_EPOCHS = 150          # distillation of the A6 forest into a differentiable proxy

VIT = {"base": "vit_base_patch16_224.augreg_in21k", "small": "vit_small_patch16_224.augreg_in21k"}

# name -> (architecture, initialisation, training split, input, recipe seed)
#   init: "public" = public ImageNet checkpoint, "scratch" = random init
MODELS = {
    # verifiers
    "A1":  ("resnet50",        "public",  "train", "ms",  101),
    "A2":  ("densenet121",     "public",  "train", "ms",  102),
    "A3":  ("efficientnet_b0", "public",  "train", "ms",  103),
    "A4":  ("vit",             "public",  "train", "ms",  104),
    "A5":  ("mobilenet_v3_small", "scratch", "train", "ms", 105),
    "A7":  ("sar_cnn",         "scratch", "train", "sar", 107),
    # from-scratch twins of A1-A3 (remediation)
    "A1t": ("resnet50",        "scratch", "train", "ms",  111),
    "A2t": ("densenet121",     "scratch", "train", "ms",  112),
    "A3t": ("efficientnet_b0", "scratch", "train", "ms",  113),
    # the attacker's own models (0 stolen files): its fine-tunes of the same public checkpoints,
    # a from-scratch surrogate, and a radar surrogate, all trained on the public (surrogate) split
    "P1":  ("resnet50",        "public",  "surrogate", "ms", 121),
    "P2":  ("densenet121",     "public",  "surrogate", "ms", 122),
    "P3":  ("efficientnet_b0", "public",  "surrogate", "ms", 123),
    "P4":  ("vit",             "public",  "surrogate", "ms", 124),
    "S7":  ("sar_cnn_small",   "scratch", "surrogate", "sar", 127),
}
A6_SEED, A6D_SEED, S_SEED, R_SEED = 106, 108, 83, 99
TWIN = {"A1": "A1t", "A2": "A2t", "A3": "A3t"}
PUBLIC_PROBES = ("P1", "P2", "P3", "P4")          # the auditor's ancestor probes = fine-tunes of the public checkpoints
FREE_GROUP = ("P1", "P2", "P3", "P4")             # the attacker's free EOT group (one drawn per step)

MS_VERIFIERS = ["A1", "A2", "A3", "A4", "A5", "A6", "A1t", "A2t", "A3t"]
VOTERS = MS_VERIFIERS + ["A7"]                    # every model whose vote is recorded
COMMITTEES = {
    "full7": ["A1", "A2", "A3", "A4", "A5", "A6", "A7"],
    "full6": ["A1", "A2", "A3", "A4", "A5", "A6"],
    "twin7": ["A1t", "A2t", "A3t", "A4", "A5", "A6", "A7"],
    # "remediated7": full7 with every probe-flagged verifier that has a twin replaced by it (built per seed)
}
FINETUNED = ("A1", "A2", "A3", "A4")              # H7 positives
SCRATCH = ("A1t", "A2t", "A3t", "A5")             # H7 negatives

# ------------------------------------------------------------------ biomass and credits
AGB_TO_TCO2E_PER_HA = 0.47 * 44.0 / 12.0          # Mg/ha above-ground biomass -> tCO2e/ha
TILE_AREA_HA = 64 * 64 * 100.0 / 10_000.0          # 40.96 ha
AGB_SCALE = 400.0                                  # regressor target = AGB / AGB_SCALE (max in pool 377 Mg/ha)
G5_PERCENTILE = 99.0                               # band ceiling: per-class percentile of R's clean calibration output


def model_seed(recipe_seed: int, run_seed: int) -> int:
    return int(recipe_seed + 1000 * run_seed)


def attack_seed(name: str, run_seed: int) -> int:
    return int((zlib.crc32(name.encode()) & 0x7FFFFFFF) % 1_000_000 + 10_000_000 * (run_seed % 100))
