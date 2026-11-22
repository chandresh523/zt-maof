"""
config.py -- every constant the PoC v2 audit uses, in one place.

Nothing in the paper should quote a number that is not either defined here
or produced by run_seed.py from these values.
"""
from __future__ import annotations

# --------------------------------------------------------------------------
# Classes (EuroSAT order, identical for the RGB and the 13-band MS release)
# --------------------------------------------------------------------------
CLASSES = [
    "AnnualCrop", "Forest", "HerbaceousVegetation", "Highway", "Industrial",
    "Pasture", "PermanentCrop", "Residential", "River", "SeaLake",
]
NUM_CLASSES = len(CLASSES)
FOREST = CLASSES.index("Forest")          # target class of green-spoofing

# --------------------------------------------------------------------------
# Eq. (1): CDI = clip(NDVI,0,1) * beta(c) + eta,
#          eta | c, NDVI ~ N(0, (KAPPA * beta(c) * clip(NDVI,0,1))^2),
#          CDI truncated to [0, beta(c)]                       (tC / ha)
# --------------------------------------------------------------------------
BETA_TC_HA = {
    "Forest": 250.0,
    "PermanentCrop": 80.0,
    "HerbaceousVegetation": 60.0,
    "Pasture": 40.0,
}
BETA_DEFAULT_TC_HA = 5.0
BETA_MAX_TC_HA = 250.0
KAPPA = 0.10                               # proposed; author to confirm
C_TO_CO2E = 44.0 / 12.0                    # tC -> tCO2e
TILE_AREA_HA = 64 * 64 * (10.0 * 10.0) / 10_000.0   # 40.96 ha at 10 m GSD
PRICES_USD = [5.0, 15.0, 30.0, 50.0]
PRICE_MAIN_USD = 15.0


def beta(class_idx: int) -> float:
    return BETA_TC_HA.get(CLASSES[class_idx], BETA_DEFAULT_TC_HA)


# --------------------------------------------------------------------------
# Threat model: L_inf-bounded perturbations in [0,1]-normalized input units
# --------------------------------------------------------------------------
EPS = 8.0 / 255.0
PGD_STEPS = 20
PGD_ALPHA = EPS / 4.0

# --------------------------------------------------------------------------
# Correlated-Failure Audit / CFA-BFT
# --------------------------------------------------------------------------
TAU = 0.35                 # transfer threshold for an edge in the audit graph
UCB_LEVEL = 0.95           # one-sided Clopper-Pearson upper bound
ACC_FLOOR = 0.60           # balanced-accuracy floor for admission (blocks constant voters)
K_MIN = 4                  # CFA-BFT operates only if K >= 4 (tolerates f_c >= 1)
RAW_QUORUM_FRAC = 2.0 / 3.0

# --------------------------------------------------------------------------
# Splits (per class, disjoint) and training
# --------------------------------------------------------------------------
SPLIT_PER_CLASS = {"train": 200, "cal": 50, "test": 100, "surrogate": 200}
EPOCHS = 15
BATCH = 64
LR = 1e-3
EVAL_BATCH = 256
ATTACK_BATCH = 128

# Committee recipes mirror src/simulation/consensus.py so v1 and v2 differ only
# in data, training budget, attacks and accounting.
AGENT_RECIPES = [
    dict(name="A0", base=8,  layers=2, act="relu", transform="identity",    seed=11),
    dict(name="A1", base=16, layers=3, act="relu", transform="hflip",       seed=23),
    dict(name="A2", base=12, layers=2, act="gelu", transform="blur3x3",     seed=37),
    dict(name="A3", base=20, layers=3, act="gelu", transform="gain_jitter", seed=41),
    dict(name="A4", base=10, layers=2, act="relu", transform="identity",    seed=59),
]
# Held-out attacker surrogate: different recipe, trained on a disjoint split, never votes.
SURROGATE_RECIPE = dict(name="S", base=24, layers=3, act="relu", transform="identity", seed=83)
# Stand-alone CDI regressor (MS only) for the scoped quantity-inflation sentence.
REGRESSOR_RECIPE = dict(name="R", base=16, layers=3, act="relu", transform="identity", seed=99)
# A6 (MS only): non-differentiable spectral-index rule ensemble.
A6_TREES = 200
A6_MAX_DEPTH = 12

# --------------------------------------------------------------------------
# Shared-backbone arm (the paper's cluster C1 mechanism)
# --------------------------------------------------------------------------
# P is the "public pretrained model": trained on the public split (the same
# data the attacker's surrogate sees).  The attacker holds P's weights, which
# makes an attack through P gray-box against every verifier fine-tuned from it.
PUBLIC_RECIPE = dict(name="P", base=24, layers=3, act="relu", transform="identity", seed=71)
# Three verifiers fine-tuned from P with different heads, transforms and regimes.
#   head    : features frozen, new head trained
#   partial : last conv block + new head trained
#   full    : everything trained at a lower learning rate
SHARED_AGENTS = [
    dict(name="A1", transform="hflip",       regime="head",    seed=123),
    dict(name="A2", transform="blur3x3",     regime="full",    seed=137),
    dict(name="A3", transform="gain_jitter", regime="partial", seed=141),
]
FT_EPOCHS = 10
FT_LR = {"head": 1e-3, "partial": 1e-3, "full": 3e-4}


def model_seed(recipe_seed: int, run_seed: int) -> int:
    return int(recipe_seed + 1000 * run_seed)
