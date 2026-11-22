"""
run_simulation.py — End-to-end orchestration of the Zero-Trust Multi-Agent
Oracle PoC (see /council_gap_analysis.md for the underlying threat model:
"green-spoofing" classification attacks + "quantity-inflation" regression
attacks, evaluated against a correlated-failure-aware heterogeneous
multi-agent consensus layer).

Pipeline
--------
1. data.py        -> load a small EuroSAT-analog subset (real if reachable,
                      deterministic synthetic fallback otherwise).
2. model.py        -> train a heterogeneous committee of small CNNs (varying
                      architecture + seed + input-preprocessing transform)
                      plus one auxiliary regression ("quantity oracle") head.
3. attack.py       -> craft (a) a classification-flip FGSM "green-spoofing"
                      attack via torchattacks (manual-FGSM fallback if
                      torchattacks is unavailable), transferred against the
                      whole committee, and (b) a regression-targeted FGSM
                      "quantity-inflation" attack against the quantity oracle.
4. consensus.py    -> every agent votes on clean / attacked tiles; a >=2/3
                      quorum rule decides the consensus outcome; failures are
                      classified as CORRELATED_FAILURE (majority fooled in
                      lockstep -> dangerous silent failure) vs ATTACK_CAUGHT
                      (agents disagree / quorum fails -> attack is visible).
5. This file       -> writes every (tile, attack_type) evaluation as one
                      entry to output/consensus_log.json.

=============================================================================
JSON OUTPUT SCHEMA — output/consensus_log.json
=============================================================================
This file is the interface contract other components (dashboards, further
analysis notebooks, a future smart-contract simulator) are expected to
consume. Keep it stable; if you must change it, bump SCHEMA_VERSION below.

Top-level object:
{
  "schema_version": str,              # e.g. "1.0"
  "generated_at_utc": str,            # ISO-8601 timestamp
  "metadata": {
      "data_source": str,             # "real:EuroSAT" | "synthetic:procedural"
      "num_agents": int,
      "agent_specs": [                # one entry per committee agent
          {"agent_id": str, "architecture": str, "input_transform": str, "seed": int}
      ],
      "quorum_threshold": float,       # e.g. 0.6667 == ">=2/3 agreement"
      "attack_eps": float,             # Linf FGSM budget used for both attacks
      "price_per_tco2e_usd": float,    # illustrative flat $/tCO2e conversion
      "max_quantity_tco2e": float,     # scale of the quantity-oracle regression head
      "class_names": [str, ...],       # index -> EuroSAT class name, fixed order
      "class_base_tco2e": {str: float},# illustrative per-class carbon-stock baseline
      "num_train_tiles": int,
      "num_test_tiles": int,
      "agent_clean_test_accuracy": {str: float},   # per-agent, on held-out clean test tiles
      "torchattacks_used": bool,       # True if torchattacks.FGSM was available, else manual fallback
      "torch_used": bool               # True if the torch pipeline ran; False => numpy fallback used
  },
  "summary_stats": {
      "green_spoofing_fgsm": {
          "num_attacked_tiles": int,
          "correlated_failure_count": int,     # majority fooled together
          "attack_caught_no_quorum_count": int,# agents disagreed -> no quorum
          "attack_caught_correct_count": int,  # quorum reached, correct despite attack
          "correlated_failure_rate": float,    # correlated_failure_count / num_attacked_tiles
          "total_fraudulently_mintable_value_usd": float
      },
      "quantity_inflation_fgsm": {
          "num_attacked_tiles": int,
          "fooled_count": int,                 # quantity delta exceeded fraud threshold
          "fooled_rate": float,
          "total_fraudulently_mintable_value_usd": float,
          "mean_quantity_delta_tco2e": float
      },
      "clean_baseline": {
          "num_tiles": int,
          "consensus_correct_count": int,
          "consensus_correct_rate": float
      }
  },
  "entries": [
      {
        "entry_id": str,                   # unique across the whole log
        "tile_id": str,                    # stable id per source test tile
        "true_label_idx": int,             # 0..9
        "true_label_name": str,            # e.g. "Forest"
        "true_class_tco2e_base": float,    # illustrative baseline tCO2e for the TRUE class
        "attack_type": str,                # "none" | "green_spoofing_fgsm" | "quantity_inflation_fgsm"
        "attacked": bool,
        "attack_eps": float | null,

        "agent_votes": [                   # one entry per committee agent
            {
              "agent_id": str,
              "architecture": str,
              "input_transform": str,
              "seed": int,
              "predicted_label_idx": int,
              "predicted_label_name": str
            }, ...
        ],
        "num_agents": int,
        "quorum_threshold": float,
        "agreement_fraction": float,       # fraction of agents agreeing on the plurality class
        "quorum_reached": bool,
        "consensus_label_idx": int | null,
        "consensus_label_name": str | null,
        "claimed_class_tco2e_base": float | null,  # illustrative tCO2e baseline for the CONSENSUS class

        "failure_mode": str,   # classification channel (attack_type in {"none","green_spoofing_fgsm"}):
                                #   "CLEAN_CORRECT" | "CLEAN_INCORRECT" | "CLEAN_NO_QUORUM" |
                                #   "CORRELATED_FAILURE" | "ATTACK_CAUGHT_NO_QUORUM" |
                                #   "ATTACK_CAUGHT_CORRECT_CONSENSUS"
                                # regression channel (attack_type=="quantity_inflation_fgsm"),
                                # independent of the classification committee's quorum status:
                                #   "QUANTITY_CORRELATED_FAILURE" | "QUANTITY_ATTACK_CAUGHT"
        "consensus_fooled": bool,          # True iff this entry represents a successful,
                                            # UNDETECTED fraud (classification correlated-failure,
                                            # or quantity-inflation delta above threshold)

        "quantity_oracle_estimate_tco2e": float,  # regression head's estimate on THIS entry's actual image
                                                   # (clean image for "none"; the classification-adversarial
                                                   # image for "green_spoofing_fgsm"; the regression-adversarial
                                                   # image for "quantity_inflation_fgsm")
        "quantity_delta_tco2e": float | null,     # (this entry's estimate - clean-baseline estimate for the
                                                   # same tile); null for attack_type=="none"

        "price_per_tco2e_usd": float,
        "fraudulently_mintable_value_usd": float  # 0.0 unless consensus_fooled is True
      },
      ...
  ]
}

Every real test tile produces exactly 3 entries (attack_type in {"none",
"green_spoofing_fgsm", "quantity_inflation_fgsm"}), sharing the same
tile_id/true_label_idx, so downstream consumers can group by tile_id to
compare clean vs. attacked outcomes directly.
=============================================================================
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

logger = logging.getLogger("simulation.run")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

SCHEMA_VERSION = "1.0"

# ---------------------------------------------------------------------------
# PoC-scale knobs — deliberately small so this runs in well under a minute
# on CPU. Not tuned for accuracy; tuned for "runs end-to-end reliably".
# ---------------------------------------------------------------------------
RAW_PER_CLASS = 30      # tiles fetched per class before train/test split
TRAIN_PER_CLASS = 20
TEST_PER_CLASS = 10
N_AGENTS = 5
QUORUM_THRESHOLD = 2.0 / 3.0
ATTACK_EPS = 8 / 255
PRICE_PER_TCO2E_USD = 15.0
MAX_QUANTITY_TCO2E = 50.0
QUANTITY_FRAUD_THRESHOLD_TCO2E = 2.0   # min quantity delta to count as "fooled"
TRAIN_EPOCHS = 10
RANDOM_SEED = 2024

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_PATH = OUTPUT_DIR / "consensus_log.json"
DATA_ROOT = Path(__file__).parent / "data_cache"


def main(force_synthetic: bool = False) -> None:
    np.random.seed(RANDOM_SEED)

    # -- Try the torch-based pipeline first; fall back to pure-numpy if torch
    #    genuinely cannot be used in this environment. --
    try:
        import torch  # noqa: F401
        torch_used = True
    except ImportError:
        torch_used = False

    if not torch_used:
        logger.error(
            "torch is unavailable in this environment. This PoC's primary pipeline "
            "requires torch (+ torchattacks, with a manual-FGSM fallback already "
            "built into attack.py). A pure-numpy CNN/consensus fallback path is "
            "documented as a stub in model.py (NumpyCNN) and README.md, but the "
            "full numpy-only run loop is not wired into this orchestrator because "
            "torch was confirmed available and working in this environment."
        )
        raise SystemExit(1)

    from data import (
        load_eurosat_subset, EUROSAT_CLASSES, NUM_CLASSES, CLASS_BASE_TCO2E,
    )
    from model import make_agent_model, train_model, predict_with_quantity
    from attack import (
        generate_green_spoofing_attack, generate_quantity_inflation_attack,
        TORCHATTACKS_AVAILABLE,
    )
    from consensus import (
        build_agent_committee, run_committee_vote, classify_failure_mode,
    )

    logger.info("=" * 70)
    logger.info("STEP 1/5: Loading data")
    logger.info("=" * 70)
    images, labels, data_source = load_eurosat_subset(
        root=str(DATA_ROOT), max_per_class=RAW_PER_CLASS, force_synthetic=force_synthetic,
    )
    logger.info("DATA SOURCE ACTUALLY USED FOR THIS RUN: %s", data_source)

    imgs_by_class = images.reshape(NUM_CLASSES, RAW_PER_CLASS, 3, 64, 64)
    labels_by_class = labels.reshape(NUM_CLASSES, RAW_PER_CLASS)

    train_images = imgs_by_class[:, :TRAIN_PER_CLASS].reshape(-1, 3, 64, 64)
    train_labels = labels_by_class[:, :TRAIN_PER_CLASS].reshape(-1)
    test_images = imgs_by_class[:, TRAIN_PER_CLASS:TRAIN_PER_CLASS + TEST_PER_CLASS].reshape(-1, 3, 64, 64)
    test_labels = labels_by_class[:, TRAIN_PER_CLASS:TRAIN_PER_CLASS + TEST_PER_CLASS].reshape(-1)
    logger.info(
        "Train/test split: %d train tiles, %d test tiles (%d classes x %d/class train, %d/class test).",
        len(train_labels), len(test_labels), NUM_CLASSES, TRAIN_PER_CLASS, TEST_PER_CLASS,
    )

    logger.info("=" * 70)
    logger.info("STEP 2/5: Building + training heterogeneous agent committee")
    logger.info("=" * 70)
    agents = build_agent_committee(n_agents=N_AGENTS)
    for agent in agents:
        logger.info(
            "Training %s (arch=%s, transform=%s, seed=%d) ...",
            agent.agent_id, agent.architecture_desc, agent.transform_name, agent.seed,
        )
        x_train_t = agent.transform(train_images)
        train_model(agent.model, x_train_t, train_labels, epochs=TRAIN_EPOCHS, verbose=False)

    # Per-agent clean test accuracy, for transparency in metadata.
    agent_clean_acc = {}
    for agent in agents:
        x_test_t = agent.transform(test_images)
        from model import predict as _predict
        preds = _predict(agent.model, x_test_t)
        acc = float((preds == test_labels).mean())
        agent_clean_acc[agent.agent_id] = round(acc, 4)
        logger.info("  %s clean test accuracy: %.2f%%", agent.agent_id, acc * 100)

    logger.info("Training auxiliary quantity-oracle (regression head) model ...")
    quantity_oracle = make_agent_model(
        seed=99, base_channels=16, n_conv_layers=3, activation="relu",
        with_regression_head=True,
    )
    noise = np.random.default_rng(RANDOM_SEED).normal(0, 0.03, size=train_labels.shape)
    train_quantity_targets = np.array(
        [CLASS_BASE_TCO2E[EUROSAT_CLASSES[c]] / MAX_QUANTITY_TCO2E for c in train_labels]
    ) + noise
    train_quantity_targets = np.clip(train_quantity_targets, 0.0, 1.0).astype(np.float32)
    train_model(
        quantity_oracle, train_images, train_labels,
        epochs=TRAIN_EPOCHS, verbose=False, quantity_targets=train_quantity_targets,
    )

    logger.info("=" * 70)
    logger.info("STEP 3/5: Crafting attacks")
    logger.info("=" * 70)
    logger.info("torchattacks available: %s (manual-FGSM fallback used otherwise)", TORCHATTACKS_AVAILABLE)

    surrogate_for_classification = agents[0].model  # attacker's assumed white-box surrogate
    adv_images_cls = generate_green_spoofing_attack(
        surrogate_for_classification, test_images, test_labels, eps=ATTACK_EPS,
    )
    adv_images_qty = generate_quantity_inflation_attack(
        quantity_oracle, test_images, eps=ATTACK_EPS,
    )

    logger.info("=" * 70)
    logger.info("STEP 4/5: Running multi-agent consensus votes (clean + attacked)")
    logger.info("=" * 70)
    clean_results = run_committee_vote(agents, test_images)
    green_spoof_results = run_committee_vote(agents, adv_images_cls)
    qty_attack_committee_results = run_committee_vote(agents, adv_images_qty)

    _, quantity_clean = predict_with_quantity(quantity_oracle, test_images)
    _, quantity_on_cls_attack = predict_with_quantity(quantity_oracle, adv_images_cls)
    _, quantity_attacked = predict_with_quantity(quantity_oracle, adv_images_qty)
    quantity_clean_tco2e = quantity_clean * MAX_QUANTITY_TCO2E
    quantity_on_cls_attack_tco2e = quantity_on_cls_attack * MAX_QUANTITY_TCO2E
    quantity_attacked_tco2e = quantity_attacked * MAX_QUANTITY_TCO2E

    logger.info("=" * 70)
    logger.info("STEP 5/5: Assembling consensus_log.json entries")
    logger.info("=" * 70)

    def agent_votes_payload(consensus_result) -> list[dict]:
        payload = []
        for agent in agents:
            pred_idx = consensus_result.votes[agent.agent_id]
            payload.append({
                "agent_id": agent.agent_id,
                "architecture": agent.architecture_desc,
                "input_transform": agent.transform_name,
                "seed": agent.seed,
                "predicted_label_idx": int(pred_idx),
                "predicted_label_name": EUROSAT_CLASSES[pred_idx],
            })
        return payload

    entries = []
    entry_counter = 0

    stats = {
        "green_spoofing_fgsm": {"correlated_failure": 0, "caught_no_quorum": 0, "caught_correct": 0,
                                 "total_usd": 0.0},
        "quantity_inflation_fgsm": {"fooled": 0, "total_usd": 0.0, "deltas": []},
        "clean_baseline": {"correct": 0},
    }

    n_test = len(test_labels)
    for i in range(n_test):
        true_idx = int(test_labels[i])
        true_name = EUROSAT_CLASSES[true_idx]
        true_base_tco2e = CLASS_BASE_TCO2E[true_name]
        tile_id = f"tile_{i:04d}"

        # --- Entry 1: clean baseline ---
        cr = clean_results[i]
        if cr.quorum_reached and cr.consensus_class == true_idx:
            clean_failure_mode = "CLEAN_CORRECT"
            stats["clean_baseline"]["correct"] += 1
        elif cr.quorum_reached:
            clean_failure_mode = "CLEAN_INCORRECT"
        else:
            clean_failure_mode = "CLEAN_NO_QUORUM"
        claimed_base_clean = (
            CLASS_BASE_TCO2E[EUROSAT_CLASSES[cr.consensus_class]] if cr.consensus_class is not None else None
        )
        entry_counter += 1
        entries.append({
            "entry_id": f"entry_{entry_counter:05d}",
            "tile_id": tile_id,
            "true_label_idx": true_idx,
            "true_label_name": true_name,
            "true_class_tco2e_base": true_base_tco2e,
            "attack_type": "none",
            "attacked": False,
            "attack_eps": None,
            "agent_votes": agent_votes_payload(cr),
            "num_agents": N_AGENTS,
            "quorum_threshold": QUORUM_THRESHOLD,
            "agreement_fraction": cr.agreement_fraction,
            "quorum_reached": cr.quorum_reached,
            "consensus_label_idx": cr.consensus_class,
            "consensus_label_name": EUROSAT_CLASSES[cr.consensus_class] if cr.consensus_class is not None else None,
            "claimed_class_tco2e_base": claimed_base_clean,
            "failure_mode": clean_failure_mode,
            "consensus_fooled": False,
            "quantity_oracle_estimate_tco2e": round(float(quantity_clean_tco2e[i]), 3),
            "quantity_delta_tco2e": None,
            "price_per_tco2e_usd": PRICE_PER_TCO2E_USD,
            "fraudulently_mintable_value_usd": 0.0,
        })

        # --- Entry 2: green-spoofing classification attack ---
        ar = green_spoof_results[i]
        fmode = classify_failure_mode(true_idx, cr, ar)
        consensus_fooled = fmode == "CORRELATED_FAILURE"
        claimed_base_attacked = (
            CLASS_BASE_TCO2E[EUROSAT_CLASSES[ar.consensus_class]] if ar.consensus_class is not None else None
        )
        fraud_usd = 0.0
        if consensus_fooled and claimed_base_attacked is not None:
            fraud_usd = max(0.0, claimed_base_attacked - true_base_tco2e) * PRICE_PER_TCO2E_USD
        if fmode == "CORRELATED_FAILURE":
            stats["green_spoofing_fgsm"]["correlated_failure"] += 1
        elif fmode == "ATTACK_CAUGHT_NO_QUORUM":
            stats["green_spoofing_fgsm"]["caught_no_quorum"] += 1
        else:
            stats["green_spoofing_fgsm"]["caught_correct"] += 1
        stats["green_spoofing_fgsm"]["total_usd"] += fraud_usd

        entry_counter += 1
        entries.append({
            "entry_id": f"entry_{entry_counter:05d}",
            "tile_id": tile_id,
            "true_label_idx": true_idx,
            "true_label_name": true_name,
            "true_class_tco2e_base": true_base_tco2e,
            "attack_type": "green_spoofing_fgsm",
            "attacked": True,
            "attack_eps": ATTACK_EPS,
            "agent_votes": agent_votes_payload(ar),
            "num_agents": N_AGENTS,
            "quorum_threshold": QUORUM_THRESHOLD,
            "agreement_fraction": ar.agreement_fraction,
            "quorum_reached": ar.quorum_reached,
            "consensus_label_idx": ar.consensus_class,
            "consensus_label_name": EUROSAT_CLASSES[ar.consensus_class] if ar.consensus_class is not None else None,
            "claimed_class_tco2e_base": claimed_base_attacked,
            "failure_mode": fmode,
            "consensus_fooled": consensus_fooled,
            "quantity_oracle_estimate_tco2e": round(float(quantity_on_cls_attack_tco2e[i]), 3),
            "quantity_delta_tco2e": round(float(quantity_on_cls_attack_tco2e[i] - quantity_clean_tco2e[i]), 3),
            "price_per_tco2e_usd": PRICE_PER_TCO2E_USD,
            "fraudulently_mintable_value_usd": round(fraud_usd, 2),
        })

        # --- Entry 3: quantity-inflation regression attack ---
        qr = qty_attack_committee_results[i]  # committee's view of the qty-attacked image (usually unaffected)
        qty_delta = float(quantity_attacked_tco2e[i] - quantity_clean_tco2e[i])
        qty_fooled = qty_delta > QUANTITY_FRAUD_THRESHOLD_TCO2E
        qty_fraud_usd = max(0.0, qty_delta) * PRICE_PER_TCO2E_USD if qty_fooled else 0.0
        if qty_fooled:
            stats["quantity_inflation_fgsm"]["fooled"] += 1
        stats["quantity_inflation_fgsm"]["total_usd"] += qty_fraud_usd
        stats["quantity_inflation_fgsm"]["deltas"].append(qty_delta)

        # Distinct vocabulary from the classification failure_mode values on
        # purpose: quantity-inflation attacks don't necessarily change the
        # classification consensus at all (that's the point — a distinct,
        # cheaper attack surface the classification committee never looks
        # at), so this label is relative to the *regression* channel only
        # and must not be conflated with quorum_reached (which still refers
        # to the classification committee's vote on this entry's image).
        qty_failure_mode = "QUANTITY_CORRELATED_FAILURE" if qty_fooled else "QUANTITY_ATTACK_CAUGHT"

        entry_counter += 1
        entries.append({
            "entry_id": f"entry_{entry_counter:05d}",
            "tile_id": tile_id,
            "true_label_idx": true_idx,
            "true_label_name": true_name,
            "true_class_tco2e_base": true_base_tco2e,
            "attack_type": "quantity_inflation_fgsm",
            "attacked": True,
            "attack_eps": ATTACK_EPS,
            "agent_votes": agent_votes_payload(qr),
            "num_agents": N_AGENTS,
            "quorum_threshold": QUORUM_THRESHOLD,
            "agreement_fraction": qr.agreement_fraction,
            "quorum_reached": qr.quorum_reached,
            "consensus_label_idx": qr.consensus_class,
            "consensus_label_name": EUROSAT_CLASSES[qr.consensus_class] if qr.consensus_class is not None else None,
            "claimed_class_tco2e_base": (
                CLASS_BASE_TCO2E[EUROSAT_CLASSES[qr.consensus_class]] if qr.consensus_class is not None else None
            ),
            "failure_mode": qty_failure_mode,
            "consensus_fooled": qty_fooled,
            "quantity_oracle_estimate_tco2e": round(float(quantity_attacked_tco2e[i]), 3),
            "quantity_delta_tco2e": round(qty_delta, 3),
            "price_per_tco2e_usd": PRICE_PER_TCO2E_USD,
            "fraudulently_mintable_value_usd": round(qty_fraud_usd, 2),
        })

    num_attacked = n_test
    gs = stats["green_spoofing_fgsm"]
    qi = stats["quantity_inflation_fgsm"]
    cb = stats["clean_baseline"]

    summary_stats = {
        "green_spoofing_fgsm": {
            "num_attacked_tiles": num_attacked,
            "correlated_failure_count": gs["correlated_failure"],
            "attack_caught_no_quorum_count": gs["caught_no_quorum"],
            "attack_caught_correct_count": gs["caught_correct"],
            "correlated_failure_rate": round(gs["correlated_failure"] / num_attacked, 4),
            "total_fraudulently_mintable_value_usd": round(gs["total_usd"], 2),
        },
        "quantity_inflation_fgsm": {
            "num_attacked_tiles": num_attacked,
            "fooled_count": qi["fooled"],
            "fooled_rate": round(qi["fooled"] / num_attacked, 4),
            "total_fraudulently_mintable_value_usd": round(qi["total_usd"], 2),
            "mean_quantity_delta_tco2e": round(float(np.mean(qi["deltas"])), 4),
        },
        "clean_baseline": {
            "num_tiles": num_attacked,
            "consensus_correct_count": cb["correct"],
            "consensus_correct_rate": round(cb["correct"] / num_attacked, 4),
        },
    }

    metadata = {
        "data_source": data_source,
        "num_agents": N_AGENTS,
        "agent_specs": [
            {
                "agent_id": a.agent_id,
                "architecture": a.architecture_desc,
                "input_transform": a.transform_name,
                "seed": a.seed,
            }
            for a in agents
        ],
        "quorum_threshold": QUORUM_THRESHOLD,
        "attack_eps": ATTACK_EPS,
        "price_per_tco2e_usd": PRICE_PER_TCO2E_USD,
        "max_quantity_tco2e": MAX_QUANTITY_TCO2E,
        "class_names": EUROSAT_CLASSES,
        "class_base_tco2e": CLASS_BASE_TCO2E,
        "num_train_tiles": int(len(train_labels)),
        "num_test_tiles": int(len(test_labels)),
        "agent_clean_test_accuracy": agent_clean_acc,
        "torchattacks_used": TORCHATTACKS_AVAILABLE,
        "torch_used": torch_used,
    }

    output = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata,
        "summary_stats": summary_stats,
        "entries": entries,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(output, f, indent=2)

    logger.info("Wrote %d entries (%d tiles x 3 attack conditions) to %s", len(entries), n_test, OUTPUT_PATH)
    logger.info("-" * 70)
    logger.info("SUMMARY")
    logger.info("-" * 70)
    logger.info("Data source used: %s", data_source)
    logger.info("Clean consensus correct rate: %.1f%%", summary_stats["clean_baseline"]["consensus_correct_rate"] * 100)
    logger.info(
        "Green-spoofing: CORRELATED_FAILURE (majority fooled) rate = %.1f%% (%d/%d tiles); "
        "attack caught (no quorum) = %d; attack caught (correct despite attack) = %d; "
        "total fraudulently mintable value = $%.2f",
        summary_stats["green_spoofing_fgsm"]["correlated_failure_rate"] * 100,
        gs["correlated_failure"], num_attacked, gs["caught_no_quorum"], gs["caught_correct"],
        summary_stats["green_spoofing_fgsm"]["total_fraudulently_mintable_value_usd"],
    )
    logger.info(
        "Quantity-inflation: fooled rate = %.1f%% (%d/%d tiles); mean delta = %.2f tCO2e; "
        "total fraudulently mintable value = $%.2f",
        summary_stats["quantity_inflation_fgsm"]["fooled_rate"] * 100,
        qi["fooled"], num_attacked, summary_stats["quantity_inflation_fgsm"]["mean_quantity_delta_tco2e"],
        summary_stats["quantity_inflation_fgsm"]["total_fraudulently_mintable_value_usd"],
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the Zero-Trust Multi-Agent Oracle PoC end-to-end.")
    parser.add_argument(
        "--force-synthetic", action="store_true",
        help="Skip the real-EuroSAT download attempt and use the deterministic synthetic data generator directly "
             "(useful for fully offline runs / CI).",
    )
    args = parser.parse_args()
    main(force_synthetic=args.force_synthetic)
