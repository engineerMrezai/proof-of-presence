import json

from config import load_config


def test_round_trip(kubo):
    data = json.dumps({"session": 1, "acc": 0.83}).encode()
    cid = kubo.add(data)
    assert kubo.get(cid) == data


def test_cid_is_deterministic(kubo):
    assert kubo.add(b"model-weights-blob") == kubo.add(b"model-weights-blob")


def test_different_content_different_cid(kubo):
    assert kubo.add(b"a") != kubo.add(b"b")


def test_cid_is_cidv0(kubo):
    cid = kubo.add(b"anything")
    assert cid.startswith("Qm") and len(cid) == 46


def test_config_default_endpoint():
    assert load_config().api_url == "http://127.0.0.1:5001"
