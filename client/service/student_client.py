from __future__ import annotations

import utils  # noqa: F401  puts the shared packages on sys.path
import numpy as np

from prove import prove
from schemas import ReadinessPackage
from signing import sign
from training import train_local

from utils.error_model import decide_ready, prediction_error


class StudentClient:
    """Software on a student's device. S_real and e_i stay inside this object —
    only ready, the ZKP proof, the signature, and delta-weights ever leave."""

    def __init__(self, student_id: int, address: str, private_key: str, alphas, epsilon_max: float, chain=None):
        self.student_id = student_id
        self.address = address
        self._private_key = private_key
        self._alphas = tuple(alphas)
        self._epsilon_max = epsilon_max
        self._chain = chain
        self._s_real: np.ndarray | None = None
        self.last_prove_ms: float | None = None

    def listen_for_session(self, from_block: int = 0) -> dict | None:
        """Poll the contract's SessionStarted events and, if this student is in the
        selected list, return its session id + its OWN challenge. The challenge is
        derived per-student from the chain, so it is useless to anybody else."""
        if self._chain is None:
            raise RuntimeError("no chain connection to listen on")
        found = None
        for ev in self._chain.session_started_events(from_block):
            if self.address in ev["selected"]:
                found = ev  # keep the most recent event, not the first stale one
        if found is None:
            return None
        return {
            "session_id": "0x" + found["session_id"].hex().removeprefix("0x"),
            "challenge": self._chain.challenge_for(found["session_id"], self.address),
        }

    def read_state(self, s_real) -> None:
        """The device reads its real state (a sensor read; injected in simulation)."""
        self._s_real = np.asarray(s_real, dtype=float)

    def _error(self, s_hat) -> float:
        if self._s_real is None:
            raise RuntimeError("read_state must be called first")
        return prediction_error(self._s_real, s_hat, self._alphas)

    def is_ready(self, s_hat) -> int:
        return decide_ready(self._error(s_hat), self._epsilon_max)

    def make_readiness(self, s_hat) -> ReadinessPackage:
        """Local ready decision + a ZKP proof when ready. S_real never leaves."""
        if not self.is_ready(s_hat):
            return ReadinessPackage(self.student_id, 0, None)
        p = prove(self._s_real.tolist(), list(s_hat), self._alphas, self._epsilon_max)
        self.last_prove_ms = p["prove_ms"]
        return ReadinessPackage(self.student_id, 1, {"proof": p["proof"], "public": p["public"]})

    def sign_challenge(self, challenge: str) -> str:
        return sign(challenge, self._private_key)

    def local_train(self, global_weights, X, Y, epochs: int, lr: float,
                    clip_norm: float = 0.0, noise_std: float = 0.0) -> dict:
        return train_local(global_weights, X, Y, epochs, lr,
                           clip_norm=clip_norm, noise_std=noise_std)
