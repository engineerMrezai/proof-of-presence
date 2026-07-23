import numpy as np
import pytest

from client.error_model import decide_ready, prediction_error
from client.router import ClientRouter, ReadinessPackage
from client.student_client import StudentClient
from simulator.state import sample_real_state


def test_prediction_error_formula():
    s_real = np.array([1.0, 1.0, 1.0])
    s_hat = np.array([0.0, 0.0, 0.0])
    alphas = (0.4, 0.3, 0.3)
    assert prediction_error(s_real, s_hat, alphas) == pytest.approx(1.0)

    s_hat2 = np.array([0.5, 1.0, 1.0])
    assert prediction_error(s_real, s_hat2, alphas) == pytest.approx(0.4 * 0.25)


def test_prediction_error_zero_when_equal():
    v = np.array([0.3, 0.6, 0.9])
    assert prediction_error(v, v, (0.4, 0.3, 0.3)) == pytest.approx(0.0)


def test_ready_decision_threshold():
    assert decide_ready(0.2, 0.3) == 1
    assert decide_ready(0.3, 0.3) == 0
    assert decide_ready(0.4, 0.3) == 0


def test_client_matches_free_functions(cfg, students):
    s = students[0]
    client = StudentClient(s.student_id, s.address, s.private_key)
    rng = np.random.default_rng(3)
    s_real = sample_real_state(s, cfg.simulation.noise_sigma, rng)
    s_hat = np.array([0.5, 0.5, 0.5])
    alphas = (cfg.error_model.alpha1, cfg.error_model.alpha2, cfg.error_model.alpha3)

    client.read_state(s_real)
    assert client.compute_error(s_hat, alphas) == prediction_error(s_real, s_hat, alphas)
    assert client.decide_ready(s_hat, alphas, cfg.error_model.epsilon_max) == decide_ready(
        prediction_error(s_real, s_hat, alphas), cfg.error_model.epsilon_max
    )


def test_client_requires_state_before_error(students):
    s = students[0]
    client = StudentClient(s.student_id, s.address, s.private_key)
    with pytest.raises(RuntimeError):
        client.compute_error(np.array([0.5, 0.5, 0.5]), (0.4, 0.3, 0.3))


def test_router_returns_readiness_package(cfg, students):
    s = students[0]
    client = StudentClient(s.student_id, s.address, s.private_key)
    alphas = (cfg.error_model.alpha1, cfg.error_model.alpha2, cfg.error_model.alpha3)
    router = ClientRouter(client, alphas, cfg.error_model.epsilon_max)

    client.read_state(np.array([0.5, 0.5, 0.5]))
    pkg = router.on_session_open(np.array([0.5, 0.5, 0.5]))
    assert isinstance(pkg, ReadinessPackage)
    assert pkg.student_id == s.student_id
    assert pkg.ready == 1 and pkg.proof is None
