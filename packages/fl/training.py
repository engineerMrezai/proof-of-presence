from __future__ import annotations

import torch
from torch import nn

from model import AttendanceMLP


def train_local(global_weights: dict, X, Y, epochs: int, lr: float, hidden_neurons: int = 8) -> dict:
    """Client half — needs the private data (S_real, Y). Trains E epochs with
    BCE + SGD starting from the global weights and returns the weight delta ΔW."""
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
    return {k: (trained[k] - global_weights[k]).clone() for k in trained}
