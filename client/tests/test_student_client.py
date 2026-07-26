import sys
from pathlib import Path

import numpy as np
import pytest
from eth_account import Account

sys.path.append(str(Path(__file__).resolve().parents[2] / "packages" / "zkp"))
from snark import is_built  # noqa: E402

from config import load_config  # noqa: E402
from service.student_client import StudentClient  # noqa: E402

ALPHAS = (0.4, 0.3, 0.3)
EPS = 0.3


ACCT = Account.from_key("0x" + "11" * 32)


def make_client(chain=None):
    return StudentClient(1, ACCT.address, ACCT.key.hex(), ALPHAS, EPS, chain)


class FakeChain:
    def __init__(self, events):
        self._events = events

    def session_started_events(self, from_block=0):
        return self._events

    def challenge_for(self, session_id, student):
        # mirrors the contract: keccak(sessionId || nonce || student)
        from web3 import Web3
        nonce = next(e["nonce"] for e in self._events if e["session_id"] == session_id)
        return Web3.solidity_keccak(
            ["bytes32", "bytes32", "address"],
            [session_id, bytes.fromhex(nonce.removeprefix("0x")), Web3.to_checksum_address(student)],
        ).hex()


def test_listen_finds_own_session():
    ev = {"session_id": bytes.fromhex("aa" * 32), "nonce": "0x" + "bb" * 32, "selected": [ACCT.address]}
    chain = FakeChain([ev])
    found = make_client(chain).listen_for_session()
    assert found["challenge"] == chain.challenge_for(ev["session_id"], ACCT.address)


def test_listen_challenge_differs_per_student():
    other = Account.from_key("0x" + "77" * 32)
    ev = {"session_id": bytes.fromhex("aa" * 32), "nonce": "0x" + "bb" * 32,
          "selected": [ACCT.address, other.address]}
    chain = FakeChain([ev])
    mine = make_client(chain).listen_for_session()["challenge"]
    theirs = chain.challenge_for(ev["session_id"], other.address)
    assert mine != theirs  # a stolen challenge is useless to anyone else


def test_listen_returns_most_recent_session():
    old = {"session_id": bytes.fromhex("aa" * 32), "nonce": "0x" + "11" * 32, "selected": [ACCT.address]}
    new = {"session_id": bytes.fromhex("bb" * 32), "nonce": "0x" + "22" * 32, "selected": [ACCT.address]}
    chain = FakeChain([old, new])
    found = make_client(chain).listen_for_session()
    # current session, not the stale first one
    assert found["challenge"] == chain.challenge_for(new["session_id"], ACCT.address)


def test_listen_ignores_other_session():
    ev = {"session_id": bytes.fromhex("aa" * 32), "challenge": "0x" + "bb" * 32,
          "selected": [Account.from_key("0x" + "99" * 32).address]}
    assert make_client(FakeChain([ev])).listen_for_session() is None


def test_listen_without_chain_raises():
    with pytest.raises(RuntimeError):
        make_client().listen_for_session()


def test_error_requires_state():
    with pytest.raises(RuntimeError):
        make_client().is_ready([0.5, 0.5, 0.5])


def test_ready_when_error_below_threshold():
    c = make_client()
    c.read_state([0.5, 0.5, 0.5])
    assert c.is_ready([0.5, 0.5, 0.5]) == 1  # e_i = 0 < eps


def test_not_ready_when_error_above_threshold():
    c = make_client()
    c.read_state([0.0, 0.0, 0.0])
    assert c.is_ready([1.0, 1.0, 1.0]) == 0  # e_i = 1 > eps


def test_sign_matches_address():
    from signing import verify

    c = make_client()
    sig = c.sign_challenge("0x" + "ab" * 32)
    assert verify("0x" + "ab" * 32, sig, c.address)


def test_readiness_not_ready_has_no_proof():
    c = make_client()
    c.read_state([0.0, 0.0, 0.0])
    pkg = c.make_readiness([1.0, 1.0, 1.0])
    assert pkg.ready == 0 and pkg.proof is None


def test_local_train_returns_delta():
    from model import new_weights

    c = make_client()
    g = new_weights(seed=1)
    X = np.random.default_rng(0).uniform(0, 1, size=(10, 3))
    Y = np.array([0, 1] * 5)
    delta = c.local_train(g, X, Y, epochs=2, lr=0.1)
    assert set(delta.keys()) == set(g.keys())


@pytest.mark.skipif(not is_built(), reason="ZKP circuit not built")
def test_readiness_ready_carries_valid_proof():
    from verify import verify as zkp_verify

    c = make_client()
    c.read_state([0.5, 0.5, 0.5])
    pkg = c.make_readiness([0.5, 0.5, 0.5])
    assert pkg.ready == 1 and pkg.proof is not None
    assert c.last_prove_ms > 0
    assert zkp_verify(pkg.proof["proof"], pkg.proof["public"])["valid"]
