from __future__ import annotations

import uuid

import httpx
import numpy as np

from environment import is_online, prediction_error, sample_real_state
from population import Student


class Orchestrator:
    """Drives one full session over HTTP against the running coordinator and
    client services. Plays the environment (S_real, attendance) as god."""

    def __init__(self, cfg, students: list[Student], rng: np.random.Generator):
        self._cfg = cfg
        self._students = students
        self._rng = rng
        self._coord = cfg.coordinator_url
        self._client = cfg.client_url

    def register_all(self) -> None:
        for s in self._students:
            httpx.post(f"{self._client}/students/{s.student_id}",
                       json={"address": s.address, "private_key": s.private_key})
            httpx.post(f"{self._coord}/students", json={"student_id": s.student_id, "address": s.address})

    def run_session(self, scenario: str) -> dict:
        sid = "s-" + uuid.uuid4().hex[:8]
        published = httpx.post(f"{self._coord}/sessions/{sid}/start").json()["published"]

        errors = []
        by_id = {s.student_id: s for s in self._students}
        s_reals: dict[int, np.ndarray] = {}
        for s in self._students:
            s_real = sample_real_state(s, self._cfg.noise_sigma, self._rng)
            s_reals[s.student_id] = s_real
            s_hat = published[str(s.student_id)]["s_hat"]
            errors.append(prediction_error(s_real, s_hat, self._cfg.alphas))
            self._submit_readiness(sid, s, s_real, s_hat, scenario)

        sel = httpx.post(f"{self._coord}/sessions/{sid}/select",
                         json={"k": self._cfg.num_selected, "mode": _mode(scenario)}).json()
        selected = sel["selected"]

        present = self._attend(sid, selected, by_id, s_reals)
        self._federated_round(sid, selected, by_id, s_reals, present)

        report = httpx.post(f"{self._coord}/sessions/{sid}/finalize").json()
        report["mean_prediction_error"] = float(np.mean(errors)) if errors else 0.0
        return report

    def _submit_readiness(self, sid, s: Student, s_real, s_hat, scenario) -> None:
        if scenario == "no_zkp" and s.is_cheater:
            httpx.post(f"{self._coord}/sessions/{sid}/readiness",
                       json={"student_id": s.student_id, "ready": 1, "proof": None})
            return
        httpx.post(f"{self._client}/students/{s.student_id}/read-state", json={"s_real": s_real.tolist()})
        pkg = httpx.post(f"{self._client}/students/{s.student_id}/readiness", json={"s_hat": s_hat}).json()
        httpx.post(f"{self._coord}/sessions/{sid}/readiness",
                   json={"student_id": s.student_id, "ready": pkg["ready"], "proof": pkg.get("proof")})

    def _attend(self, sid, selected, by_id, s_reals) -> list[int]:
        present = []
        for i in selected:
            found = httpx.post(f"{self._client}/students/{i}/listen").json()
            if not found.get("challenge"):
                continue
            if not is_online(by_id[i], s_reals[i], self._rng):
                continue  # selected but offline -> Y=0 (lowers Selection Precision)
            sig = httpx.post(f"{self._client}/students/{i}/sign",
                             json={"challenge": found["challenge"]}).json()["signature"]
            if httpx.post(f"{self._coord}/sessions/{sid}/attendance",
                          json={"student_id": i, "signature": sig}).json()["valid"]:
                present.append(i)
        return present

    def _federated_round(self, sid, selected, by_id, s_reals, present) -> None:
        for i in selected:
            by_id[i].history.append((s_reals[i].tolist(), 1 if i in present else 0))
        gw = httpx.get(f"{self._coord}/model").json()["weights"]
        deltas = []
        for i in selected:
            X = [h[0] for h in by_id[i].history]
            Y = [h[1] for h in by_id[i].history]
            delta = httpx.post(f"{self._client}/students/{i}/train",
                               json={"global_weights": gw, "X": X, "Y": Y}).json()["delta"]
            deltas.append(delta)
        if deltas:
            httpx.post(f"{self._coord}/sessions/{sid}/aggregate", json={"deltas": deltas})


def _mode(scenario: str) -> str:
    return "random" if scenario == "random" else "greedy"
