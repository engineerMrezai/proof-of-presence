from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ZKPConfig:
    scale: int


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ZKPConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return ZKPConfig(scale=int(raw["scale"]))
