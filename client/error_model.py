from __future__ import annotations

import numpy as np


def prediction_error(s_real: np.ndarray, s_hat: np.ndarray, alphas: tuple[float, float, float]) -> float:
    """e_i = a1*(E-E_hat)^2 + a2*(Q-Q_hat)^2 + a3*(D-D_hat)^2 (weighted MSE)."""
    a = np.asarray(alphas, dtype=float)
    diff = np.asarray(s_real, dtype=float) - np.asarray(s_hat, dtype=float)
    return float(np.sum(a * diff * diff))


def decide_ready(e_i: float, epsilon_max: float) -> int:
    return int(e_i < epsilon_max)
