from __future__ import annotations

import torch
from torch import nn


class AttendanceMLP(nn.Module):
    """Shared architecture: 3 -> hidden (ReLU) -> 1 (Sigmoid). Must be identical
    on both sides for the federated weights to line up."""

    def __init__(self, hidden_neurons: int = 8):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(3, hidden_neurons),
            nn.ReLU(),
            nn.Linear(hidden_neurons, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def new_weights(hidden_neurons: int = 8, seed: int | None = None) -> dict:
    if seed is not None:
        torch.manual_seed(seed)
    return {k: v.clone() for k, v in AttendanceMLP(hidden_neurons).state_dict().items()}
