from __future__ import annotations

import json
from dataclasses import asdict, dataclass


class _JsonMixin:
    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str):
        return cls.from_dict(json.loads(s))


@dataclass
class ReadinessPackage(_JsonMixin):
    """client -> coordinator: (student_id, ready, proof). proof is set only when ready == 1."""

    student_id: int
    ready: int
    proof: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ReadinessPackage":
        return cls(student_id=d["student_id"], ready=d["ready"], proof=d.get("proof"))


@dataclass
class GasBreakdown(_JsonMixin):
    start_session: int = 0
    submit_responses: int = 0
    close_session: int = 0

    @property
    def total(self) -> int:
        return self.start_session + self.submit_responses + self.close_session

    def to_dict(self) -> dict:
        d = asdict(self)
        d["total"] = self.total
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "GasBreakdown":
        return cls(
            start_session=d.get("start_session", 0),
            submit_responses=d.get("submit_responses", 0),
            close_session=d.get("close_session", 0),
        )


@dataclass
class SessionReport(_JsonMixin):
    """End-of-session summary carrying the seven evaluation metrics."""

    session_id: str
    selected: list[int]
    present: list[int]
    selection_precision: float
    mean_prediction_error: float
    fl_accuracy: float
    zkp_success_rate: float
    zkp_avg_verify_ms: float
    wall_clock_ms: float
    gas: GasBreakdown
    model_cid: str
    log_cid: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["gas"] = self.gas.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "SessionReport":
        d = dict(d)
        d["gas"] = GasBreakdown.from_dict(d.get("gas", {}))
        return cls(**d)
