from __future__ import annotations

import numpy as np

from .error_model import decide_ready, prediction_error


class StudentClient:
    """Software running on a student's device. Holds only what a real device
    legitimately has: its own key and the state it reads locally. S_real and
    e_i never leave this object."""

    def __init__(self, student_id: int, address: str, private_key: str):
        self.student_id = student_id
        self.address = address
        self._private_key = private_key
        self._s_real: np.ndarray | None = None

    def read_state(self, s_real: np.ndarray) -> None:
        self._s_real = np.asarray(s_real, dtype=float)

    def compute_error(self, s_hat: np.ndarray, alphas: tuple[float, float, float]) -> float:
        if self._s_real is None:
            raise RuntimeError("read_state must be called before compute_error")
        return prediction_error(self._s_real, s_hat, alphas)

    def decide_ready(self, s_hat: np.ndarray, alphas: tuple[float, float, float], epsilon_max: float) -> int:
        return decide_ready(self.compute_error(s_hat, alphas), epsilon_max)
