from __future__ import annotations

import copy
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.append(str(Path(__file__).resolve().parents[1] / "packages" / "zkp"))
from prove import ProofGenerationError, prove  # noqa: E402
from verify import verify  # noqa: E402

from config import load_config  # noqa: E402

ALPHAS = (0.4, 0.3, 0.3)
EPS = 0.3
VICTIM_REAL, VICTIM_HAT = [0.80, 0.78, 0.82], [0.80, 0.80, 0.80]
CHEATER_REAL, CHEATER_HAT = [0.10, 0.10, 0.10], [0.90, 0.90, 0.90]

GATE1, GATE2, PASSED = "blocked: no proof attached", "blocked: verification failed", "ACCEPTED as candidate"
OUTCOME_COLOR = {GATE1: "#1D9E75", GATE2: "#4C8FBF", PASSED: "#D14D57"}


def _submit(proof, public) -> str:
    """Mirrors the coordinator's two gates in submit_readiness."""
    if proof is None:
        return GATE1
    return PASSED if verify(proof, public)["valid"] else GATE2


def run_attacks() -> list[tuple[str, str, bool]]:
    """Each strategy a cheater could use once it cannot honestly prove."""
    victim = prove(VICTIM_REAL, VICTIM_HAT, ALPHAS, EPS)

    try:
        prove(CHEATER_REAL, CHEATER_HAT, ALPHAS, EPS)
        raise SystemExit("cheater managed an honest proof — check the scenario constants")
    except ProofGenerationError:
        pass

    tampered = copy.deepcopy(victim["proof"])
    tampered["pi_a"][0] = "123456789"

    relabelled = list(victim["public"])
    relabelled[1] = relabelled[2] = relabelled[3] = "900"  # rewrite S_hat to the cheater's own

    cases = [
        ("claim ready,\nattach nothing", None, None),
        ("tamper with the\nproof bytes", tampered, victim["public"]),
        ("reuse a proof but\nrelabel it to own S_hat", victim["proof"], relabelled),
        ("replay another student's\nproof verbatim", victim["proof"], victim["public"]),
    ]
    out = []
    for name, pr, pub in cases:
        outcome = _submit(pr, pub)
        counted = pr is not None  # only submissions that reach gate 2 land in the success-rate denominator
        out.append((name, outcome, counted))
    return out


def plot(results, out_path: Path) -> None:
    names = [r[0] for r in results]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for i, (name, outcome, counted) in enumerate(results):
        ax.barh(i, 1, color=OUTCOME_COLOR[outcome])
        ax.text(0.02, i, outcome, va="center", fontsize=10, color="white", fontweight="bold")
        ax.text(1.02, i,
                "counted in ZKP success rate" if counted else "never reaches the success-rate denominator",
                va="center", fontsize=8,
                color="#333333" if counted else "#999999")
    ax.set_yticks(range(len(names)), names, fontsize=9)
    ax.set_xlim(0, 2.4)
    ax.set_xticks([])
    ax.set_title("What happens to each cheating strategy at the coordinator's two gates")
    fig.suptitle("Replaying another student's proof passes — the proof is never bound to who submits it")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    cfg = load_config()
    results = run_attacks()
    for name, outcome, counted in results:
        print(f"{name.replace(chr(10), ' '):45s} -> {outcome:30s} counted={counted}")
    out_dir = Path(cfg.results_dir) / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    plot(results, out_dir / "attack_analysis.png")
    print(f"wrote {out_dir / 'attack_analysis.png'}")
