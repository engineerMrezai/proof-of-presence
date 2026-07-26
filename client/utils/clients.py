from __future__ import annotations

import json

from gateway import ChainClient


def make_read_only_chain(cfg) -> ChainClient:
    """Read-only connection (no private key) for polling SessionStarted events."""
    abi = json.loads(cfg.chain.abi_path.read_text())["abi"]
    dep = json.loads(cfg.chain.deployment_path.read_text())
    return ChainClient(cfg.chain.rpc_url, dep["address"], abi)
