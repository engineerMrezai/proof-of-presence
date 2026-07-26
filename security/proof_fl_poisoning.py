"""Finding 12 — model poisoning: the coordinator accepts any ΔW unconditionally.

The spec mandates plain FedAvg ("با فرمول FedAvg وزن‌های دریافتی را میانگین‌گیری کرده")
with no bound, clipping or robust aggregator, so a single participant can steer the
global model arbitrarily. Nothing in the ZKP or signature layer touches this: the
attacker here is a legitimately selected, ZKP-valid, genuinely present student.

Run: 30 federated rounds, K=20 students each. An honest run is compared against
runs where exactly one of the 20 turns malicious at round 15.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1] / "packages" / "fl"))
from aggregation import apply_delta, fedavg  # noqa: E402
from inference import predict  # noqa: E402
from model import new_weights  # noqa: E402
from training import train_local  # noqa: E402

K = 20
ROUNDS = 30
ATTACK_ROUND = 15
SCALES = [10, 100, 1000]
OUT = Path(__file__).resolve().parent / "figures"


def make_testset(rng, n=600):
    X = rng.uniform(0, 1, size=(n, 3))
    Y = (X.mean(axis=1) > 0.5).astype(int)
    return X, Y


def federated_run(attack_scale, seed=0):
    """One full FL run. attack_scale=None -> fully honest."""
    rng = np.random.default_rng(seed)
    Xt, Yt = make_testset(rng)
    weights = new_weights(seed=42)

    accs, ranges = [], []
    for rnd in range(ROUNDS):
        deltas = []
        for _ in range(K - 1):
            X = rng.uniform(0, 1, size=(25, 3))
            Y = (X.mean(axis=1) > 0.5).astype(int)
            deltas.append(train_local(weights, X, Y, epochs=2, lr=0.3))

        X = rng.uniform(0, 1, size=(25, 3))
        Y = (X.mean(axis=1) > 0.5).astype(int)
        last = train_local(weights, X, Y, epochs=2, lr=0.3)
        if attack_scale is not None and rnd >= ATTACK_ROUND:
            last = {k: -v * attack_scale for k, v in last.items()}
        deltas.append(last)

        weights = apply_delta(weights, fedavg(deltas))
        out = predict(weights, Xt)
        accs.append(float(np.mean((out >= 0.5).astype(int) == Yt)))
        ranges.append((float(out.min()), float(out.max())))
    return accs, ranges


def plot(honest, attacked):
    OUT.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    ax1.plot(honest[0], color="#1D9E75", linewidth=2.4, label="all 20 honest")
    palette = ["#E4A14B", "#D14D57", "#7A1F27"]
    for (scale, (accs, _)), c in zip(attacked.items(), palette):
        ax1.plot(accs, color=c, linewidth=1.9, label=f"19 honest + 1 attacker (x{scale})")
    ax1.axvline(ATTACK_ROUND, color="#555555", linestyle="--", linewidth=1.2)
    ax1.text(ATTACK_ROUND + 0.4, 0.52, "attack starts", fontsize=8, color="#555555", rotation=90)
    ax1.axhline(0.5, color="#999999", linestyle=":", linewidth=1)
    ax1.set_xlabel("federated round")
    ax1.set_ylabel("global-model accuracy")
    ax1.set_title("One malicious participant out of 20")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8, loc="lower left")

    hl = [r[0] for r in honest[1]]
    hh = [r[1] for r in honest[1]]
    ax2.fill_between(range(ROUNDS), hl, hh, color="#1D9E75", alpha=0.35, label="honest P(attend) span")
    worst = attacked[max(attacked)][1]
    al = [r[0] for r in worst]
    ah = [r[1] for r in worst]
    ax2.fill_between(range(ROUNDS), al, ah, color="#D14D57", alpha=0.35,
                     label=f"attacked (x{max(attacked)}) P(attend) span")
    ax2.axvline(ATTACK_ROUND, color="#555555", linestyle="--", linewidth=1.2)
    ax2.axhline(0.5, color="#999999", linestyle=":", linewidth=1)
    ax2.set_xlabel("federated round")
    ax2.set_ylabel("P(attend) across the test set")
    ax2.set_title("Every prediction is pushed to one side of the threshold")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=8)

    fig.suptitle("Model poisoning: plain FedAvg has no defence — ZKP and signatures do not protect ΔW")
    fig.tight_layout()
    fig.savefig(OUT / "poisoning.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    honest = federated_run(None)
    attacked = {s: federated_run(s) for s in SCALES}

    print(f"honest      : final accuracy {honest[0][-1]:.3f}   "
          f"P(attend) range [{honest[1][-1][0]:.3f}, {honest[1][-1][1]:.3f}]")
    for s, (accs, rngs) in attacked.items():
        print(f"attacker x{s:<5}: final accuracy {accs[-1]:.3f}   "
              f"P(attend) range [{rngs[-1][0]:.3f}, {rngs[-1][1]:.3f}]")
    plot(honest, attacked)
    print(f"\nwrote {OUT / 'poisoning.png'}")
