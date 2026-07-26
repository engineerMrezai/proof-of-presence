from __future__ import annotations

import numpy as np

from population import Student


def sample_real_state(student: Student, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """S_real = base_state + N(0, sigma^2), clipped to [0, 1] (State Generation)."""
    return np.clip(student.base_state + rng.normal(0.0, sigma, size=3), 0.0, 1.0)


def is_online(student: Student, s_real: np.ndarray, rng: np.random.Generator) -> bool:
    """Ground-truth attendance: online probability modulated by device quality."""
    p = student.online_prob * (0.5 + 0.5 * float(np.mean(s_real)))
    return bool(rng.random() < p)


def prediction_error(s_real, s_hat, alphas) -> float:
    a = np.asarray(alphas, dtype=float)
    d = np.asarray(s_real, dtype=float) - np.asarray(s_hat, dtype=float)
    return float(np.sum(a * d * d))
