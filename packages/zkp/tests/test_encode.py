import pytest

from config import load_config
from encode import encode_inputs, error_real, error_scaled, rhs_scaled, to_fixed

ALPHAS = (0.4, 0.3, 0.3)
EPS = 0.3


def test_to_fixed_rounds():
    assert to_fixed(0.4) == 400
    assert to_fixed(0.3) == 300
    assert to_fixed(1.0) == 1000


def test_config_scale():
    assert load_config().scale == 1000


def test_encode_shape():
    enc = encode_inputs((0.7, 0.4, 0.9), (0.5, 0.5, 0.5), ALPHAS, EPS)
    assert set(enc) == {"E", "Q", "D", "Ehat", "Qhat", "Dhat", "a1", "a2", "a3", "eps"}
    assert enc["E"] == "700" and enc["eps"] == "300"


def test_scaled_error_tracks_real_error():
    s_real, s_hat = (0.7, 0.4, 0.9), (0.5, 0.5, 0.5)
    enc = encode_inputs(s_real, s_hat, ALPHAS, EPS)
    scaled = error_scaled(enc)
    real = error_real(s_real, s_hat, ALPHAS)
    assert scaled == pytest.approx(real * 1000**3, rel=1e-6)


@pytest.mark.parametrize(
    "s_real",
    [(0.5, 0.5, 0.5), (0.55, 0.45, 0.5), (0.9, 0.1, 0.9), (0.5, 0.5, 0.9), (0.2, 0.8, 0.2)],
)
def test_threshold_agrees_with_real(s_real):
    s_hat = (0.5, 0.5, 0.5)
    enc = encode_inputs(s_real, s_hat, ALPHAS, EPS)
    circuit_says_ok = error_scaled(enc) < rhs_scaled(enc)
    real_ok = error_real(s_real, s_hat, ALPHAS) < EPS
    assert circuit_says_ok == real_ok


def test_equal_state_gives_zero_error():
    enc = encode_inputs((0.5, 0.5, 0.5), (0.5, 0.5, 0.5), ALPHAS, EPS)
    assert error_scaled(enc) == 0
    assert error_scaled(enc) < rhs_scaled(enc)
