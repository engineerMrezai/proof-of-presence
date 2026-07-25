from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ChainClientConfig:
    rpc_url: str
    abi_path: Path
    deployment_path: Path
    coordinator_private_key: str


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ChainClientConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    base = Path(path).resolve().parent
    return ChainClientConfig(
        rpc_url=raw["rpc_url"],
        abi_path=(base / raw["abi_path"]).resolve(),
        deployment_path=(base / raw["deployment_path"]).resolve(),
        coordinator_private_key=raw["coordinator_private_key"],
    )
