from __future__ import annotations

import json

from gateway import ChainClient
from kubo import KuboClient


def make_chain(cfg) -> ChainClient:
    abi = json.loads(cfg.chain.abi_path.read_text())["abi"]
    dep = json.loads(cfg.chain.deployment_path.read_text())
    return ChainClient(cfg.chain.rpc_url, dep["address"], abi, cfg.chain.coordinator_private_key)


def make_ipfs(cfg) -> KuboClient:
    return KuboClient(cfg.ipfs.api_url)
