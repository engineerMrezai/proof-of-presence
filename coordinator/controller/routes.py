from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from service.coordinator_service import CoordinatorService


class RegisterReq(BaseModel):
    student_id: int
    address: str


class ReadinessReq(BaseModel):
    student_id: int
    ready: int
    proof: dict | None = None


class SelectReq(BaseModel):
    k: int | None = None
    mode: str = "greedy"


class AttendanceReq(BaseModel):
    student_id: int
    signature: str


class AggregateReq(BaseModel):
    deltas: list[dict]


class ResetReq(BaseModel):
    require_zkp: bool | None = None


def build_router(service: CoordinatorService) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health():
        return service.health()

    @router.get("/model")
    def model():
        return {"weights": service.global_weights()}

    @router.post("/reset")
    def reset(req: ResetReq):
        return service.reset(req.require_zkp)

    @router.post("/students")
    def register(req: RegisterReq):
        return service.register(req.student_id, req.address)

    @router.post("/sessions/{sid}/start")
    def start(sid: str):
        return service.start_session(sid)

    @router.get("/sessions/{sid}/published")
    def published(sid: str):
        try:
            return service.published(sid)
        except KeyError:
            raise HTTPException(404, "session not found")

    @router.post("/sessions/{sid}/readiness")
    def readiness(sid: str, req: ReadinessReq):
        try:
            return service.submit_readiness(sid, req.student_id, req.ready, req.proof)
        except KeyError:
            raise HTTPException(404, "session not found")

    @router.post("/sessions/{sid}/select")
    def do_select(sid: str, req: SelectReq):
        try:
            return service.select(sid, req.k, req.mode)
        except KeyError:
            raise HTTPException(404, "session not found")

    @router.post("/sessions/{sid}/attendance")
    def attendance(sid: str, req: AttendanceReq):
        try:
            return service.record_attendance(sid, req.student_id, req.signature)
        except KeyError:
            raise HTTPException(404, "session not found")
        except ValueError as e:
            raise HTTPException(400, str(e))

    @router.post("/sessions/{sid}/aggregate")
    def aggregate(sid: str, req: AggregateReq):
        return service.aggregate(sid, req.deltas)

    @router.post("/sessions/{sid}/finalize")
    def finalize(sid: str):
        try:
            return service.finalize(sid)
        except KeyError:
            raise HTTPException(404, "session not found")

    return router
