from __future__ import annotations

import json

from eth_account import Account
from web3 import Web3


def _b32(v) -> bytes:
    b = bytes(v) if isinstance(v, (bytes, bytearray)) else bytes.fromhex(v[2:] if v.startswith("0x") else v)
    if len(b) != 32:
        raise ValueError("expected 32 bytes")
    return b


def _bytes(v) -> bytes:
    return bytes(v) if isinstance(v, (bytes, bytearray)) else bytes.fromhex(v[2:] if v.startswith("0x") else v)


class ChainClient:
    """web3 gateway to AttendanceSessionRegistry. Used by the coordinator."""

    def __init__(self, rpc_url: str, address: str, abi: list, private_key: str | None = None):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.acct = Account.from_key(private_key) if private_key else None
        self.contract = self.w3.eth.contract(address=Web3.to_checksum_address(address), abi=abi)

    @classmethod
    def from_config(cls, cfg=None) -> "ChainClient":
        from config import load_config

        cfg = cfg or load_config()
        abi = json.loads(cfg.abi_path.read_text())["abi"]
        dep = json.loads(cfg.deployment_path.read_text())
        return cls(cfg.rpc_url, dep["address"], abi, cfg.coordinator_private_key)

    def session_started_events(self, from_block: int = 0) -> list[dict]:
        """Read-only: the SessionStarted events a student polls to discover its
        session. The challenge is per-student, so the event carries the nonce and
        each student derives its own. Needs no private key."""
        out = []
        for lg in self.contract.events.SessionStarted().get_logs(from_block=from_block):
            a = lg["args"]
            out.append({
                "session_id": a["sessionId"],
                "nonce": "0x" + a["nonce"].hex().removeprefix("0x"),
                "selected": [Web3.to_checksum_address(x) for x in a["selectedStudents"]],
            })
        return out

    def challenge_for(self, session_id, student) -> str:
        """The challenge this one student must sign — bound to its address."""
        c = self.contract.functions.challengeFor(_b32(session_id), Web3.to_checksum_address(student)).call()
        return "0x" + c.hex().removeprefix("0x")

    def _send(self, fn) -> dict:
        if self.acct is None:
            raise RuntimeError("this ChainClient is read-only (no private key)")
        tx = fn.build_transaction({
            "from": self.acct.address,
            "nonce": self.w3.eth.get_transaction_count(self.acct.address),
        })
        signed = self.acct.sign_transaction(tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt["status"] != 1:
            raise RuntimeError(f"{fn.fn_name} reverted on-chain")
        return receipt

    def start_session(self, session_id, selected, nonce) -> dict:
        addrs = [Web3.to_checksum_address(a) for a in selected]
        receipt = self._send(self.contract.functions.startSession(_b32(session_id), addrs, _b32(nonce)))
        ev = self.contract.events.SessionStarted().process_receipt(receipt)
        if not ev:
            raise RuntimeError("no SessionStarted event — wrong contract address or no code deployed")
        return {"gas": receipt["gasUsed"], "nonce": "0x" + ev[0]["args"]["nonce"].hex().removeprefix("0x")}

    def submit_response(self, session_id, student, signature) -> dict:
        fn = self.contract.functions.submitResponse(_b32(session_id), Web3.to_checksum_address(student), _bytes(signature))
        return {"gas": self._send(fn)["gasUsed"]}

    def close_session(self, session_id, model_cid: str, log_cid: str) -> dict:
        fn = self.contract.functions.closeSession(_b32(session_id), model_cid, log_cid)
        return {"gas": self._send(fn)["gasUsed"]}

    def get_session(self, session_id) -> dict:
        s = self.contract.functions.getSession(_b32(session_id)).call()
        fields = ["status", "nonce", "selectedCount", "respondedCount", "modelCID", "logCID", "startedAt", "closedAt"]
        return dict(zip(fields, s))
