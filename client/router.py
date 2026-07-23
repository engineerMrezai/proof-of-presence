from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .student_client import StudentClient


@dataclass
class ReadinessPackage:
    student_id: int
    ready: int
    proof: object | None = None


class ClientRouter:
    """Inbound interface of the client layer. Other layers (and later a UI or an
    HTTP server) reach a student device only through this router; S_real is read
    internally via the device sensor and never crosses it."""

    def __init__(self, client: StudentClient, alphas: tuple[float, float, float], epsilon_max: float):
        self._client = client
        self._alphas = alphas
        self._epsilon_max = epsilon_max

    def on_session_open(self, s_hat: np.ndarray) -> ReadinessPackage:
        ready = self._client.decide_ready(s_hat, self._alphas, self._epsilon_max)
        return ReadinessPackage(self._client.student_id, ready, proof=None)

    def on_challenge(self, challenge: bytes):
        raise NotImplementedError("challenge signing is added in phase 6")

    def on_training_request(self, global_weights):
        raise NotImplementedError("local training is added in phase 5")
