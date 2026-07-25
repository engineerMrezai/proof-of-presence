import json

import pytest
from eth_account import Account
from web3 import Web3

from config import load_config
from gateway import ChainClient


@pytest.fixture(scope="module")
def chain():
    cfg = load_config()
    if not cfg.abi_path.exists():
        pytest.skip("contract artifact missing — run `npx hardhat compile` in chain/")
    w3 = Web3(Web3.HTTPProvider(cfg.rpc_url))
    if not w3.is_connected():
        pytest.skip("Hardhat node not running")

    artifact = json.loads(cfg.abi_path.read_text())
    acct = Account.from_key(cfg.coordinator_private_key)
    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    tx = factory.constructor(acct.address).build_transaction({
        "from": acct.address,
        "nonce": w3.eth.get_transaction_count(acct.address),
    })
    signed = acct.sign_transaction(tx)
    receipt = w3.eth.wait_for_transaction_receipt(w3.eth.send_raw_transaction(signed.raw_transaction))

    return ChainClient(cfg.rpc_url, receipt["contractAddress"], artifact["abi"], cfg.coordinator_private_key)
