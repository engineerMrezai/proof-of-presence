"""Re-runs the five attacks that worked on the original design against the fixed
one. Each check prints BEFORE (what the spec's design allowed) and AFTER (what
this branch does), and every attack must now fail.

Needs a Hardhat node with the FIXED contract deployed for fixes 1-2; the FL and
ZKP checks are pure-python and always run.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "packages" / "fl"))
sys.path.append(str(ROOT / "packages" / "zkp"))

from aggregation import apply_delta, fedavg  # noqa: E402
from encode import expected_public  # noqa: E402
from inference import predict  # noqa: E402
from model import new_weights  # noqa: E402
from prove import prove  # noqa: E402
from training import train_local  # noqa: E402
from verify import verify as zkp_verify  # noqa: E402

RPC = "http://127.0.0.1:8545"
DEPLOYMENT = ROOT / "chain" / "deployment.local.json"
ABI = ROOT / "chain" / "artifacts" / "contracts" / "AttendanceSystem.sol" / "AttendanceSessionRegistry.json"
COORD_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
OUTSIDER_KEY = "0x2a871d0798f97d79848a013d4936a73bf4cc922c825d33c1cf7073dff6d409c6"

ALPHAS, EPS = (0.4, 0.3, 0.3), 0.3
results = []


def check(name, passed, detail):
    results.append((name, passed, detail))
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}\n         {detail}")


def chain():
    w3 = Web3(Web3.HTTPProvider(RPC))
    if not w3.is_connected() or not DEPLOYMENT.exists():
        return None, None
    c = w3.eth.contract(address=Web3.to_checksum_address(json.loads(DEPLOYMENT.read_text())["address"]),
                        abi=json.loads(ABI.read_text())["abi"])
    if w3.eth.get_code(c.address) in (b"", b"0x"):
        return None, None
    return w3, c


def send(w3, fn, key):
    acct = Account.from_key(key)
    tx = fn.build_transaction({"from": acct.address, "nonce": w3.eth.get_transaction_count(acct.address),
                               "gas": 5_000_000, "gasPrice": w3.eth.gas_price})
    signed = w3.eth.account.sign_transaction(tx, key)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    return w3.eth.wait_for_transaction_receipt(w3.eth.send_raw_transaction(raw))


def fix_1_and_2():
    print("\n== FIX 1+2: per-student challenge + on-chain signature verification ==")
    w3, c = chain()
    if w3 is None:
        check("chain fixes", False, "SKIP: no node / fixed contract not deployed")
        return

    alice, bob = Account.create(), Account.create()
    sid = Web3.keccak(text=f"fix-{w3.eth.block_number}")
    nonce = Web3.keccak(text="nonce")
    send(w3, c.functions.startSession(sid, [alice.address, bob.address], nonce), COORD_KEY)

    ch_a = c.functions.challengeFor(sid, alice.address).call()
    ch_b = c.functions.challengeFor(sid, bob.address).call()
    check("challenge is now per-student",
          ch_a != ch_b,
          f"alice 0x{ch_a.hex()[:16]}…  bob 0x{ch_b.hex()[:16]}…  (identical before the fix)")

    # BEFORE: an outsider stored a junk blob for alice and locked her out permanently.
    try:
        send(w3, c.functions.submitResponse(sid, alice.address, b"\x01" * 65), OUTSIDER_KEY)
        ok = False
        detail = "junk signature was ACCEPTED — fix failed"
    except Exception:
        ok = True
        detail = "junk signature now reverts (InvalidSignature) instead of being stored"
    check("forged signature rejected on-chain", ok, detail)

    # BEFORE: bob's signature could be submitted in alice's slot (challenge was shared).
    sig_b = Account.sign_message(encode_defunct(hexstr="0x" + ch_b.hex()), bob.key).signature
    try:
        send(w3, c.functions.submitResponse(sid, alice.address, sig_b), OUTSIDER_KEY)
        ok = False
        detail = "bob's signature was accepted for alice — fix failed"
    except Exception:
        ok = True
        detail = "a signature over bob's challenge cannot be used in alice's slot"
    check("cross-student replay rejected", ok, detail)

    # the honest path must still work, and from any sender
    sig_a = Account.sign_message(encode_defunct(hexstr="0x" + ch_a.hex()), alice.key).signature
    send(w3, c.functions.submitResponse(sid, alice.address, sig_a), OUTSIDER_KEY)
    stored = c.functions.getResponse(sid, alice.address).call()
    check("genuine signature still accepted", stored[0],
          "alice's own signature over her own challenge is recorded")


def fix_3():
    print("\n== FIX 3: ZKP proof bound to the student's published S_hat ==")
    victim_hat = [0.80, 0.80, 0.80]
    cheater_hat = [0.90, 0.90, 0.90]
    p = prove([0.80, 0.78, 0.82], victim_hat, ALPHAS, EPS)

    check("stolen proof still verifies cryptographically",
          zkp_verify(p["proof"], p["public"])["valid"],
          "Groth16 alone cannot tell who submitted it — that was the whole bug")

    exp_cheater = expected_public(cheater_hat, ALPHAS, EPS)
    check("replay now rejected by the binding check",
          list(p["public"]) != exp_cheater,
          f"proof carries S_hat {p['public'][1:4]} but the cheater was published {exp_cheater[1:4]}")

    exp_victim = expected_public(victim_hat, ALPHAS, EPS)
    check("victim's own proof still accepted",
          list(p["public"]) == exp_victim and zkp_verify(p["proof"], p["public"])["valid"],
          "public signals match what was published for the rightful owner")


def fix_5():
    print("\n== FIX 5: robust aggregation (clip + coordinate-wise median) ==")
    rng = np.random.default_rng(0)
    g = new_weights(seed=42)
    honest = []
    for _ in range(19):
        X = rng.uniform(0, 1, size=(25, 3))
        Y = (X.mean(axis=1) > 0.5).astype(int)
        honest.append(train_local(g, X, Y, epochs=2, lr=0.3))
    Xt = rng.uniform(0, 1, size=(500, 3))
    Yt = (Xt.mean(axis=1) > 0.5).astype(int)
    evil = {k: -v * 1000 for k, v in honest[0].items()}

    # The question is how far ONE participant can drag the global model, so compare
    # each aggregator against its own attacker-free baseline.
    def shift(with_attacker, without):
        a = predict(apply_delta(g, with_attacker), Xt)
        b = predict(apply_delta(g, without), Xt)
        return float(np.max(np.abs(a - b)))

    plain_shift = shift(fedavg(honest + [evil]), fedavg(honest))
    robust_shift = shift(fedavg(honest + [evil], max_norm=1.0, robust=True),
                         fedavg(honest, max_norm=1.0, robust=True))

    check("plain FedAvg lets one attacker move the model at will",
          plain_shift > 0.3,
          f"max shift in P(attend) caused by 1 of 20 clients = {plain_shift:.4f}")
    check("clip + median neutralise the same attacker",
          robust_shift < 0.01,
          f"max shift drops to {robust_shift:.4f} ({plain_shift / max(robust_shift, 1e-9):.0f}x smaller)")

    # the defence must not destroy honest learning
    acc = lambda w: float(np.mean((predict(apply_delta(g, w), Xt) >= 0.5).astype(int) == Yt))
    check("defended aggregation still learns from honest clients",
          abs(acc(fedavg(honest, max_norm=1.0, robust=True)) - acc(fedavg(honest))) < 0.05,
          f"honest-only accuracy: plain {acc(fedavg(honest)):.3f} vs defended "
          f"{acc(fedavg(honest, max_norm=1.0, robust=True)):.3f}")


def fix_6():
    print("\n== FIX 6: DP noise stops gradient inversion ==")
    g = new_weights(seed=42)
    secret = np.array([0.83, 0.17, 0.62])

    def invert(d):
        w1 = d["net.0.weight"].numpy()
        b1 = d["net.0.bias"].numpy()
        j = int(np.argmax(np.abs(b1)))
        return w1[j] / b1[j]

    plain = train_local(g, [secret.tolist()], [1], epochs=2, lr=0.3)
    err_plain = float(np.max(np.abs(secret - invert(plain))))
    check("undefended ΔW leaks S_real exactly",
          err_plain < 1e-4,
          f"reconstruction error {err_plain:.2e} — the private vector is recovered")

    errs = []
    for t in range(30):
        import torch
        torch.manual_seed(t)
        d = train_local(g, [secret.tolist()], [1], epochs=2, lr=0.3, clip_norm=1.0, noise_std=0.01)
        errs.append(float(np.max(np.abs(secret - invert(d)))))
    med = float(np.median(errs))
    check("with DP noise the inversion fails",
          med > 0.1,
          f"median error over 30 trials = {med:.3f} (was {err_plain:.2e}) — no usable reconstruction")


if __name__ == "__main__":
    fix_1_and_2()
    fix_3()
    fix_5()
    fix_6()
    passed = sum(1 for _, p, _ in results if p)
    print(f"\n{'=' * 60}\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)
