from fastapi import FastAPI

from config import load_config
from controller.routes import build_router
from service.coordinator_service import CoordinatorService

CFG = load_config()
service = CoordinatorService(CFG)

app = FastAPI(title="Coordinator")
app.include_router(build_router(service))
