from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ModelConfig:
    hidden_neurons: int


@dataclass(frozen=True)
class TrainingConfig:
    epochs: int
    learning_rate: float


@dataclass(frozen=True)
class FLConfig:
    model: ModelConfig
    training: TrainingConfig


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> FLConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    cfg = FLConfig(model=ModelConfig(**raw["model"]), training=TrainingConfig(**raw["training"]))
    if cfg.training.epochs < 1:
        raise ValueError("epochs must be >= 1")
    return cfg
