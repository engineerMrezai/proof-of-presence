from __future__ import annotations

import requests

from interface import IPFSClient


class KuboClient(IPFSClient):
    """Real backend — talks to a local Kubo daemon's HTTP API (default :5001)."""

    def __init__(self, api_url: str = "http://127.0.0.1:5001", timeout: float = 30.0):
        self._base = api_url.rstrip("/")
        self._timeout = timeout

    def add(self, data: bytes) -> str:
        resp = requests.post(f"{self._base}/api/v0/add", files={"file": data}, timeout=self._timeout)
        resp.raise_for_status()
        return resp.json()["Hash"]

    def get(self, cid: str) -> bytes:
        resp = requests.post(f"{self._base}/api/v0/cat", params={"arg": cid}, timeout=self._timeout)
        resp.raise_for_status()
        return resp.content
