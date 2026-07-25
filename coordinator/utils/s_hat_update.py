from __future__ import annotations

import numpy as np


def update_s_hat(s_hat, y: int, eta: float) -> np.ndarray:
    """Y=1: S_hat + eta*(1 - S_hat);  Y=0: S_hat - eta*S_hat;  clipped to [0,1]."""
    s = np.asarray(s_hat, dtype=float)
    s = s + eta * (1.0 - s) if y == 1 else s - eta * s
    return np.clip(s, 0.0, 1.0)
