"""Offline replay: what would the ZKP success rate look like if a cheater's
empty (no-proof) claim were counted as a *failed* verification instead of
being rejected one gate earlier?

Does not touch any live service. It reconstructs, purely from the recorded
seeds + the actual logged outcomes (selected/present per session), the two
things needed to know who was honestly ready each session:
  - S_real per session: deterministic replay of population.py + environment.py
    with the simulator's own seed. Every scenario consumes the identical
    number of RNG draws per session (100 for S_real + exactly K=20 for
    is_online, since K is always 20 in the logs), so the stream position is
    identical across scenarios -> S_real is the same trajectory in all three.
  - S_hat per session: deterministic replay of the coordinator's own update
    rule, seeded the same way, driven by the *actual* selected/present
    columns already written to sessions_*.csv.

Self-checks before trusting any of it: recomputed mean_prediction_error and
cheat_attempts must match the logged values almost exactly.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from config import load_config
from environment import prediction_error, sample_real_state
from population import build_population

# no_zkp never calls zkp_verify at all (coordinator_service.submit_readiness short-circuits
# when require_zkp is False) -- there is no gate 2 there, so a "verification success rate"
# is undefined for it, not just uncounted. Only the two ZKP-enabled scenarios belong here.
SCENARIOS = ["proposed", "random"]
COLORS = {"proposed": "#1D9E75", "random": "#534AB7", "no_zkp": "#D14D57"}


def _coordinator_cfg():
    with open(Path(__file__).resolve().parents[1] / "coordinator" / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def replay(cfg, coord_cfg, scenario: str, results_dir: str):
    sessions = pd.read_csv(Path(results_dir) / f"sessions_{scenario}.csv")
    metrics = pd.read_csv(Path(results_dir) / f"metrics_{scenario}.csv")

    sim_rng = np.random.default_rng(cfg.seed)
    students = build_population(cfg, sim_rng)
    cheater = {s.student_id: s.is_cheater for s in students}

    coord_rng = np.random.default_rng(coord_cfg["seed"])
    s_hat = {s.student_id: coord_rng.uniform(0.0, 1.0, size=3) for s in students}  # registration order 0..99
    eta = coord_cfg["s_hat"]["eta"]

    rows = []
    for _, row in sessions.iterrows():
        s_real = {s.student_id: sample_real_state(s, cfg.noise_sigma, sim_rng) for s in students}
        for _ in range(20):  # K is always 20 in these logs -> keep the RNG stream in sync with is_online()
            sim_rng.random()

        errors = {sid: prediction_error(s_real[sid], s_hat[sid], cfg.alphas) for sid in s_hat}
        mean_err_replay = float(np.mean(list(errors.values())))

        honest_ready = sum(1 for sid, e in errors.items() if not cheater[sid] and e < cfg.epsilon_max)
        cheat_attempt_replay = sum(1 for sid, e in errors.items() if cheater[sid] and e >= cfg.epsilon_max)

        selected = [int(x) for x in str(row["selected"]).split(";") if x]
        present = {int(x) for x in str(row["present"]).split(";") if x and x != "nan"}
        for sid in selected:
            y = 1 if sid in present else 0
            s = s_hat[sid]
            s_hat[sid] = s + eta * (1.0 - s) if y == 1 else s - eta * s
            s_hat[sid] = np.clip(s_hat[sid], 0.0, 1.0)

        rows.append({
            "session": row["session"],
            "honest_ready": honest_ready,
            "cheat_attempt_replay": cheat_attempt_replay,
            "mean_err_replay": mean_err_replay,
            "mean_err_logged": metrics.loc[metrics["session"] == row["session"], "mean_prediction_error"].iloc[0],
            "cheat_attempts_logged": metrics.loc[metrics["session"] == row["session"], "cheat_attempts"].iloc[0],
        })
    return pd.DataFrame(rows)


def main():
    cfg = load_config()
    coord_cfg = _coordinator_cfg()
    replayed = {sc: replay(cfg, coord_cfg, sc, cfg.results_dir) for sc in SCENARIOS}

    print("=== validation: replay vs logged ===")
    for sc, df in replayed.items():
        err_diff = (df["mean_err_replay"] - df["mean_err_logged"]).abs().max()
        cheat_diff = (df["cheat_attempt_replay"] - df["cheat_attempts_logged"]).abs().max()
        print(f"{sc:9s} max|mean_err replay-logged|={err_diff:.6f}   "
              f"max|cheat_attempts replay-logged|={cheat_diff}")

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for sc, df in replayed.items():
        actual = np.ones(len(df))
        counterfactual = df["honest_ready"] / (df["honest_ready"] + df["cheat_attempts_logged"])
        ax.plot(df["session"], actual, color=COLORS[sc], linestyle="--", linewidth=1.3, alpha=0.55)
        ax.plot(df["session"], counterfactual, color=COLORS[sc], linewidth=2.2,
                label=f"{sc} (mean {counterfactual.mean():.3f})")
    ax.set_ylim(0, 1.08)
    ax.set_xlabel("session")
    ax.set_ylabel("ZKP verification success rate")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=9, loc="lower right")
    ax.text(0.02, 0.03, "dashed = actual logged rate (always 1.0); solid = counterfactual",
            transform=ax.transAxes, fontsize=8, color="#555555")
    fig.tight_layout()
    out = Path(cfg.results_dir) / "figures" / "zkp_rate_counterfactual.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"\nwrote {out}")

    print("\n=== counterfactual means ===")
    for sc, df in replayed.items():
        cf = df["honest_ready"] / (df["honest_ready"] + df["cheat_attempts_logged"])
        print(f"{sc:9s} actual=1.000  counterfactual_mean={cf.mean():.4f}  "
              f"min={cf.min():.4f}  honest_ready(avg)={df['honest_ready'].mean():.1f}")


if __name__ == "__main__":
    main()
