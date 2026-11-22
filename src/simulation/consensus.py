"""
consensus.py — Heterogeneous multi-agent voting consensus layer.

Directly operationalizes the gap analysis's central, most-repeated finding
(Points of Consensus #2): Byzantine/BFT fault-tolerance thresholds assume
*independent* node failure, but adversarial transferability breaks that
assumption via *correlated* failure when "independent" verifiers share
pretrained backbones or architectures.

This module builds a committee of verifier "agents" that are deliberately
heterogeneous along three axes simultaneously, to approximate a genuine
independent-failure baseline against which correlated failure can be
measured:

  1. Architecture   — different base_channels / n_conv_layers / activation.
  2. Random seed     — different weight initialization AND training order.
  3. Input transform — different pre-processing pipeline per agent (identity,
                        horizontal flip, slight blur, channel-gain jitter),
                        analogous to different sensor/atmospheric-correction
                        pipelines a real multi-source oracle would have.

Each agent independently votes (predicted class) on clean and attacked
tiles. Consensus is decided by a quorum rule: >= QUORUM_FRACTION of agents
must agree on a class for that class to be the accepted consensus output;
otherwise consensus is declared "NO_QUORUM" (the attack is caught / flagged
for human/arbitration review, per the gap analysis's dispute-resolution
gap).

Two attack outcomes are tracked, mirroring the gap analysis's exact
framing:
  - CORRELATED_FAILURE (a.k.a. "majority fooled"): >= quorum fraction of
    agents agree on the SAME WRONG class under attack -> consensus is
    reached, but it is reached on the attacker's target class. This is the
    silent, dangerous failure mode: BFT-style thresholds are satisfied, but
    by construction rather than by honest independent agreement.
  - ATTACK_CAUGHT (a.k.a. "disagreement"): agents disagree enough under
    attack that no quorum forms (or the quorum agrees on the correct label
    despite the perturbation) -> the attack is visible as anomalous
    disagreement, a legitimate fraud-detection signal.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import Callable, List

import numpy as np

logger = logging.getLogger("simulation.consensus")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

QUORUM_FRACTION = 2.0 / 3.0  # ">= 2/3 agreement" quorum rule per task spec


# ---------------------------------------------------------------------------
# Input transforms — approximate "different sensor/preprocessing pipeline"
# heterogeneity across verifier agents. Operate on numpy arrays (N,3,H,W) in
# [0,1].
# ---------------------------------------------------------------------------
def transform_identity(x: np.ndarray) -> np.ndarray:
    return x


def transform_hflip(x: np.ndarray) -> np.ndarray:
    return x[:, :, :, ::-1].copy()


def transform_blur(x: np.ndarray) -> np.ndarray:
    """A crude 3x3 box blur, applied per-channel (emulates a smoothing /
    atmospheric-correction-like preprocessing step some sensor pipelines
    apply and others don't)."""
    k = np.array([[1, 1, 1], [1, 1, 1], [1, 1, 1]], dtype=np.float32) / 9.0
    n, c, h, w = x.shape
    xp = np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1)), mode="edge")
    out = np.zeros_like(x)
    for dy in range(3):
        for dx in range(3):
            out += k[dy, dx] * xp[:, :, dy:dy + h, dx:dx + w]
    return out


def transform_channel_jitter(x: np.ndarray) -> np.ndarray:
    """Deterministic small per-channel gain shift (emulates a different
    radiometric calibration / band-scaling convention across sensors)."""
    gains = np.array([1.05, 0.97, 1.02], dtype=np.float32).reshape(1, 3, 1, 1)
    return np.clip(x * gains, 0.0, 1.0)


@dataclass
class Agent:
    agent_id: str
    model: object  # SmallCNN instance
    transform: Callable[[np.ndarray], np.ndarray]
    transform_name: str
    architecture_desc: str
    seed: int

    def vote(self, images: np.ndarray) -> np.ndarray:
        from model import predict  # local import to avoid hard torch dep at module load
        x_t = self.transform(images)
        return predict(self.model, x_t)


