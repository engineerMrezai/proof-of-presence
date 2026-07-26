from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import load_config

SCENARIOS = ["proposed", "random", "no_zkp"]
COLORS = {"proposed": "#1D9E75", "random": "#534AB7", "no_zkp": "#D14D57"}
METRICS = [
    ("selection_precision", "Selection Precision"),
    ("mean_prediction_error", "Mean Prediction Error"),
    ("fl_accuracy", "FL Accuracy"),
    ("zkp_success_rate", "ZKP Verification Success Rate"),
    ("zkp_avg_prove_ms", "ZKP Proof Generation Time (ms)"),
    ("zkp_avg_verify_ms", "ZKP Verification Time (ms)"),
    ("gas_total", "Gas per Session"),
    ("wall_clock_ms", "Wall-clock Time (ms)"),
    ("cheats_accepted", "Fraudulent Claims Accepted"),
]
GAS_PARTS = [
    ("start_session", "startSession (fixed)", "#4C9F70"),
    ("submit_responses", "submitResponse x K (scales)", "#E4A14B"),
    ("close_session", "closeSession (fixed)", "#7E6BC4"),
]


def _load(results_dir: str) -> dict[str, pd.DataFrame]:
    out = {}
    for sc in SCENARIOS:
        p = Path(results_dir) / f"metrics_{sc}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p)
        zkp_p = Path(results_dir) / f"zkp_logs_{sc}.csv"
        if zkp_p.exists():
            df = df.merge(pd.read_csv(zkp_p)[["session", "zkp_avg_prove_ms"]], on="session", how="left")
        out[sc] = df
    return out


def selection_precision_chart(data, out_dir: Path) -> None:
    """Raw per-session precision is too noisy to compare (K=20 quantises it to 0.05
    steps), so show the distribution of the 40 sessions per scenario instead."""
    names = list(data)
    fig, ax = plt.subplots(figsize=(8, 5.5))
    bp = ax.boxplot([data[sc]["selection_precision"] for sc in names], tick_labels=names,
                    patch_artist=True, showmeans=True,
                    meanprops={"marker": "D", "markerfacecolor": "white", "markeredgecolor": "black"})
    for patch, sc in zip(bp["boxes"], names):
        patch.set_facecolor(COLORS[sc])
        patch.set_alpha(0.75)
    for median in bp["medians"]:
        median.set_color("black")
    ax.set_ylabel("Selection Precision")
    ax.set_title("Distribution over 40 sessions")
    ax.grid(True, axis="y", alpha=0.3)

    fig.suptitle("Selection Precision — greedy selection beats random;\ndropping ZKP does not help it", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_dir / "selection_precision.png", dpi=130)
    plt.close(fig)


TIME_COLS = {"wall_clock_ms", "zkp_avg_prove_ms", "zkp_avg_verify_ms"}


def per_metric_lines(data, out_dir: Path) -> None:
    """One line chart per metric, all available scenarios overlaid."""
    for col, title in METRICS:
        if col == "selection_precision" or col in TIME_COLS:  # each has its own comparison chart
            continue
        fig, ax = plt.subplots(figsize=(7, 4))
        for sc, df in data.items():
            if col in df and df[col].notna().any():
                ax.plot(df["session"], df[col], label=sc, color=COLORS[sc], marker="o", markersize=3)
        ax.set_title(title)
        ax.set_xlabel("session")
        ax.set_ylabel(title)
        ax.grid(True, alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / f"{col}.png", dpi=130)
        plt.close(fig)


def gas_breakdown(results_dir: str, out_dir: Path) -> None:
    """Where the gas actually goes: the two fixed contract calls vs the per-student one."""
    gas = {}
    for sc in SCENARIOS:
        p = Path(results_dir) / f"gas_logs_{sc}.csv"
        if p.exists():
            gas[sc] = pd.read_csv(p)
    if not gas:
        return

    names = list(gas)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    bottom = np.zeros(len(names))
    for col, label, color in GAS_PARTS:
        vals = np.array([gas[sc][col].mean() for sc in names])
        ax1.bar(names, vals, bottom=bottom, label=label, color=color)
        for x, (v, b) in enumerate(zip(vals, bottom)):
            total = sum(gas[names[x]][c].mean() for c, _, _ in GAS_PARTS)
            ax1.text(x, b + v / 2, f"{v/1e6:.2f}M\n({v/total*100:.0f}%)",
                     ha="center", va="center", fontsize=9, color="white", fontweight="bold")
        bottom += vals
    ax1.set_ylabel("mean gas per session")
    ax1.set_title("Gas breakdown by contract call")
    ax1.legend(fontsize=8)

    df = gas[names[0]]
    ax2.stackplot(df["session"], *[df[c] for c, _, _ in GAS_PARTS],
                  labels=[lbl for _, lbl, _ in GAS_PARTS], colors=[c for _, _, c in GAS_PARTS])
    ax2.set_xlabel("session")
    ax2.set_ylabel("gas")
    ax2.set_title(f"Gas composition per session ({names[0]})")
    ax2.legend(fontsize=8, loc="lower right")

    fig.suptitle("On-chain cost: only submitResponse grows with the number of selected students")
    fig.tight_layout()
    fig.savefig(out_dir / "gas_breakdown.png", dpi=130)
    plt.close(fig)


