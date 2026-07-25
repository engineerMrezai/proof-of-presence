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
    base_state: np.ndarray          # [E, Q, D] base values in [0, 1]
    is_cheater: bool = False
    history: list = field(default_factory=list)  # (S_real, Y) for local FL training


def build_population(cfg, rng: np.random.Generator) -> list[Student]:
    n = cfg.num_students
    low_flags = np.zeros(n, dtype=bool)
    low_flags[: round(n * cfg.low_profile_ratio)] = True
    rng.shuffle(low_flags)

    cheater_flags = np.zeros(n, dtype=bool)
    cheater_flags[: round(n * cfg.cheater_ratio)] = True
    rng.shuffle(cheater_flags)

    students = []
    for i in range(n):
        acct = Account.from_key(rng.bytes(32))
        is_low = bool(low_flags[i])
        center = 0.4 if is_low else 0.8
        base = np.clip(center + rng.uniform(-0.1, 0.1, size=3), 0.0, 1.0)
        students.append(Student(
            student_id=i,
            address=acct.address,
            private_key=acct.key.hex(),
            is_low_profile=is_low,
            online_prob=cfg.low_online_prob if is_low else cfg.high_online_prob,
            base_state=base,
            is_cheater=bool(cheater_flags[i]),
        ))
    return students
