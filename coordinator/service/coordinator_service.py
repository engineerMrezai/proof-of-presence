from __future__ import annotations

import json
import threading

import utils  # noqa: F401  puts the shared packages on sys.path
import numpy as np
from web3 import Web3

from aggregation import apply_delta, fedavg
from model import new_weights
from signing import verify as verify_signature
from snark import is_built as zkp_is_built
from verify import verify as zkp_verify
from inference import predict


from service.state import CoordinatorState
from utils.clients import make_chain, make_ipfs
from utils.scoring import utility
from utils.selection import select
from utils.serialization import weights_from_json, weights_to_json


class Session:
    def __init__(self, sid: str, nonce: bytes):
        self.sid_b32 = Web3.keccak(text=sid)
        self.nonce = nonce
        self.challenge: str | None = None
        self.published: dict[int, dict] = {}
        self.candidates: dict[int, dict] = {}
        self.selected: list[int] = []
        self.attendance: dict[int, int] = {}
        self.deltas: dict[int, dict] = {}  # ΔW submitted per student, aggregated on demand
        self.zkp_times: list[float] = []
        self.zkp_valid = 0
        self.zkp_total = 0
        self.gas = {"start_session": 0, "submit_responses": 0, "close_session": 0}


class CoordinatorService:
    """All coordinator business logic. Holds S_hat/history and the global model,
    orchestrates the shared packages, and never sees S_real or e_i."""

    def __init__(self, cfg):
        self._cfg = cfg
        self._require_zkp = cfg.require_zkp
        self._chain = None
        self._ipfs = None
        self._lock = threading.Lock()  # guards session state under concurrent readiness
        self.reset()

    def reset(self, require_zkp: bool | None = None) -> dict:
        """Fresh state + model for a new scenario run; optionally flip ZKP mode."""
        self._rng = np.random.default_rng(self._cfg.seed)
        self._state = CoordinatorState(eta=self._cfg.s_hat.eta, rng=self._rng)
        self._model = new_weights(seed=self._cfg.seed)
        self._sessions: dict[str, Session] = {}
        if require_zkp is not None:
            self._require_zkp = require_zkp
        return {"reset": True, "require_zkp": self._require_zkp}

    def _chain_client(self):
        if self._chain is None:
            self._chain = make_chain(self._cfg)
        return self._chain

    def _ipfs_client(self):
        if self._ipfs is None:
            self._ipfs = make_ipfs(self._cfg)
        return self._ipfs

    def _get(self, sid: str) -> Session:
        if sid not in self._sessions:
            raise KeyError(sid)
        return self._sessions[sid]

    def health(self) -> dict:
        return {"status": "ok", "students": len(self._state.students), "zkp_built": zkp_is_built()}

    def register(self, student_id: int, address: str) -> dict:
        self._state.register(student_id, address)
        return {"registered": student_id}

    def start_session(self, sid: str) -> dict:
        session = Session(sid, self._rng.bytes(32))
        ids = list(self._state.students)
        if ids:
            probs = predict(self._model, np.array([self._state.s_hat(i) for i in ids]))
            for i, p in zip(ids, probs):
                session.published[i] = {"s_hat": self._state.s_hat(i).tolist(), "p_attend": float(p)}
        self._sessions[sid] = session
        return {"published": session.published}

    def published(self, sid: str) -> dict:
        """What the coordinator announced for this session — readable by any student."""
        session = self._get(sid)
        return {
            "published": session.published,
            "selected": session.selected,
            "challenge": session.challenge,
            "candidates": sorted(session.candidates),
        }

    def submit_readiness(self, sid: str, student_id: int, ready: int, proof: dict | None) -> dict:
        session = self._get(sid)
        if ready != 1:
            return {"accepted": False, "reason": "not ready"}

        if not self._require_zkp:  # no-ZKP scenario: accept without verifying
            with self._lock:
                session.candidates[student_id] = {}
            return {"accepted": True}

        if not proof:
            return {"accepted": False, "reason": "ready requires a ZKP proof"}
        res = zkp_verify(proof["proof"], proof["public"])  # slow snarkjs call, kept outside the lock
        with self._lock:
            session.zkp_times.append(res["verify_ms"])
            session.zkp_total += 1
            valid = res["valid"]
            if valid:
                session.zkp_valid += 1
                session.candidates[student_id] = {}
        return {"accepted": valid} if valid else {"accepted": False, "reason": "invalid proof"}

    def select(self, sid: str, k: int | None, mode: str = "greedy") -> dict:
        session = self._get(sid)
        k = k or self._cfg.selection.num_selected
        cands = list(session.candidates)
        scores = {
            i: utility(session.published[i]["p_attend"], self._state.v_value(i),
                       self._cfg.selection.beta1, self._cfg.selection.beta2)
            for i in cands
        }
        greedy_ratio = self._cfg.selection.greedy_ratio if mode == "greedy" else 0.0
        session.selected = select(cands, scores, k, greedy_ratio, self._rng)

        addrs = [self._state.students[i].address for i in session.selected]
        res = self._chain_client().start_session(session.sid_b32, addrs, session.nonce)
        session.challenge = res["challenge"]
        session.gas["start_session"] = res["gas"]
        return {"selected": session.selected, "scores": scores, "challenge": session.challenge}

    def record_attendance(self, sid: str, student_id: int, signature: str) -> dict:
        session = self._get(sid)
        if student_id not in session.selected:
            raise ValueError("student not selected")
        address = self._state.students[student_id].address
        valid = verify_signature(session.challenge, signature, address)
        if valid:
            session.attendance[student_id] = 1
            session.gas["submit_responses"] += self._chain_client().submit_response(
                session.sid_b32, address, signature)["gas"]
        return {"valid": valid}

    def global_weights(self) -> dict:
        return weights_to_json(self._model)

    def submit_delta(self, sid: str, student_id: int, delta: dict) -> dict:
        """A selected student hands in its ΔW; it waits until the coordinator aggregates."""
        session = self._get(sid)
        with self._lock:
            session.deltas[student_id] = delta
            pending = len(session.deltas)
        return {"received": student_id, "pending": pending}

    def aggregate(self, sid: str, deltas: list[dict] | None = None) -> dict:
        """Aggregate the ΔW handed in for this session, or an explicit list."""
        if not deltas:
            deltas = list(self._get(sid).deltas.values())
        if not deltas:
            return {"aggregated": 0}
        self._model = apply_delta(self._model, fedavg([weights_from_json(d) for d in deltas]))
        self._get(sid).deltas.clear()
        return {"aggregated": len(deltas)}

    def finalize(self, sid: str) -> dict:
        session = self._get(sid)
        present = [i for i in session.selected if session.attendance.get(i, 0) == 1]
        for i in session.selected:
            self._state.record_session_end(i, session.attendance.get(i, 0))

        metrics = {
            "session": sid,
            "selected": session.selected,
            "present": present,
            "selection_precision": len(present) / len(session.selected) if session.selected else 0.0,
            "zkp_success_rate": session.zkp_valid / session.zkp_total if session.zkp_total else None,
            "zkp_avg_verify_ms": float(np.mean(session.zkp_times)) if session.zkp_times else None,
        }
        model_cid = self._ipfs_client().add(json.dumps(weights_to_json(self._model)).encode())
        log_cid = self._ipfs_client().add(json.dumps(metrics).encode())
        session.gas["close_session"] = self._chain_client().close_session(session.sid_b32, model_cid, log_cid)["gas"]

        gas = dict(session.gas)
        gas["total"] = sum(session.gas.values())
        return {**metrics, "model_cid": model_cid, "log_cid": log_cid, "gas": gas}
