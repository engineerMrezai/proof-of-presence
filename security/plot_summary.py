"""One overview figure: what each layer of the spec's threat model actually covers."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent / "figures"

# (attack, which spec mechanism is supposed to stop it, outcome)
ROWS = [
    ("Claim ready without meeting e_i < ε", "ZKP", "blocked"),
    ("Forge / tamper with a proof", "ZKP", "blocked"),
    ("Sign the challenge as another student", "signature", "blocked"),
    ("Replay another student's valid proof", "ZKP", "succeeds"),
    ("Prove against a fabricated S_real", "ZKP", "succeeds"),
    ("Poison the global model via ΔW", "— none —", "succeeds"),
    ("Reconstruct S_real from ΔW", "— none —", "succeeds"),
    ("Front-run submitResponse, lock a student out", "— none —", "succeeds"),
    ("Sign the challenge while absent", "— none —", "succeeds"),
    ("Coordinator rigs the selection", "— none —", "succeeds"),
]
COLOR = {"blocked": "#1D9E75", "succeeds": "#D14D57"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12, 6))
    ys = range(len(ROWS))
    for y, (attack, mech, outcome) in zip(ys, ROWS):
        ax.barh(y, 1, color=COLOR[outcome], alpha=0.9)
        ax.text(0.02, y, attack, va="center", fontsize=9.5, color="white", fontweight="bold")
        ax.text(1.03, y, f"defence: {mech}", va="center", fontsize=8.5, color="#333333")
        ax.text(1.62, y, outcome.upper(), va="center", fontsize=9, fontweight="bold",
                color=COLOR[outcome])
    ax.set_yticks([])
    ax.set_xticks([])
    ax.set_xlim(0, 2.0)
    ax.invert_yaxis()
    for s in ax.spines.values():
        s.set_visible(False)
    n_bad = sum(1 for *_, o in ROWS if o == "succeeds")
    ax.set_title(f"The spec defends the readiness claim well and almost nothing else "
                 f"— {n_bad} of {len(ROWS)} attacks succeed", fontsize=12, pad=16)
    fig.tight_layout()
    fig.savefig(OUT / "threat_coverage.png", dpi=130)
    plt.close(fig)
    print(f"wrote {OUT / 'threat_coverage.png'}")


if __name__ == "__main__":
    main()
