"""
agent_consensus.py — minimal reference implementation of the ZT-MAOF core mechanic.

Three architecturally-distinct PyTorch models independently classify a dummy
satellite tensor, an FGSM perturbation is crafted against one model and
evaluated for transfer, and a weighted-voting consensus function combines all
three verdicts. This is a small, self-contained teaching/demo script — it uses
a random dummy tensor rather than real EuroSAT imagery, and untrained models
(random init) rather than a trained committee. For the full pipeline running
against real downloaded EuroSAT data with a trained 5-agent committee, see
src/simulation/run_simulation.py.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

try:
    import torchattacks
    HAVE_TORCHATTACKS = True
except ImportError:
    HAVE_TORCHATTACKS = False

NUM_CLASSES = 10
IMG_SIZE = 64
IN_CHANNELS = 13  # matches EuroSAT's 13-band Sentinel-2 tensor shape

torch.manual_seed(0)


class ModelA_SmallCNN(nn.Module):
    """2-layer CNN, ReLU."""

    def __init__(self, in_channels=IN_CHANNELS, num_classes=NUM_CLASSES):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, 8, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(8, 16, kernel_size=3, padding=1)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Linear(16, num_classes)

    def forward(self, x):
        x = F.relu(self.conv1(x))
        x = F.max_pool2d(x, 2)
        x = F.relu(self.conv2(x))
        x = self.pool(x).flatten(1)
        return self.fc(x)


class ModelB_DeeperCNN(nn.Module):
    """3-layer CNN, GELU, wider channels — architecturally distinct from A."""

    def __init__(self, in_channels=IN_CHANNELS, num_classes=NUM_CLASSES):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, 12, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(12, 24, kernel_size=3, padding=1)
        self.conv3 = nn.Conv2d(24, 32, kernel_size=3, padding=1)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Linear(32, num_classes)

    def forward(self, x):
        x = F.gelu(self.conv1(x))
        x = F.max_pool2d(x, 2)
        x = F.gelu(self.conv2(x))
        x = F.max_pool2d(x, 2)
        x = F.gelu(self.conv3(x))
        x = self.pool(x).flatten(1)
        return self.fc(x)


class ModelC_StridedCNN(nn.Module):
    """Strided-conv (no pooling) CNN with a wider final layer — a third,
    distinct architecture family, standing in for an edge/mobile-style agent."""

    def __init__(self, in_channels=IN_CHANNELS, num_classes=NUM_CLASSES):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, 10, kernel_size=5, stride=2, padding=2)
        self.conv2 = nn.Conv2d(10, 20, kernel_size=3, stride=2, padding=1)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Linear(20, num_classes)

    def forward(self, x):
        x = F.relu(self.conv1(x))
        x = F.relu(self.conv2(x))
        x = self.pool(x).flatten(1)
        return self.fc(x)


def manual_fgsm(model, x, y, eps):
    """3-line FGSM fallback, used only if torchattacks isn't installed."""
    x = x.clone().detach().requires_grad_(True)
    loss = F.cross_entropy(model(x), y)
    grad = torch.autograd.grad(loss, x)[0]
    return torch.clamp(x + eps * grad.sign(), 0, 1).detach()


def craft_fgsm(model, x, y, eps=0.03):
    if HAVE_TORCHATTACKS:
        attack = torchattacks.FGSM(model, eps=eps)
        return attack(x, y)
    return manual_fgsm(model, x, y, eps)


def weighted_vote(logits_list, weights):
    """Combine each agent's softmax distribution, weighted, and return the
    consensus class plus the per-agent argmax (for disagreement inspection)."""
    assert len(logits_list) == len(weights)
    weights = torch.tensor(weights, dtype=torch.float32)
    weights = weights / weights.sum()

    per_agent_pred = [logits.argmax(dim=1) for logits in logits_list]
    weighted_probs = sum(
        w * F.softmax(logits, dim=1) for w, logits in zip(weights, logits_list)
    )
    consensus_pred = weighted_probs.argmax(dim=1)
    agreement_fraction = torch.stack(
        [pred == consensus_pred for pred in per_agent_pred]
    ).float().mean(dim=0)
    return consensus_pred, per_agent_pred, agreement_fraction


def main():
    print(f"torchattacks available: {HAVE_TORCHATTACKS}")

    models = [ModelA_SmallCNN(), ModelB_DeeperCNN(), ModelC_StridedCNN()]
    weights = [1.0, 1.0, 1.0]  # equal-weight quorum; adjust to trust specific agents more
    for m in models:
        m.eval()

    batch_size = 4
    dummy_tile = torch.rand(batch_size, IN_CHANNELS, IMG_SIZE, IMG_SIZE)
    dummy_labels = torch.randint(0, NUM_CLASSES, (batch_size,))

    print("\n=== Clean tile ===")
    clean_logits = [m(dummy_tile) for m in models]
    consensus_clean, per_agent_clean, agree_clean = weighted_vote(clean_logits, weights)
    print("Per-agent predictions:", [p.tolist() for p in per_agent_clean])
    print("Weighted consensus:   ", consensus_clean.tolist())
    print("Agreement fraction:   ", [round(a, 2) for a in agree_clean.tolist()])

    print("\n=== FGSM-perturbed tile (crafted against Model A) ===")
    x_adv = craft_fgsm(models[0], dummy_tile, dummy_labels, eps=0.05)
    adv_logits = [m(x_adv) for m in models]
    consensus_adv, per_agent_adv, agree_adv = weighted_vote(adv_logits, weights)
    print("Per-agent predictions:", [p.tolist() for p in per_agent_adv])
    print("Weighted consensus:   ", consensus_adv.tolist())
    print("Agreement fraction:   ", [round(a, 2) for a in agree_adv.tolist()])

    flipped = (consensus_clean != consensus_adv)
    print(f"\nConsensus flipped by the attack on {flipped.sum().item()}/{batch_size} tiles.")
    print("(Random-init, untrained models: this demonstrates the MECHANIC — attack "
          "crafted against one agent, voted on by all three — not a robustness result. "
          "For trained-model results on real imagery, see src/simulation/.)")


if __name__ == "__main__":
    main()
