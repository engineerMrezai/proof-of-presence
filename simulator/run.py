from __future__ import annotations

import time

import httpx
import numpy as np

from config import load_config
from metrics import SessionCsvWriter, fl_accuracy
from orchestrator import Orchestrator
from population import build_population


def run_scenario(cfg, scenario: str) -> list[dict]:
    httpx.post(f"{cfg.coordinator_url}/reset", json={"require_zkp": scenario != "no_zkp"})
    rng = np.random.default_rng(cfg.seed)
    students = build_population(cfg, rng)
    orch = Orchestrator(cfg, students, rng)
    orch.register_all()

    reports = []
    with SessionCsvWriter(cfg.results_dir, scenario) as writer:
        for session in range(cfg.num_sessions):
            t0 = time.perf_counter()
            report = orch.run_session(scenario)
            report["wall_clock_ms"] = (time.perf_counter() - t0) * 1000
            report["fl_accuracy"] = fl_accuracy(cfg.coordinator_url, students, cfg, rng)
            reports.append(report)
            writer.write(session, report)  # flushed to disk right away
            print(f"[{scenario}] session {session}: "
                  f"precision={report['selection_precision']:.2f} "
                  f"fl_acc={report['fl_accuracy']:.2f} "
                  f"mean_err={report['mean_prediction_error']:.3f}")

    return reports


if __name__ == "__main__":
    import sys

    cfg = load_config()
    scenarios = sys.argv[1:] or ["proposed", "random", "no_zkp"]
    for sc in scenarios:
        run_scenario(cfg, sc)
