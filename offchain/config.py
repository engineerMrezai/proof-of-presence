"""Typed loader for config.yaml — the single source of all tunable parameters."""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SimulationConfig:
    num_students: int
    num_selected: int
    num_sessions: int
    noise_sigma: float
    low_profile_ratio: float
    low_online_prob: float
    high_online_prob: float
    seed: int


@dataclass(frozen=True)
class ErrorModelConfig:
    alpha1: float
    alpha2: float
    alpha3: float
    epsilon_max: float


@dataclass(frozen=True)
class SelectionConfig:
    beta1: float
    beta2: float
    greedy_ratio: float


@dataclass(frozen=True)
class SHatConfig:
    eta: float
    init: str


@dataclass(frozen=True)
class FederatedLearningConfig:
    epochs: int
    hidden_neurons: int
    learning_rate: float
    test_set_size: int


@dataclass(frozen=True)
class ChainConfig:
    rpc_url: str


@dataclass(frozen=True)
class IPFSConfig:
    api_url: str


@dataclass(frozen=True)
class PathsConfig:
    results_dir: str


@dataclass(frozen=True)
class Config:
    simulation: SimulationConfig
    error_model: ErrorModelConfig
    selection: SelectionConfig
    s_hat: SHatConfig
    federated_learning: FederatedLearningConfig
    chain: ChainConfig
    ipfs: IPFSConfig
    paths: PathsConfig


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> Config:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    cfg = Config(
        simulation=SimulationConfig(**raw["simulation"]),
        error_model=ErrorModelConfig(**raw["error_model"]),
        selection=SelectionConfig(**raw["selection"]),
        s_hat=SHatConfig(**raw["s_hat"]),
        federated_learning=FederatedLearningConfig(**raw["federated_learning"]),
        chain=ChainConfig(**raw["chain"]),
        ipfs=IPFSConfig(**raw["ipfs"]),
        paths=PathsConfig(**raw["paths"]),
    )
    _validate(cfg)
    return cfg


def _validate(cfg: Config) -> None:
    em = cfg.error_model
    if abs(em.alpha1 + em.alpha2 + em.alpha3 - 1.0) > 1e-9:
        raise ValueError("alpha1 + alpha2 + alpha3 must equal 1")
    if not 0.0 <= cfg.selection.greedy_ratio <= 1.0:
        raise ValueError("greedy_ratio must be in [0, 1]")
    if cfg.simulation.num_selected > cfg.simulation.num_students:
        raise ValueError("K (num_selected) cannot exceed N (num_students)")
    if not 0.0 <= cfg.simulation.low_profile_ratio <= 1.0:
        raise ValueError("low_profile_ratio must be in [0, 1]")
    if cfg.s_hat.init not in ("random",):
        raise ValueError(f"unknown s_hat.init strategy: {cfg.s_hat.init}")
    if cfg.federated_learning.epochs < 1:
        raise ValueError("federated_learning.epochs must be >= 1")
