from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SimConfig:
    num_students: int
    num_selected: int
    num_sessions: int
    noise_sigma: float
    low_profile_ratio: float
    low_online_prob: float
    high_online_prob: float
    cheater_ratio: float
    alpha1: float
    alpha2: float
    alpha3: float
    epsilon_max: float
    fl_test_size: int
    seed: int
    coordinator_url: str
    client_url: str
    results_dir: str
    max_workers: int

    @property
    def alphas(self) -> tuple[float, float, float]:
        return (self.alpha1, self.alpha2, self.alpha3)


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> SimConfig:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    cfg = SimConfig(**raw)
    if cfg.num_selected > cfg.num_students:
        raise ValueError("K cannot exceed N")
    return cfg
