from __future__ import annotations

import numpy as np
import torch

from model import AttendanceMLP


def predict(weights: dict, X, hidden_neurons: int = 8) -> np.ndarray:
    """Coordinator half — runs the global model on S_hat to get P(attend)."""
    model = AttendanceMLP(hidden_neurons)
    model.load_state_dict(weights)
    model.eval()
    with torch.no_grad():
        x = torch.as_tensor(X, dtype=torch.float32).reshape(-1, 3)
        return model(x).reshape(-1).numpy()
