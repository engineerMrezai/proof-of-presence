from __future__ import annotations

import torch


def _l2(delta: dict) -> float:
    return float(torch.sqrt(sum((v.float() ** 2).sum() for v in delta.values())))


def clip(delta: dict, max_norm: float) -> dict:
    """Scale a ΔW down to max_norm if it is longer. Bounds how far any single
    participant can move the global model."""
    n = _l2(delta)
    if max_norm <= 0 or n <= max_norm or n == 0:
        return delta
    factor = max_norm / n
    return {k: v * factor for k, v in delta.items()}


def fedavg(deltas: list[dict], max_norm: float = 0.0, robust: bool = False) -> dict:
    """Coordinator half — needs only the weight deltas, never the raw data.

    Plain mean by default (the spec's FedAvg). With max_norm > 0 each ΔW is
    norm-clipped first, and with robust=True the mean is replaced by a
    coordinate-wise median, which a minority of malicious clients cannot drag.
    """
    if not deltas:
        raise ValueError("no deltas to aggregate")
    if max_norm > 0:
        deltas = [clip(d, max_norm) for d in deltas]
    keys = deltas[0].keys()
    reduce = (lambda t: t.median(dim=0).values) if robust else (lambda t: t.mean(dim=0))
    return {k: reduce(torch.stack([d[k] for d in deltas])) for k in keys}


def apply_delta(global_weights: dict, avg_delta: dict) -> dict:
    return {k: (global_weights[k] + avg_delta[k]).clone() for k in global_weights}
