from eth_account import Account
from web3 import Web3

NONCE = Web3.keccak(text="nonce-1")
STUDENTS = [Account.from_key("0x" + f"{i:02d}" * 32).address for i in (11, 22, 33)]
DUMMY_SIG = "0x" + "ab" * 65


def test_start_session_returns_gas_and_challenge(chain):
    r = chain.start_session(Web3.keccak(text="session-1"), STUDENTS, NONCE)
    assert r["gas"] > 0
    expected = Web3.solidity_keccak(["bytes32", "bytes32"], [Web3.keccak(text="session-1"), NONCE])
    assert r["challenge"].lower() == "0x" + expected.hex().removeprefix("0x")


def test_student_discovers_challenge_from_event(chain):
    session = Web3.keccak(text="listen-session")
    started = chain.start_session(session, STUDENTS, NONCE)

    events = chain.session_started_events(from_block=0)
    mine = [e for e in events if e["session_id"] == session]
    assert len(mine) == 1
    ev = mine[0]
    assert ev["challenge"].lower() == started["challenge"].lower()
    assert STUDENTS[0] in ev["selected"]


def test_full_lifecycle(chain):
    session = Web3.keccak(text="session-2")
    chain.start_session(session, STUDENTS, NONCE)

    for student in STUDENTS:
        assert chain.submit_response(session, student, DUMMY_SIG)["gas"] > 0

    assert chain.close_session(session, "QmModel", "QmLog")["gas"] > 0

    final = chain.get_session(session)
    assert final["status"] == 2
    assert final["respondedCount"] == len(STUDENTS)
    assert final["modelCID"] == "QmModel"


def test_get_session_reports_selection(chain):
    session = Web3.keccak(text="session-3")
    chain.start_session(session, STUDENTS, NONCE)
    view = chain.get_session(session)
    assert view["status"] == 1
    assert view["selectedCount"] == len(STUDENTS)
