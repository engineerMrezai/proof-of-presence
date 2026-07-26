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


class SessionCsvWriter:
    """Writes one row per session and flushes immediately, so a long run that is
    interrupted keeps every completed session (and the CSV can be watched live)."""

    GAS = ["session", "start_session", "submit_responses", "close_session", "total"]
    ZKP = ["session", "zkp_success_rate", "zkp_avg_prove_ms", "zkp_avg_verify_ms"]
    METRICS = ["session", "selection_precision", "mean_prediction_error", "fl_accuracy",
               "wall_clock_ms", "zkp_success_rate", "zkp_avg_verify_ms", "gas_total",
               "cheat_attempts", "cheats_accepted"]
    SESSIONS = ["session", "selected", "present", "model_cid", "log_cid"]

    def __init__(self, results_dir: str, scenario: str):
        out = Path(results_dir)
        out.mkdir(parents=True, exist_ok=True)
        self._files = [
            open(out / f"gas_logs_{scenario}.csv", "w", newline="", encoding="utf-8"),
            open(out / f"zkp_logs_{scenario}.csv", "w", newline="", encoding="utf-8"),
            open(out / f"metrics_{scenario}.csv", "w", newline="", encoding="utf-8"),
            open(out / f"sessions_{scenario}.csv", "w", newline="", encoding="utf-8"),
        ]
        self._gas, self._zkp, self._met, self._sess = (
            csv.DictWriter(f, fieldnames=flds)
            for f, flds in zip(self._files, (self.GAS, self.ZKP, self.METRICS, self.SESSIONS))
        )
        for w in (self._gas, self._zkp, self._met, self._sess):
            w.writeheader()
        self._flush()

    def write(self, i: int, r: dict) -> None:
        self._gas.writerow({"session": i, **{k: r["gas"][k] for k in self.GAS[1:]}})
        self._zkp.writerow({"session": i, **{k: r.get(k) for k in self.ZKP[1:]}})
        self._met.writerow({
            "session": i,
            "selection_precision": r["selection_precision"],
            "mean_prediction_error": r.get("mean_prediction_error"),
            "fl_accuracy": r.get("fl_accuracy"),
            "wall_clock_ms": r.get("wall_clock_ms"),
            "zkp_success_rate": r.get("zkp_success_rate"),
            "zkp_avg_verify_ms": r.get("zkp_avg_verify_ms"),
            "gas_total": r["gas"]["total"],
            "cheat_attempts": r.get("cheat_attempts"),
            "cheats_accepted": r.get("cheats_accepted"),
        })
        self._sess.writerow({
            "session": i,
            "selected": ";".join(map(str, r.get("selected", []))),
            "present": ";".join(map(str, r.get("present", []))),
            "model_cid": r.get("model_cid"),
            "log_cid": r.get("log_cid"),
        })
        self._flush()

    def _flush(self) -> None:
        for f in self._files:
            f.flush()

    def close(self) -> None:
        for f in self._files:
            f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
