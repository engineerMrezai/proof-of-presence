import json
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from eth_account import Account

_PKGS = Path(__file__).resolve().parents[2] / "packages"
sys.path.append(str(_PKGS / "signing"))
sys.path.append(str(_PKGS / "zkp"))
sys.path.append(str(_PKGS / "ipfs"))
from kubo import KuboClient  # noqa: E402
from prove import prove  # noqa: E402
from signing import sign  # noqa: E402

from config import load_config  # noqa: E402

STUDENTS = [(i, Account.from_key("0x" + f"{i:02d}" * 32)) for i in (11, 22, 33, 44, 55)]
ALPHAS = (0.4, 0.3, 0.3)
EPS = 0.3


@pytest.fixture(scope="module")
def base_url():
    cfg = load_config()
    url = f"http://{cfg.service.host}:{cfg.service.port}"
    try:
        httpx.get(url + "/health", timeout=1.0)
    except httpx.HTTPError:
        pytest.skip("coordinator service not running (python run.py)")
    return url


def _new_session():
    return "sess-" + uuid.uuid4().hex[:8]


def _register(url):
    for sid, acct in STUDENTS:
        httpx.post(url + "/students", json={"student_id": sid, "address": acct.address})


def _readiness_proof(published: dict, student_id: int) -> dict:
    """Real ZKP proof for a student whose S_real matches S_hat (e_i = 0 < eps)."""
    s_hat = published[str(student_id)]["s_hat"]
    p = prove(s_hat, s_hat, ALPHAS, EPS)
    return {"proof": p["proof"], "public": p["public"]}


def _run_to_selection(url, k=3):
    _register(url)
    session = _new_session()
    start = httpx.post(url + f"/sessions/{session}/start").json()
    for sid, _ in STUDENTS:
        body = {"student_id": sid, "ready": 1, "proof": _readiness_proof(start["published"], sid)}
        assert httpx.post(url + f"/sessions/{session}/readiness", json=body).json()["accepted"]
    sel = httpx.post(url + f"/sessions/{session}/select", json={"k": k}).json()
    return session, start, sel


def test_health(base_url):
    r = httpx.get(base_url + "/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_readiness_without_proof_rejected(base_url):
    _register(base_url)
    session = _new_session()
    httpx.post(base_url + f"/sessions/{session}/start")
    r = httpx.post(base_url + f"/sessions/{session}/readiness", json={"student_id": 11, "ready": 1})
    assert r.json()["accepted"] is False


def test_full_session_flow(base_url):
    session, _, sel = _run_to_selection(base_url)
    selected, challenge = sel["selected"], sel["challenge"]
    assert len(selected) == 3 and challenge.startswith("0x")

    by_id = dict(STUDENTS)
    for sid in selected:
        sig = sign(challenge, by_id[sid].key.hex())
        assert httpx.post(base_url + f"/sessions/{session}/attendance", json={"student_id": sid, "signature": sig}).json()["valid"]

    report = httpx.post(base_url + f"/sessions/{session}/finalize").json()
    assert report["selection_precision"] == 1.0
    assert sorted(report["present"]) == sorted(selected)
    assert report["model_cid"].startswith("Qm") and report["log_cid"].startswith("Qm")
    assert report["zkp_success_rate"] == 1.0


def test_attendance_rejects_wrong_signer(base_url):
    session, _, sel = _run_to_selection(base_url)
    imposter = Account.from_key("0x" + "99" * 32)
    bad_sig = sign(sel["challenge"], imposter.key.hex())
    r = httpx.post(base_url + f"/sessions/{session}/attendance", json={"student_id": sel["selected"][0], "signature": bad_sig})
    assert r.json()["valid"] is False


def test_gas_recorded_from_chain(base_url):
    session, _, sel = _run_to_selection(base_url)
    by_id = dict(STUDENTS)
    for sid in sel["selected"]:
        sig = sign(sel["challenge"], by_id[sid].key.hex())
        httpx.post(base_url + f"/sessions/{session}/attendance", json={"student_id": sid, "signature": sig})

    report = httpx.post(base_url + f"/sessions/{session}/finalize").json()
    assert report["gas"]["start_session"] > 0
    assert report["gas"]["submit_responses"] > 0
    assert report["gas"]["close_session"] > 0


def test_finalize_stores_on_ipfs(base_url):
    """Runs a full session, prints the CIDs, and reads the log back from IPFS."""
    session, _, sel = _run_to_selection(base_url)
    by_id = dict(STUDENTS)
    for sid in sel["selected"]:
        sig = sign(sel["challenge"], by_id[sid].key.hex())
        httpx.post(base_url + f"/sessions/{session}/attendance", json={"student_id": sid, "signature": sig})
    report = httpx.post(base_url + f"/sessions/{session}/finalize").json()

    model_cid, log_cid = report["model_cid"], report["log_cid"]
    print(f"\n[IPFS] model_cid = {model_cid}")
    print(f"[IPFS] log_cid   = {log_cid}")

    ipfs = KuboClient(load_config().ipfs.api_url)
    stored = json.loads(ipfs.get(log_cid))
    print(f"[IPFS] stored log = {json.dumps(stored)}")
    assert stored["session"] == session
    assert stored["selection_precision"] == report["selection_precision"]
