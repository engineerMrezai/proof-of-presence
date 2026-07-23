import numpy as np
import pytest

from common.config import load_config


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture(scope="session")
def students(cfg):
    from simulator.student import build_students

    return build_students(cfg, np.random.default_rng(cfg.simulation.seed))
