from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import load_config
from controller.routes import build_router
from service.coordinator_service import CoordinatorService

CFG = load_config()
service = CoordinatorService(CFG)

app = FastAPI(title="Coordinator")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(build_router(service))
