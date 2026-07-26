"""Before/after figures for the five fixes implemented on this branch."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "packages" / "fl"))

from aggregation import apply_delta, fedavg  # noqa: E402
from inference import predict  # noqa: E402
from model import new_weights  # noqa: E402
from training import train_local  # noqa: E402

OUT = Path(__file__).resolve().parent / "figures"
GREEN, RED = "#1D9E75", "#D14D57"


def poisoning_panel(ax_acc, ax_shift):
    """30 federated rounds, one of 20 clients turns malicious at round 15."""
    K, ROUNDS, ATTACK = 20, 30, 15

    def run(defended, attack_scale):
        rng = np.random.default_rng(0)
        Xt = rng.uniform(0, 1, size=(500, 3))
        Yt = (Xt.mean(axis=1) > 0.5).astype(int)
        w = new_weights(seed=42)
        accs = []
        for rnd in range(ROUNDS):
            ds = []
            for _ in range(K - 1):
                X = rng.uniform(0, 1, size=(25, 3))
                Y = (X.mean(axis=1) > 0.5).astype(int)
                ds.append(train_local(w, X, Y, epochs=2, lr=0.3))
            X = rng.uniform(0, 1, size=(25, 3))
            Y = (X.mean(axis=1) > 0.5).astype(int)
            last = train_local(w, X, Y, epochs=2, lr=0.3)
            if attack_scale and rnd >= ATTACK:
                last = {k: -v * attack_scale for k, v in last.items()}
            ds.append(last)
            avg = fedavg(ds, max_norm=1.0, robust=True) if defended else fedavg(ds)
            w = apply_delta(w, avg)
            accs.append(float(np.mean((predict(w, Xt) >= 0.5).astype(int) == Yt)))
        return accs

    ax_acc.plot(run(False, 0), color="#9aa0a6", linestyle=":", linewidth=1.8, label="no attacker (plain)")
    ax_acc.plot(run(False, 1000), color=RED, linewidth=2.2, label="attacker, plain FedAvg")
    ax_acc.plot(run(True, 1000), color=GREEN, linewidth=2.2, label="attacker, clip + median")
    ax_acc.axvline(ATTACK, color="#555", linestyle="--", linewidth=1.1)
    ax_acc.text(ATTACK + 0.4, 0.52, "attack starts", fontsize=8, color="#555", rotation=90)
    ax_acc.set_xlabel("federated round")
    ax_acc.set_ylabel("global-model accuracy")
    ax_acc.set_title("Fix 5 — one malicious client out of 20")
    ax_acc.grid(True, alpha=0.3)
    ax_acc.legend(fontsize=8, loc="lower left")

    # how far a single attacker can drag the model, per attack strength
    rng = np.random.default_rng(0)
    g = new_weights(seed=42)
    honest = []
    for _ in range(19):
        X = rng.uniform(0, 1, size=(25, 3))
        Y = (X.mean(axis=1) > 0.5).astype(int)
        honest.append(train_local(g, X, Y, epochs=2, lr=0.3))
    Xt = rng.uniform(0, 1, size=(500, 3))
    scales = [1, 10, 100, 1000]

    def shift(defended, s):
        evil = {k: -v * s for k, v in honest[0].items()}
        kw = dict(max_norm=1.0, robust=True) if defended else {}
        a = predict(apply_delta(g, fedavg(honest + [evil], **kw)), Xt)
        b = predict(apply_delta(g, fedavg(honest, **kw)), Xt)
        return float(np.max(np.abs(a - b)))

    x = np.arange(len(scales))
    ax_shift.bar(x - 0.2, [shift(False, s) for s in scales], width=0.4, color=RED, label="plain FedAvg")
    ax_shift.bar(x + 0.2, [shift(True, s) for s in scales], width=0.4, color=GREEN, label="clip + median")
    ax_shift.set_xticks(x, [f"x{s}" for s in scales])
    ax_shift.set_yscale("log")
    ax_shift.set_xlabel("attacker's ΔW scale")
    ax_shift.set_ylabel("max shift in P(attend)  (log)")
    ax_shift.set_title("How far one client can drag the model")
    ax_shift.grid(True, axis="y", alpha=0.3)
    ax_shift.legend(fontsize=8)


def leak_panel(ax):
    """Reconstruction error of S_real from the submitted ΔW, with and without DP."""
    g = new_weights(seed=42)
    secret = np.array([0.83, 0.17, 0.62])

    def invert(d):
        w1, b1 = d["net.0.weight"].numpy(), d["net.0.bias"].numpy()
        j = int(np.argmax(np.abs(b1)))
        return w1[j] / b1[j]

    plain, noisy = [], []
    for t in range(40):
        torch.manual_seed(t)
        plain.append(float(np.max(np.abs(secret - invert(
            train_local(g, [secret.tolist()], [1], epochs=2, lr=0.3))))))
        noisy.append(float(np.max(np.abs(secret - invert(
            train_local(g, [secret.tolist()], [1], epochs=2, lr=0.3, clip_norm=1.0, noise_std=0.01))))))

    bp = ax.boxplot([plain, noisy], tick_labels=["ΔW as the spec sends it", "ΔW with clip + DP noise"],
                    patch_artist=True)
    for patch, c in zip(bp["boxes"], [RED, GREEN]):
        patch.set_facecolor(c)
        patch.set_alpha(0.75)
    for m in bp["medians"]:
        m.set_color("black")
    ax.set_yscale("log")
    ax.axhline(0.1, color="#555", linestyle="--", linewidth=1.1)
    ax.text(2.45, 0.11, "usable\nreconstruction\nbelow this", fontsize=7, color="#555", ha="right")
    ax.set_ylabel("reconstruction error of S_real (log)")
    ax.set_title("Fix 6 — gradient inversion, 40 trials")
    ax.grid(True, axis="y", alpha=0.3)


def binding_panel(ax):
    """Which attacks the chain/ZKP binding fixes now reject."""
    rows = [
        ("forged signature\nsubmitted for a student", 1, 0),
        ("another student's signature\nreplayed into your slot", 1, 0),
        ("another student's ZKP proof\nreplayed verbatim", 1, 0),
        ("your own genuine\nsignature + proof", 1, 1),
    ]
    y = np.arange(len(rows))
    ax.barh(y - 0.2, [r[1] for r in rows], height=0.4, color=RED, label="before (spec design)")
    ax.barh(y + 0.2, [r[2] for r in rows], height=0.4, color=GREEN, label="after (this branch)")
    ax.set_yticks(y, [r[0] for r in rows], fontsize=8)
    ax.set_xticks([0, 1], ["rejected", "accepted"])
    ax.set_xlim(0, 1.35)
    ax.set_title("Fixes 1-3 — what the system now accepts")
    ax.legend(fontsize=8, loc="lower right")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    poisoning_panel(axes[0][0], axes[0][1])
    leak_panel(axes[1][0])
    binding_panel(axes[1][1])
    fig.suptitle("Bonus phase — the five architecture bugs, before and after the fix", fontsize=13)
    fig.tight_layout()
    fig.savefig(OUT / "fixes.png", dpi=130)
    plt.close(fig)
    print(f"wrote {OUT / 'fixes.png'}")
