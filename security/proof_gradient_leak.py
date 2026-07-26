"""Finding 13 — the weight update ΔW reveals S_real, breaking the spec's core
privacy promise.

The spec states the device state "هرگز به Coordinator ارسال نمی‌شود" and that a
student returns only ΔW. But ΔW is a *function* of S_real. For the first Linear
layer, grad_W1[j,:] = grad_b1[j] · x, so dividing one row of ΔW1 by the matching
entry of Δb1 returns the input itself — no optimisation, no guessing.

Exact whenever the local history holds a single sample, which is precisely every
student's first selected session.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1] / "packages" / "fl"))
from model import new_weights  # noqa: E402
from training import train_local  # noqa: E402

OUT = Path(__file__).resolve().parent / "figures"
HISTORY_SIZES = [1, 2, 3, 5, 10, 20]
TRIALS = 60


def invert(delta):
    """Recover the training input from the submitted weight delta."""
    w1 = delta["net.0.weight"].numpy()
    b1 = delta["net.0.bias"].numpy()
    j = int(np.argmax(np.abs(b1)))  # pick the most active hidden unit
    return w1[j] / b1[j]


def sweep():
    g = new_weights(seed=42)
    rows = []
    for n in HISTORY_SIZES:
        errs = []
        for t in range(TRIALS):
            rng = np.random.default_rng(1000 + t)
            hist = rng.uniform(0.05, 0.95, size=(n, 3))
            Y = rng.integers(0, 2, size=n).tolist()
            delta = train_local(g, hist.tolist(), Y, epochs=2, lr=0.3)
            rec = invert(delta)
            target = hist[0] if n == 1 else hist.mean(axis=0)
            errs.append(float(np.max(np.abs(target - rec))))
        rows.append({"n": n, "errs": np.array(errs)})
    return rows


def single_demo():
    g = new_weights(seed=42)
    secret = np.array([0.83, 0.17, 0.62])
    delta = train_local(g, [secret.tolist()], [1], epochs=2, lr=0.3)
    return secret, invert(delta)


def plot(rows, secret, recovered):
    OUT.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    labels = ["E (energy)", "Q (network)", "D (stability)"]
    x = np.arange(3)
    ax1.bar(x - 0.2, secret, width=0.4, label="true S_real (never sent)", color="#1D9E75")
    ax1.bar(x + 0.2, recovered, width=0.4, label="recovered from ΔW", color="#D14D57")
    for i, (s, r) in enumerate(zip(secret, recovered)):
        ax1.text(i - 0.2, s + 0.02, f"{s:.3f}", ha="center", fontsize=8)
        ax1.text(i + 0.2, r + 0.02, f"{r:.3f}", ha="center", fontsize=8)
    ax1.set_xticks(x, labels)
    ax1.set_ylim(0, 1.05)
    ax1.set_ylabel("component value")
    err = float(np.max(np.abs(secret - recovered)))
    ax1.set_title(f"First selected session — exact recovery (max error {err:.1e})")
    ax1.legend(fontsize=8)

    data = [r["errs"] for r in rows]
    bp = ax2.boxplot(data, tick_labels=[str(r["n"]) for r in rows], patch_artist=True)
    for patch, r in zip(bp["boxes"], rows):
        patch.set_facecolor("#D14D57" if r["errs"].mean() < 0.05 else "#B0B0B0")
        patch.set_alpha(0.75)
    for median in bp["medians"]:
        median.set_color("black")
    ax2.set_yscale("log")
    ax2.set_xlabel("samples in the student's local history")
    ax2.set_ylabel("max abs reconstruction error (log)")
    ax2.set_title(f"Leakage vs history size ({TRIALS} trials each)")
    ax2.grid(True, axis="y", alpha=0.3)

    fig.suptitle("Gradient leakage: sending only ΔW does not keep S_real private")
    fig.tight_layout()
    fig.savefig(OUT / "gradient_leak.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    secret, recovered = single_demo()
    print("true S_real :", np.round(secret, 4).tolist())
    print("recovered   :", np.round(recovered, 4).tolist())
    print(f"max error   : {np.max(np.abs(secret - recovered)):.2e}\n")

    rows = sweep()
    print(f"{'history':>8} {'median err':>12} {'worst err':>12}")
    for r in rows:
        print(f"{r['n']:>8} {np.median(r['errs']):>12.2e} {r['errs'].max():>12.2e}")
    plot(rows, secret, recovered)
    print(f"\nwrote {OUT / 'gradient_leak.png'}")
