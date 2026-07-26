from __future__ import annotations

import torch
from torch import nn

from model import AttendanceMLP


def train_local(global_weights: dict, X, Y, epochs: int, lr: float, hidden_neurons: int = 8,
                clip_norm: float = 0.0, noise_std: float = 0.0) -> dict:
    """Client half — needs the private data (S_real, Y). Trains E epochs with
    BCE + SGD starting from the global weights and returns the weight delta ΔW.

    With clip_norm/noise_std set, ΔW is clipped then Gaussian noise is added on the
    device before it leaves. That is what breaks gradient inversion: the exact ratio
    ΔW1[j,:]/Δb1[j] no longer reconstructs the input row."""
    model = AttendanceMLP(hidden_neurons)
    model.load_state_dict(global_weights)

    X = torch.as_tensor(X, dtype=torch.float32).reshape(-1, 3)
    Y = torch.as_tensor(Y, dtype=torch.float32).reshape(-1, 1)

    loss_fn = nn.BCELoss()
    opt = torch.optim.SGD(model.parameters(), lr=lr)
    for _ in range(epochs):
        opt.zero_grad()
        loss = loss_fn(model(X), Y)
        loss.backward()
        opt.step()

    trained = model.state_dict()
    delta = {k: (trained[k] - global_weights[k]).clone() for k in trained}

    if clip_norm > 0:
        norm = torch.sqrt(sum((v ** 2).sum() for v in delta.values()))
        if norm > clip_norm:
            delta = {k: v * (clip_norm / norm) for k, v in delta.items()}
    if noise_std > 0:
        delta = {k: v + torch.randn_like(v) * noise_std for k, v in delta.items()}
    return delta