def time_breakdown(cfg, data, out_dir: Path) -> None:
    """Estimated split of session wall-clock time. Only the readiness phase
    (client prove + coordinator verify) runs through the ThreadPoolExecutor;
    everything else in run_session (select, attend, FL round, chain/IPFS
    calls) is plain sequential Python. There is no per-phase timer in the
    logs, so this is a MODEL built from what IS logged and the known
    concurrency structure, not a direct measurement:
        students who actually call the client to prove = N - cheat_attempts
        (a cheater whose error is over threshold skips the client entirely)
        zkp_phase_ms = (that count) x (avg prove [+ verify]) / max_workers
    Clipped to wall_clock_ms as a sanity bound (it should never need to be)."""
    names = list(data)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    zkp_est, rest_est = {}, {}
    for sc in names:
        df = data[sc]
        n_slow = cfg.num_students - df["cheat_attempts"].fillna(0)
        per_task = df["zkp_avg_prove_ms"].fillna(0) + df["zkp_avg_verify_ms"].fillna(0)
        est = np.minimum(n_slow * per_task / cfg.max_workers, df["wall_clock_ms"])
        zkp_est[sc] = est
        rest_est[sc] = df["wall_clock_ms"] - est

    zkp_means = np.array([zkp_est[sc].mean() for sc in names])
    rest_means = np.array([rest_est[sc].mean() for sc in names])
    ax1.bar(names, zkp_means, label="ZKP phase (prove + verify, parallel)", color="#4C8FBF")
    ax1.bar(names, rest_means, bottom=zkp_means, label="everything else (select/attend/FL/chain/IPFS)",
            color="#B0B0B0")
    for x, (z, r) in enumerate(zip(zkp_means, rest_means)):
        total = z + r
        ax1.text(x, z / 2, f"{z/1000:.1f}s\n({z/total*100:.0f}%)",
                 ha="center", va="center", fontsize=9, color="white", fontweight="bold")
        ax1.text(x, z + r / 2, f"{r/1000:.1f}s\n({r/total*100:.0f}%)",
                 ha="center", va="center", fontsize=9, color="black", fontweight="bold")
    ax1.set_ylabel("mean wall-clock per session (ms)")
    ax1.set_title("Estimated time breakdown (model, not a direct timer)")
    ax1.legend(fontsize=8)

    rep = names[0]
    ax2.stackplot(data[rep]["session"], zkp_est[rep], rest_est[rep],
                  labels=["ZKP phase (est.)", "everything else"], colors=["#4C8FBF", "#B0B0B0"])
    ax2.set_xlabel("session")
    ax2.set_ylabel("ms")
    ax2.set_title(f"Per-session composition ({rep})")
    ax2.legend(fontsize=8, loc="lower right")

    fig.suptitle("Where session time goes: ZKP proving/verification dominates and is the only parallelized part")
    fig.tight_layout()
    fig.savefig(out_dir / "time_breakdown.png", dpi=130)
    plt.close(fig)


