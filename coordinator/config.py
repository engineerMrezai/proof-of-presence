from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SelectionConfig:
    num_selected: int
    beta1: float
    beta2: float
    greedy_ratio: float


@dataclass(frozen=True)
class AggregationConfig:
    max_norm: float = 0.0
    robust: bool = False


@dataclass(frozen=True)
class SHatConfig:
    eta: float
    init: str


@dataclass(frozen=True)
class ServiceConfig:
    host: str
    port: int


@dataclass(frozen=True)
class ChainConfig:
    rpc_url: str
    abi_path: Path
    deployment_path: Path
    coordinator_private_key: str


@dataclass(frozen=True)
class IPFSConfig:
    api_url: str


@dataclass(frozen=True)
class CoordinatorConfig:
    selection: SelectionConfig
    aggregation: AggregationConfig
    s_hat: SHatConfig
    service: ServiceConfig
    chain: ChainConfig
    ipfs: IPFSConfig
    require_zkp: bool
    seed: int


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> CoordinatorConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    base = Path(path).resolve().parent
    ch = raw["chain"]
    cfg = CoordinatorConfig(
        selection=SelectionConfig(**raw["selection"]),
        aggregation=AggregationConfig(**raw.get("aggregation", {})),
        s_hat=SHatConfig(**raw["s_hat"]),
        service=ServiceConfig(**raw["service"]),
        chain=ChainConfig(
            rpc_url=ch["rpc_url"],
            abi_path=(base / ch["abi_path"]).resolve(),
            deployment_path=(base / ch["deployment_path"]).resolve(),
            coordinator_private_key=ch["coordinator_private_key"],
        ),
        ipfs=IPFSConfig(**raw["ipfs"]),
        require_zkp=raw["require_zkp"],
        seed=raw["seed"],
    )
    if not 0.0 <= cfg.selection.greedy_ratio <= 1.0:
        raise ValueError("greedy_ratio must be in [0, 1]")
    return cfg
