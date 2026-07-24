from __future__ import annotations

from abc import ABC, abstractmethod


class IPFSClient(ABC):
    @abstractmethod
    def add(self, data: bytes) -> str:
        ...

    @abstractmethod
    def get(self, cid: str) -> bytes:
        ...
