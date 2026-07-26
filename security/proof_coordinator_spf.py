"""Finding 6 — the Coordinator is a single point of failure for trust, not just
availability.

The spec opens by criticising centralised systems for having a single point of
failure, then rebuilds one: the Coordinator alone holds S_hat, computes P(attend)
and V, scores U, runs the selection, verifies every ZKP, aggregates the model and
writes the session record. ZKP constrains what a *student* may claim; nothing
constrains what the Coordinator may claim.

This script demonstrates the integrity half on the live chain: an honest selection
and a rigged one are byte-for-byte indistinguishable in the permanent record,
because the chain stores the *outcome* and never the inputs that justify it.
"""
from __future__ import annotations

import json
from pathlib import Path

from eth_account import Account
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
RPC = "http://127.0.0.1:8545"
DEPLOYMENT = ROOT / "chain" / "deployment.local.json"
ABI = ROOT / "chain" / "artifacts" / "contracts" / "AttendanceSystem.sol" / "AttendanceSessionRegistry.json"
COORD_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"

# The 17 steps of the spec's session flow, and who must be trusted for each.
FLOW = [
    ("create session", "coordinator"),
    ("publish S_hat", "coordinator"),
    ("compute + announce P(attend)", "coordinator"),
    ("read S_real, compute e_i, decide ready", "student"),
    ("generate ZKP proof", "student"),
    ("verify ZKP proofs", "coordinator"),
    ("compute U = b1*P + b2*V", "coordinator"),
    ("select K students", "coordinator"),
    ("contract startSession", "chain"),
    ("publish challenge", "chain"),
    ("sign challenge", "student"),
    ("verify signature / record Y", "coordinator"),
    ("run federated learning", "coordinator"),
    ("update S_hat from Y", "coordinator"),
    ("store model on IPFS", "coordinator"),
    ("anchor CID on chain", "chain"),
    ("close session", "coordinator"),
]


def connect():
    w3 = Web3(Web3.HTTPProvider(RPC))
    if not w3.is_connected():
        raise SystemExit("SKIP: no Hardhat node on :8545")
    addr = json.loads(DEPLOYMENT.read_text())["address"]
    abi = json.loads(ABI.read_text())["abi"]
    c = w3.eth.contract(address=Web3.to_checksum_address(addr), abi=abi)
    if w3.eth.get_code(c.address) in (b"", b"0x"):
        raise SystemExit("SKIP: no code at the deployed address — redeploy")
    return w3, c


def send(w3, fn):
    acct = Account.from_key(COORD_KEY)
    tx = fn.build_transaction({
        "from": acct.address,
        "nonce": w3.eth.get_transaction_count(acct.address),
        "gas": 5_000_000,
        "gasPrice": w3.eth.gas_price,
    })
    signed = w3.eth.account.sign_transaction(tx, COORD_KEY)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    return w3.eth.wait_for_transaction_receipt(w3.eth.send_raw_transaction(raw))


def on_chain_record(c, sid):
    v = c.functions.getSession(sid).call()
    return {
        "status": v[0],
        "challenge": "0x" + v[1].hex(),
        "selectedCount": v[2],
        "respondedCount": v[3],
        "modelCID": v[4],
        "logCID": v[5],
        "selected": c.functions.getSelectedStudents(sid).call(),
    }


def main():
    w3, c = connect()

    # A pool of candidates with the U scores an honest coordinator would compute.
    students = [Account.create() for _ in range(10)]
    u = {s.address: round(0.95 - 0.09 * i, 3) for i, s in enumerate(students)}
    k = 4
    honest_pick = sorted(u, key=u.get, reverse=True)[:k]     # true top-K by U
    rigged_pick = sorted(u, key=u.get)[:k]                   # the WORST K — pure favouritism

    print("== candidate pool as the coordinator alone computed it ==")
    for a, s in u.items():
        print(f"   {a[:12]}...  U = {s}")
    print(f"\n   honest top-{k}: {[a[:12] + '...' for a in honest_pick]}")
    print(f"   rigged  pick : {[a[:12] + '...' for a in rigged_pick]}  <- lowest U, chosen anyway\n")

    nonce = Web3.keccak(text="n")
    sid_h = Web3.keccak(text=f"spf-honest-{w3.eth.block_number}")
    sid_r = Web3.keccak(text=f"spf-rigged-{w3.eth.block_number}")
    send(w3, c.functions.startSession(sid_h, honest_pick, nonce))
    send(w3, c.functions.startSession(sid_r, rigged_pick, nonce))
    send(w3, c.functions.closeSession(sid_h, "QmModelCID", "QmLogCID"))
    send(w3, c.functions.closeSession(sid_r, "QmModelCID", "QmLogCID"))

    rec_h = on_chain_record(c, sid_h)
    rec_r = on_chain_record(c, sid_r)

    print("== the permanent on-chain record of each ==")
    for name, rec in (("honest", rec_h), ("rigged", rec_r)):
        shape = {kk: vv for kk, vv in rec.items() if kk not in ("selected", "challenge")}
        print(f"   {name}: {shape}")
    print()

    # challenge/sessionId necessarily differ between two distinct sessions, so compare
    # everything else: that is the part an auditor would have to judge the pick by.
    comparable = ("status", "selectedCount", "respondedCount", "modelCID", "logCID")
    same = all(rec_h[f] == rec_r[f] for f in comparable)
    print(f"   identical on every audit-relevant field {comparable}: {same}")
    print("   fields that could expose the manipulation — candidate pool, U scores,")
    print("   P(attend), V, the ZKP proofs — are stored NOWHERE on chain.\n")

    stored_fields = set(rec_h) - {"selected"}
    needed = {"candidate pool", "U scores", "P(attend)", "V values", "ZKP proofs"}
    print(f"   stored on chain      : {sorted(stored_fields)}")
    print(f"   needed to audit picks: {sorted(needed)}")
    print(f"   overlap              : {sorted(stored_fields & needed) or 'none'}")
    print("   -> no observer, not even a student who was wrongly excluded, can prove")
    print("      the selection was rigged. The record is equally consistent with both.\n")

    coord_steps = [s for s, who in FLOW if who == "coordinator"]
    print("== availability half ==")
    print(f"   spec flow steps total            : {len(FLOW)}")
    print(f"   steps requiring the coordinator  : {len(coord_steps)} "
          f"({len(coord_steps) / len(FLOW) * 100:.0f}%)")
    print(f"   steps a student can do alone     : {sum(1 for _, w in FLOW if w == 'student')}")
    print(f"   steps the chain does alone       : {sum(1 for _, w in FLOW if w == 'chain')}")
    print("   with the coordinator offline, no session can start, no readiness is")
    print("   verified, no attendance is recorded — the whole system halts.")


if __name__ == "__main__":
    main()
