import pytest
import requests

from config import load_config
from kubo import KuboClient


@pytest.fixture
def kubo():
    api_url = load_config().api_url
    try:
        requests.post(f"{api_url}/api/v0/version", timeout=1)
    except requests.RequestException:
        pytest.skip("Kubo daemon not running")
    return KuboClient(api_url)
