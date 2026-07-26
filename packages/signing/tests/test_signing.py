from eth_account import Account

from signing import sign, verify

CHALLENGE = "0x" + "ab" * 32
ALICE_KEY = "0x" + "11" * 32
BOB_KEY = "0x" + "22" * 32


def addr(key):
    return Account.from_key(key).address


def test_sign_then_verify_round_trip():
    sig = sign(CHALLENGE, ALICE_KEY)
    assert verify(CHALLENGE, sig, addr(ALICE_KEY))


def test_verify_fails_for_wrong_address():
    sig = sign(CHALLENGE, ALICE_KEY)
    assert not verify(CHALLENGE, sig, addr(BOB_KEY))


def test_verify_fails_for_tampered_challenge():
    sig = sign(CHALLENGE, ALICE_KEY)
    other = "0x" + "cd" * 32
    assert not verify(other, sig, addr(ALICE_KEY))


def test_verify_fails_for_tampered_signature():
    sig = sign(CHALLENGE, ALICE_KEY)
    broken = sig[:-2] + ("00" if sig[-2:] != "00" else "11")
    assert not verify(CHALLENGE, broken, addr(ALICE_KEY))


def test_verify_rejects_garbage_signature():
    assert not verify(CHALLENGE, "0xdeadbeef", addr(ALICE_KEY))


def test_signature_is_deterministic():
    assert sign(CHALLENGE, ALICE_KEY) == sign(CHALLENGE, ALICE_KEY)


def test_different_keys_give_different_signatures():
    assert sign(CHALLENGE, ALICE_KEY) != sign(CHALLENGE, BOB_KEY)


def test_accepts_bytes_challenge():
    raw = bytes.fromhex("ab" * 32)
    sig = sign(raw, ALICE_KEY)
    assert verify(raw, sig, addr(ALICE_KEY))
