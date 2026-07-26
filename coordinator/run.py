import uvicorn

from config import load_config

if __name__ == "__main__":
    cfg = load_config()
    uvicorn.run("app:app", host=cfg.service.host, port=cfg.service.port)