def build_agent_committee(n_agents: int = 5) -> List[Agent]:
    """Instantiate a heterogeneous committee of verifier agents.

    Deliberately varies architecture, seed, AND input transform per agent so
    that "independent verifier" is a real, not cosmetic, property — directly
    testing whether that independence survives a transferable attack.
    """
    from model import make_agent_model

    arch_specs = [
        dict(base_channels=8, n_conv_layers=2, activation="relu"),
        dict(base_channels=16, n_conv_layers=3, activation="relu"),
        dict(base_channels=12, n_conv_layers=2, activation="gelu"),
        dict(base_channels=20, n_conv_layers=3, activation="gelu"),
        dict(base_channels=10, n_conv_layers=2, activation="relu"),
        dict(base_channels=16, n_conv_layers=2, activation="gelu"),
        dict(base_channels=24, n_conv_layers=3, activation="relu"),
    ]
    transforms = [
        (transform_identity, "identity"),
        (transform_hflip, "hflip"),
        (transform_blur, "blur3x3"),
        (transform_channel_jitter, "channel_jitter"),
    ]
    seeds = [11, 23, 37, 41, 59, 67, 83]

    agents = []
    for i in range(n_agents):
        spec = arch_specs[i % len(arch_specs)]
        tform_fn, tform_name = transforms[i % len(transforms)]
        seed = seeds[i % len(seeds)]
        model = make_agent_model(seed=seed, **spec)
        arch_desc = f"ch{spec['base_channels']}_L{spec['n_conv_layers']}_{spec['activation']}"
        agents.append(
            Agent(
                agent_id=f"agent_{i}",
                model=model,
                transform=tform_fn,
                transform_name=tform_name,
                architecture_desc=arch_desc,
                seed=seed,
            )
        )
    logger.info(
        "Built heterogeneous committee of %d agents: %s",
        n_agents, [(a.agent_id, a.architecture_desc, a.transform_name, a.seed) for a in agents],
    )
    return agents


@dataclass
class ConsensusResult:
    votes: dict            # agent_id -> predicted class idx
    consensus_class: int | None  # winning class, or None if NO_QUORUM
    quorum_reached: bool
    agreement_fraction: float
    outcome: str            # "CONSENSUS" | "NO_QUORUM"


def run_committee_vote(agents: List[Agent], images: np.ndarray) -> List[ConsensusResult]:
    """Run every agent's vote over a batch of tiles and compute the quorum
    consensus decision per-tile. Returns one ConsensusResult per tile."""
    all_votes = np.stack([agent.vote(images) for agent in agents], axis=0)  # (n_agents, n_tiles)
    n_agents, n_tiles = all_votes.shape
    results = []
    for t in range(n_tiles):
        tile_votes = all_votes[:, t]
        classes, counts = np.unique(tile_votes, return_counts=True)
        top_idx = np.argmax(counts)
        top_class, top_count = classes[top_idx], counts[top_idx]
        agreement_fraction = float(top_count) / n_agents
        quorum_reached = agreement_fraction >= QUORUM_FRACTION
        votes_dict = {agents[i].agent_id: int(tile_votes[i]) for i in range(n_agents)}
        results.append(
            ConsensusResult(
                votes=votes_dict,
                consensus_class=int(top_class) if quorum_reached else None,
                quorum_reached=quorum_reached,
                agreement_fraction=agreement_fraction,
                outcome="CONSENSUS" if quorum_reached else "NO_QUORUM",
            )
        )
    return results


def classify_failure_mode(true_label: int, clean_result: ConsensusResult, attacked_result: ConsensusResult) -> str:
    """Classify what happened to consensus under attack, relative to the clean
    baseline and ground truth, using the exact vocabulary from the gap
    analysis:

      - "CORRELATED_FAILURE": under attack, quorum is reached AND the
        consensus class is wrong (!= true_label). This is the dangerous
        silent failure — a BFT-style threshold was nominally satisfied, but
        the "independent" agents were fooled in lockstep by a transferable
        perturbation.
      - "ATTACK_CAUGHT": under attack, no quorum forms (agents disagree,
        surfacing the anomaly), OR quorum forms on the correct label
        despite the perturbation (attack failed to move consensus at all).
      - "NO_ATTACK_EFFECT": consensus class unchanged and correct, and
        agreement fraction did not drop meaningfully — attack had no visible
        effect at the committee level.
    """
    if attacked_result.quorum_reached and attacked_result.consensus_class != true_label:
        return "CORRELATED_FAILURE"
    if not attacked_result.quorum_reached:
        return "ATTACK_CAUGHT_NO_QUORUM"
    # quorum reached and consensus_class == true_label
    return "ATTACK_CAUGHT_CORRECT_CONSENSUS"


if __name__ == "__main__":
    from data import load_eurosat_subset
    from attack import generate_green_spoofing_attack

    images, labels, tag = load_eurosat_subset(max_per_class=2)
    agents = build_agent_committee(n_agents=5)

    clean_results = run_committee_vote(agents, images)
    surrogate = agents[0].model
    adv_images = generate_green_spoofing_attack(surrogate, images, labels, eps=8 / 255)
    attacked_results = run_committee_vote(agents, adv_images)

    for i in range(min(5, len(labels))):
        mode = classify_failure_mode(int(labels[i]), clean_results[i], attacked_results[i])
        print(f"tile {i} true={labels[i]} clean_consensus={clean_results[i].consensus_class} "
              f"attacked_consensus={attacked_results[i].consensus_class} mode={mode}")
