from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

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
        self._http = httpx.Client(timeout=600.0)  # ZKP prove is slow; reuse connections
        self._cheat_lock = threading.Lock()
        self._cheat_attempts = self._cheats_accepted = 0

    def register_all(self) -> None:
        for s in self._students:
            self._http.post(f"{self._client}/students/{s.student_id}",
                       json={"address": s.address, "private_key": s.private_key})
            self._http.post(f"{self._coord}/students", json={"student_id": s.student_id, "address": s.address})

    def run_session(self, scenario: str) -> dict:
        sid = "s-" + uuid.uuid4().hex[:8]
        self._cheat_attempts = self._cheats_accepted = 0
        published = self._http.post(f"{self._coord}/sessions/{sid}/start").json()["published"]

        errors = []
        by_id = {s.student_id: s for s in self._students}
        s_reals: dict[int, np.ndarray] = {}
        for s in self._students:  # S_real uses the shared RNG -> keep sequential
            s_real = sample_real_state(s, self._cfg.noise_sigma, self._rng)
            s_reals[s.student_id] = s_real
            errors.append(prediction_error(s_real, published[str(s.student_id)]["s_hat"], self._cfg.alphas))

        # ZKP prove (client) + verify (coordinator) are the bottleneck; run students in parallel
        with ThreadPoolExecutor(max_workers=self._cfg.max_workers) as ex:
            prove_times = list(ex.map(
                lambda s: self._submit_readiness(
                    sid, s, s_reals[s.student_id], published[str(s.student_id)]["s_hat"], scenario),
                self._students,
            ))
        prove_times = [t for t in prove_times if t is not None]

        sel = self._http.post(f"{self._coord}/sessions/{sid}/select",
                         json={"k": self._cfg.num_selected, "mode": _mode(scenario)}).json()
        selected = sel["selected"]

        present = self._attend(sid, selected, by_id, s_reals)
        self._federated_round(sid, selected, by_id, s_reals, present)

        report = self._http.post(f"{self._coord}/sessions/{sid}/finalize").json()
        report["mean_prediction_error"] = float(np.mean(errors)) if errors else 0.0
        report["zkp_avg_prove_ms"] = float(np.mean(prove_times)) if prove_times else None
        report["cheat_attempts"] = self._cheat_attempts
        report["cheats_accepted"] = self._cheats_accepted
        return report

    def _submit_readiness(self, sid, s: Student, s_real, s_hat, scenario) -> float | None:
        # A cheater whose error is over the threshold claims ready=1 anyway, in every
        # scenario: with ZKP on the coordinator rejects it, with ZKP off it slips through.
        if s.is_cheater and prediction_error(s_real, s_hat, self._cfg.alphas) >= self._cfg.epsilon_max:
            res = self._http.post(f"{self._coord}/sessions/{sid}/readiness",
                       json={"student_id": s.student_id, "ready": 1, "proof": None}).json()
            with self._cheat_lock:
                self._cheat_attempts += 1
                self._cheats_accepted += bool(res.get("accepted"))
            return None
        self._http.post(f"{self._client}/students/{s.student_id}/read-state", json={"s_real": s_real.tolist()})
        pkg = self._http.post(f"{self._client}/students/{s.student_id}/readiness", json={"s_hat": s_hat}).json()
        self._http.post(f"{self._coord}/sessions/{sid}/readiness",
                   json={"student_id": s.student_id, "ready": pkg["ready"], "proof": pkg.get("proof")})
        return pkg.get("prove_ms") if pkg["ready"] == 1 else None

    def _attend(self, sid, selected, by_id, s_reals) -> list[int]:
        present = []
        for i in selected:
            found = self._http.post(f"{self._client}/students/{i}/listen").json()
            if not found.get("challenge"):
                continue
            if not is_online(by_id[i], s_reals[i], self._rng):
                continue  # selected but offline -> Y=0 (lowers Selection Precision)
            sig = self._http.post(f"{self._client}/students/{i}/sign",
                             json={"challenge": found["challenge"]}).json()["signature"]
            if self._http.post(f"{self._coord}/sessions/{sid}/attendance",
                          json={"student_id": i, "signature": sig}).json()["valid"]:
                present.append(i)
        return present

    def _federated_round(self, sid, selected, by_id, s_reals, present) -> None:
        for i in selected:
            by_id[i].history.append((s_reals[i].tolist(), 1 if i in present else 0))
        gw = self._http.get(f"{self._coord}/model").json()["weights"]
        deltas = []
        for i in selected:
            X = [h[0] for h in by_id[i].history]
            Y = [h[1] for h in by_id[i].history]
            delta = self._http.post(f"{self._client}/students/{i}/train",
                               json={"global_weights": gw, "X": X, "Y": Y}).json()["delta"]
            deltas.append(delta)
        if deltas:
            self._http.post(f"{self._coord}/sessions/{sid}/aggregate", json={"deltas": deltas})


def _mode(scenario: str) -> str:
    return "random" if scenario == "random" else "greedy"