def security_comparison(data, out_dir: Path) -> None:
    """The two security metrics side by side: a 1.0 success rate only means every
    proof that was *sent* verified — cheaters are stopped before they reach it."""
    names = list(data)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    attempts = np.array([data[sc]["cheat_attempts"].sum() for sc in names])
    accepted = np.array([data[sc]["cheats_accepted"].sum() for sc in names])
    blocked = attempts - accepted
    ax1.bar(names, blocked, label="blocked", color="#1D9E75")
    ax1.bar(names, accepted, bottom=blocked, label="accepted (fraud succeeded)", color="#D14D57")
    for x, (b, a, t) in enumerate(zip(blocked, accepted, attempts)):
        ax1.text(x, t, f"  {t} attempts\n  {b} blocked / {a} accepted", ha="center", va="bottom", fontsize=8)
    ax1.set_ylabel("fraudulent readiness claims (40 sessions)")
    ax1.set_title("Fraud outcome — what ZKP actually prevents")
    ax1.set_ylim(0, attempts.max() * 1.35)
    ax1.legend(fontsize=8)

    rates = [data[sc]["zkp_success_rate"].mean() for sc in names]
    ax2.bar(names, [0 if pd.isna(r) else r for r in rates],
            color=[COLORS[sc] for sc in names])
    for x, r in enumerate(rates):
        ax2.text(x, 0.02, "no verification\n(metric undefined)" if pd.isna(r) else f"{r:.2f}",
                 ha="center", va="bottom", fontsize=9,
                 color="#D14D57" if pd.isna(r) else "white", fontweight="bold")
    ax2.set_ylim(0, 1.15)
    ax2.set_ylabel("valid proofs / proofs received")
    ax2.set_title("ZKP verification success rate")

    fig.suptitle("Security: the success rate is 1.0 because cheaters never get into its denominator")
    fig.tight_layout()
    fig.savefig(out_dir / "security_comparison.png", dpi=130)
    plt.close(fig)


def fraud_funnel(data, out_dir: Path) -> None:
    """Which gate stops a fraudulent claim. Gate 1 is 'did you attach a proof at
    all', gate 2 is 'does it verify' — cheaters die at gate 1 and so never reach 2."""
    names = list(data)
    attempts = np.array([data[sc]["cheat_attempts"].sum() for sc in names], dtype=float)
    passed = np.array([data[sc]["cheats_accepted"].sum() for sc in names], dtype=float)
    gate1 = attempts - passed
    # every proof that was received verified (success rate is 1.0), so gate 2 stops nobody
    gate2 = np.array([0.0 if (data[sc]["zkp_success_rate"].dropna() == 1.0).all() else np.nan
                      for sc in names])

    fig, ax = plt.subplots(figsize=(10, 5))
    y = np.arange(len(names))
    ax.barh(y, gate1, color="#1D9E75", label="rejected at gate 1 — no proof attached")
    ax.barh(y, gate2, left=gate1, color="#E4A14B", label="rejected at gate 2 — proof failed to verify")
    ax.barh(y, passed, left=gate1 + gate2, color="#D14D57", label="passed into the candidate pool")
    for i, (g1, g2, p, t) in enumerate(zip(gate1, gate2, passed, attempts)):
        ax.text(t + t.max() * 0.01 if hasattr(t, "max") else t + 1, i,
                f"  {int(t)} fraudulent claims → {int(g1)} stopped at gate 1, "
                f"{int(g2)} at gate 2, {int(p)} got through",
                va="center", fontsize=8)
    ax.set_yticks(y, names)
    ax.set_xlim(0, attempts.max() * 2.05)
    ax.set_xlabel("fraudulent readiness claims over 40 sessions")
    ax.set_title("Where a fraudulent claim dies")
    ax.legend(fontsize=8, loc="lower right")
    fig.suptitle("Cheaters are rejected one gate before verification — that is why the success rate stays 1.0")
    fig.tight_layout()
    fig.savefig(out_dir / "fraud_funnel.png", dpi=130)
    plt.close(fig)


def scenario_summary_bars(data, out_dir: Path) -> None:
    """Mean of each metric per scenario, grouped bar chart."""
    cols = [c for c, _ in METRICS]
    means = {sc: [df[c].mean() if c in df else float("nan") for c in cols] for sc, df in data.items()}
    fig, axes = plt.subplots(3, 3, figsize=(13, 10))
    for ax, (col, title) in zip(axes.flat, METRICS):
        vals = [means[sc][cols.index(col)] for sc in data]
        ax.bar(list(data), vals, color=[COLORS[sc] for sc in data])
        ax.set_title(title, fontsize=10)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Scenario comparison — mean over sessions")
    fig.tight_layout()
    fig.savefig(out_dir / "scenario_comparison.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    cfg = load_config()
    data = _load(cfg.results_dir)
    if not data:
        raise SystemExit("no metrics CSVs found — run run.py first")
    out_dir = Path(cfg.results_dir) / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    per_metric_lines(data, out_dir)
    selection_precision_chart(data, out_dir)
    scenario_summary_bars(data, out_dir)
    gas_breakdown(cfg.results_dir, out_dir)
    time_breakdown(cfg, data, out_dir)
    security_comparison(data, out_dir)
    fraud_funnel(data, out_dir)
    print(f"wrote figures to {out_dir} for scenarios: {list(data)}")
