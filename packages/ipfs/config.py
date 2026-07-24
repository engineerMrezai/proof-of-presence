from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class IPFSConfig:
    api_url: str


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> IPFSConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return IPFSConfig(api_url=raw["api_url"])
