from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import utils  # noqa: F401  puts the shared packages on sys.path
from config import load_config
from controller.routes import build_router
from utils.clients import make_read_only_chain

CFG = load_config()
CLIENTS: dict = {}
CHAIN = make_read_only_chain(CFG)

app = FastAPI(title="Student Client")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(build_router(CLIENTS, CFG, CHAIN))
