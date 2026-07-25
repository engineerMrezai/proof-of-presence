from dataclasses import replace

import httpx
import pytest

from config import load_config
from run import run_scenario

CFG = load_config()


def _up(url: str) -> bool:
    try:
        httpx.get(url + "/health", timeout=1.0)
        return True
    except httpx.HTTPError:
        return False


@pytest.mark.skipif(
    not (_up(CFG.coordinator_url) and _up(CFG.client_url)),
    reason="coordinator + client services not running",
)
def test_smoke_one_session():
    cfg = replace(CFG, num_students=5, num_selected=3, num_sessions=1, cheater_ratio=0.0)
    reports = run_scenario(cfg, "proposed")
    r = reports[0]
    assert 0.0 <= r["selection_precision"] <= 1.0
    assert 0.0 <= r["fl_accuracy"] <= 1.0
    assert r["gas"]["total"] > 0
    assert set(r["present"]).issubset(set(r["selected"]))
