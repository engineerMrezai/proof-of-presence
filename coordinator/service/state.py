from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from utils.s_hat_update import update_s_hat
from utils.scoring import v_value


@dataclass
class StudentRecord:
    student_id: int
    address: str
    s_hat: np.ndarray
    selected_count: int = 0
    attended_count: int = 0


class CoordinatorState:
    """Holds each student's estimated state S_hat and selection history. Never
    sees S_real or e_i. Not-selected students are left untouched."""

    def __init__(self, eta: float, rng: np.random.Generator):
        self._eta = eta
        self._rng = rng
        self.students: dict[int, StudentRecord] = {}

    def register(self, student_id: int, address: str) -> None:
        s_hat = self._rng.uniform(0.0, 1.0, size=3)  # cold start
        self.students[student_id] = StudentRecord(student_id, address, s_hat)

    def s_hat(self, student_id: int) -> np.ndarray:
        return self.students[student_id].s_hat

    def v_value(self, student_id: int) -> float:
        r = self.students[student_id]
        return v_value(r.attended_count, r.selected_count)

    def record_session_end(self, student_id: int, attended: int) -> None:
        """Called only for selected students: update history and S_hat via Y."""
        r = self.students[student_id]
        r.selected_count += 1
        if attended == 1:
            r.attended_count += 1
        r.s_hat = update_s_hat(r.s_hat, attended, self._eta)
