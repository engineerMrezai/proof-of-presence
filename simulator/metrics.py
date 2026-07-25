from __future__ import annotations

import csv
import sys
from pathlib import Path

import httpx
import numpy as np
import torch

sys.path.append(str(Path(__file__).resolve().parents[1] / "packages" / "fl"))
from inference import predict  # noqa: E402

from environment import sample_real_state


def fl_accuracy(coordinator_url, students, cfg, rng) -> float:
    """Global-model accuracy on a simulator test set of (S_real -> attended?)."""
    weights = httpx.get(f"{coordinator_url}/model").json()["weights"]
    weights = {k: torch.tensor(v, dtype=torch.float32) for k, v in weights.items()}
    X, Y = [], []
    for s in rng.choice(students, size=min(cfg.fl_test_size, len(students)), replace=True):
        sr = sample_real_state(s, cfg.noise_sigma, rng)
        p = s.online_prob * (0.5 + 0.5 * float(np.mean(sr)))
        X.append(sr)
        Y.append(1 if p >= 0.5 else 0)
    preds = predict(weights, np.array(X))
    return float(np.mean((preds >= 0.5).astype(int) == np.array(Y)))


def write_session_csvs(results_dir: str, scenario: str, reports: list[dict]) -> None:
    out = Path(results_dir)
    out.mkdir(parents=True, exist_ok=True)

    gas_fields = ["session", "start_session", "submit_responses", "close_session", "total"]
    with open(out / f"gas_logs_{scenario}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=gas_fields)
        w.writeheader()
        for i, r in enumerate(reports):
            w.writerow({"session": i, **{k: r["gas"][k] for k in gas_fields[1:]}})

    zkp_fields = ["session", "zkp_success_rate", "zkp_avg_verify_ms"]
    with open(out / f"zkp_logs_{scenario}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=zkp_fields)
        w.writeheader()
        for i, r in enumerate(reports):
            w.writerow({"session": i, **{k: r.get(k) for k in zkp_fields[1:]}})

    metric_fields = ["session", "selection_precision", "mean_prediction_error", "fl_accuracy",
                     "wall_clock_ms", "zkp_success_rate", "zkp_avg_verify_ms", "gas_total"]
    with open(out / f"metrics_{scenario}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=metric_fields)
        w.writeheader()
        for i, r in enumerate(reports):
            w.writerow({
                "session": i,
                "selection_precision": r["selection_precision"],
                "mean_prediction_error": r.get("mean_prediction_error"),
                "fl_accuracy": r.get("fl_accuracy"),
                "wall_clock_ms": r.get("wall_clock_ms"),
                "zkp_success_rate": r.get("zkp_success_rate"),
                "zkp_avg_verify_ms": r.get("zkp_avg_verify_ms"),
                "gas_total": r["gas"]["total"],
            })
