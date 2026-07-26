from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ErrorModelConfig:
    alpha1: float
    alpha2: float
    alpha3: float
    epsilon_max: float

    @property
    def alphas(self) -> tuple[float, float, float]:
        return (self.alpha1, self.alpha2, self.alpha3)


@dataclass(frozen=True)
class FLConfig:
    epochs: int
    learning_rate: float
    clip_norm: float = 0.0
    noise_std: float = 0.0


@dataclass(frozen=True)
class ServiceConfig:
    host: str
    port: int


@dataclass(frozen=True)
class ChainConfig:
    rpc_url: str
    abi_path: Path
    deployment_path: Path


@dataclass(frozen=True)
class ClientConfig:
    error_model: ErrorModelConfig
    federated_learning: FLConfig
    service: ServiceConfig
    chain: ChainConfig


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ClientConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    em = ErrorModelConfig(**raw["error_model"])
    if abs(em.alpha1 + em.alpha2 + em.alpha3 - 1.0) > 1e-9:
        raise ValueError("alpha1 + alpha2 + alpha3 must equal 1")
    base = Path(path).resolve().parent
    ch = raw["chain"]
    return ClientConfig(
        error_model=em,
        federated_learning=FLConfig(**raw["federated_learning"]),
        service=ServiceConfig(**raw["service"]),
        chain=ChainConfig(
            rpc_url=ch["rpc_url"],
            abi_path=(base / ch["abi_path"]).resolve(),
            deployment_path=(base / ch["deployment_path"]).resolve(),
        ),
    )
