from __future__ import annotations

from eth_account import Account
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from service.student_client import StudentClient
from utils.serialization import weights_from_json, weights_to_json


class CreateReq(BaseModel):
    private_key: str
    address: str | None = None  # derived from the key when omitted


class StateReq(BaseModel):
    s_real: list[float]


class ReadinessReq(BaseModel):
    s_hat: list[float]


class SignReq(BaseModel):
    challenge: str


class TrainReq(BaseModel):
    global_weights: dict
    X: list[list[float]]
    Y: list[float]


def build_router(clients: dict, cfg, chain=None) -> APIRouter:
    router = APIRouter()

    def _get(sid: int) -> StudentClient:
        if sid not in clients:
            raise HTTPException(404, "student not found")
        return clients[sid]

    @router.get("/health")
    def health():
        return {"status": "ok", "students": len(clients)}

    @router.post("/students/{sid}")
    def create(sid: int, req: CreateReq):
        address = req.address or Account.from_key(req.private_key).address
        clients[sid] = StudentClient(
            sid, address, req.private_key, cfg.error_model.alphas, cfg.error_model.epsilon_max, chain
        )
        return {"created": sid, "address": address}

    @router.post("/students/{sid}/listen")
    def listen(sid: int):
        found = _get(sid).listen_for_session()
        return found or {"selected": False}

    @router.post("/students/{sid}/read-state")
    def read_state(sid: int, req: StateReq):
        _get(sid).read_state(req.s_real)
        return {"ok": True}

    @router.post("/students/{sid}/readiness")
    def readiness(sid: int, req: ReadinessReq):
        client = _get(sid)
        try:
            pkg = client.make_readiness(req.s_hat)
        except Exception as e:  # a prove failing under parallel load must not crash the whole run
            return {"student_id": sid, "ready": 0, "proof": None, "prove_ms": None, "error": str(e)}
        return {**pkg.to_dict(), "prove_ms": client.last_prove_ms}

    @router.post("/students/{sid}/sign")
    def sign_challenge(sid: int, req: SignReq):
        return {"signature": _get(sid).sign_challenge(req.challenge)}

    @router.post("/students/{sid}/train")
    def train(sid: int, req: TrainReq):
        delta = _get(sid).local_train(
            weights_from_json(req.global_weights), req.X, req.Y,
            cfg.federated_learning.epochs, cfg.federated_learning.learning_rate,
        )
        return {"delta": weights_to_json(delta)}

    return router
