from __future__ import annotations

import torch


def weights_to_json(weights: dict) -> dict:
    return {k: v.tolist() for k, v in weights.items()}


def weights_from_json(d: dict) -> dict:
    return {k: torch.tensor(v, dtype=torch.float32) for k, v in d.items()}
