from __future__ import annotations

import torch


def fedavg(deltas: list[dict]) -> dict:
    """Coordinator half — needs only the weight deltas, never the raw data.
    Simple (unweighted) mean of the per-student ΔW."""
    if not deltas:
        raise ValueError("no deltas to aggregate")
    keys = deltas[0].keys()
    return {k: torch.stack([d[k] for d in deltas]).mean(dim=0) for k in keys}


def apply_delta(global_weights: dict, avg_delta: dict) -> dict:
    return {k: (global_weights[k] + avg_delta[k]).clone() for k in global_weights}
