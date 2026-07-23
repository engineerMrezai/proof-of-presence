from __future__ import annotations

import numpy as np

from .student import Student


def sample_real_state(student: Student, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """S_real(t) = base_state + N(0, sigma^2), clipped to [0, 1]."""
    noisy = student.base_state + rng.normal(0.0, sigma, size=3)
    return np.clip(noisy, 0.0, 1.0)


def sample_attendance(student: Student, s_real: np.ndarray, rng: np.random.Generator) -> int:
    """Ground-truth Y: online probability modulated by device state quality."""
    quality = float(np.mean(s_real))
    p = student.online_prob * (0.5 + 0.5 * quality)
    return int(rng.random() < p)
