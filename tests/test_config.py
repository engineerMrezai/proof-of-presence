"""Phase 0 test: config.yaml loads and matches the spec's default-parameters table."""

import pytest

from offchain.config import DEFAULT_CONFIG_PATH, load_config


@pytest.fixture(scope="module")
def cfg():
    return load_config(DEFAULT_CONFIG_PATH)


def test_spec_default_parameters(cfg):
    assert cfg.simulation.num_students == 100      # N
    assert cfg.simulation.num_selected == 20       # K
    assert cfg.simulation.num_sessions == 40       # M
    assert cfg.federated_learning.epochs == 2      # E
    assert cfg.selection.beta1 == 0.5
    assert cfg.selection.beta2 == 0.5
    assert cfg.error_model.alpha1 == 0.4
    assert cfg.error_model.alpha2 == 0.3
    assert cfg.error_model.alpha3 == 0.3
    assert cfg.error_model.epsilon_max == 0.3
    assert cfg.s_hat.eta == 0.1
    assert cfg.simulation.noise_sigma == 0.1


def test_alphas_sum_to_one(cfg):
    em = cfg.error_model
    assert abs(em.alpha1 + em.alpha2 + em.alpha3 - 1.0) < 1e-9


def test_invalid_alphas_rejected(tmp_path):
    bad = DEFAULT_CONFIG_PATH.read_text(encoding="utf-8").replace("alpha1: 0.4", "alpha1: 0.9")
    p = tmp_path / "bad.yaml"
    p.write_text(bad, encoding="utf-8")
    with pytest.raises(ValueError, match="alpha1"):
        load_config(p)
