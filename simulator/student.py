from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from eth_account import Account


@dataclass
class Student:
    student_id: int
    address: str
    private_key: str
    is_low_profile: bool
    online_prob: float
    base_state: np.ndarray  # [E, Q, D] base values in [0, 1]
    history: list = field(default_factory=list)  # (S_real, Y) pairs for local FL training

    @property
    def public_address(self) -> str:
        return self.address


def build_students(cfg, rng: np.random.Generator) -> list[Student]:
    sim = cfg.simulation
    n_low = int(round(sim.num_students * sim.low_profile_ratio))
    low_flags = np.zeros(sim.num_students, dtype=bool)
    low_flags[:n_low] = True
    rng.shuffle(low_flags)

    students: list[Student] = []
    for i in range(sim.num_students):
        acct = Account.from_key(rng.bytes(32))
        is_low = bool(low_flags[i])
        online_prob = sim.low_online_prob if is_low else sim.high_online_prob
        base_state = _sample_base_state(is_low, rng)
        students.append(
            Student(
                student_id=i,
                address=acct.address,
                private_key=acct.key.hex(),
                is_low_profile=is_low,
                online_prob=online_prob,
                base_state=base_state,
            )
        )
    return students


def _sample_base_state(is_low: bool, rng: np.random.Generator) -> np.ndarray:
    center = 0.4 if is_low else 0.8
    state = center + rng.uniform(-0.1, 0.1, size=3)
    return np.clip(state, 0.0, 1.0)
