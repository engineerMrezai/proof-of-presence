import pytest

from prove import ProofGenerationError, prove
from snark import is_built
from verify import verify

ALPHAS = (0.4, 0.3, 0.3)
EPS = 0.3

pytestmark = pytest.mark.skipif(not is_built(), reason="circuit not built — run build.sh")


def test_valid_proof_verifies():
    r = prove((0.55, 0.5, 0.5), (0.5, 0.5, 0.5), ALPHAS, EPS)
    assert r["prove_ms"] > 0
    v = verify(r["proof"], r["public"])
    assert v["valid"] and v["verify_ms"] > 0


def test_ok_output_is_one():
    r = prove((0.5, 0.5, 0.5), (0.5, 0.5, 0.5), ALPHAS, EPS)
    assert r["public"][0] == "1"


def test_high_error_cannot_prove():
    with pytest.raises(ProofGenerationError):
        prove((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), ALPHAS, EPS)


def test_tampered_proof_rejected():
    r = prove((0.5, 0.5, 0.5), (0.5, 0.5, 0.5), ALPHAS, EPS)
    a0 = r["proof"]["pi_a"][0]
    r["proof"]["pi_a"][0] = a0[:-1] + ("0" if a0[-1] != "0" else "1")
    assert r["proof"]["pi_a"][0] != a0
    assert not verify(r["proof"], r["public"])["valid"]
