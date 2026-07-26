import sys
from pathlib import Path

import httpx
import pytest
from eth_account import Account

_PKGS = Path(__file__).resolve().parents[2] / "packages"
sys.path.append(str(_PKGS / "zkp"))
sys.path.append(str(_PKGS / "signing"))
from snark import is_built  # noqa: E402

from config import load_config  # noqa: E402

ACCT = Account.from_key("0x" + "22" * 32)


@pytest.fixture(scope="module")
def base_url():
    cfg = load_config()
    url = f"http://{cfg.service.host}:{cfg.service.port}"
    try:
        httpx.get(url + "/health", timeout=1.0)
    except httpx.HTTPError:
        pytest.skip("client service not running (python run.py)")
    return url


def _create(url, sid=1):
    httpx.post(f"{url}/students/{sid}", json={"address": ACCT.address, "private_key": ACCT.key.hex()})


def test_health(base_url):
    assert httpx.get(base_url + "/health").json()["status"] == "ok"


def test_sign_roundtrip(base_url):
    from signing import verify

    _create(base_url)
    challenge = "0x" + "cd" * 32
    sig = httpx.post(base_url + "/students/1/sign", json={"challenge": challenge}).json()["signature"]
    assert verify(challenge, sig, ACCT.address)


def test_not_ready_without_matching_state(base_url):
    _create(base_url)
    httpx.post(base_url + "/students/1/read-state", json={"s_real": [0.0, 0.0, 0.0]})
    pkg = httpx.post(base_url + "/students/1/readiness", json={"s_hat": [1.0, 1.0, 1.0]}).json()
    assert pkg["ready"] == 0 and pkg["proof"] is None


@pytest.mark.skipif(not is_built(), reason="ZKP circuit not built")
def test_readiness_produces_proof(base_url):
    _create(base_url)
    httpx.post(base_url + "/students/1/read-state", json={"s_real": [0.5, 0.5, 0.5]})
    pkg = httpx.post(base_url + "/students/1/readiness", json={"s_hat": [0.5, 0.5, 0.5]}).json()
    assert pkg["ready"] == 1 and pkg["proof"] is not None and pkg["prove_ms"] > 0
