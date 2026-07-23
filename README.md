# Proof of Presence

Scalable blockchain-based attendance system for large online courses, using
Federated Learning for attendance prediction and Zero-Knowledge Proofs for
cheat-resistant readiness declaration.

> Course project — Cryptocurrency, SBU.

## Architecture — three independent layers

The system is split into the spec's three layers, each a self-contained folder
with its **own config** and **own tests**, runnable on its own. No layer imports
another; they connect only through their routers (the seam where an HTTP
endpoint slots in later).

```
chain/         # On-chain layer — Solidity contract on a local Hardhat node
client/        # Client layer — student device software (Python)
coordinator/   # Off-chain layer — Coordinator (Python) [built in phase 3]
```

| Layer | Tech | Status |
|---|---|---|
| `chain/` | Solidity 0.8.24, Hardhat | ✅ complete, runnable, 20 tests |
| `client/` | Python 3.11 | scaffold (phase 2) |
| `coordinator/` | Python 3.11, PyTorch (later) | scaffold (phase 3) |

## Running the chain layer

```bash
cd chain && npm install && npx hardhat test
```

See `chain/README.md` for local-node + deploy instructions.

## Design decisions (full justification in the report)

- **Not-selected ≠ absent.** Students the Coordinator never challenged produce no
  observation: their `S_hat` is left untouched and `V_i` counts only sessions
  they were selected in. Only selected students get a ground-truth label `Y`.
- **Cold start.** Initial `S_hat` is a uniform-random vector in [0,1] (allowed by
  the spec); afterwards the η-update rule takes over.
- **Local chain.** All sessions run against a local Hardhat node (public Sepolia
  RPCs are far too slow; approved by TA).
- **Layer independence.** Each layer carries its own config so it can run and be
  tested alone; the simulator that drives them end-to-end is reintroduced once
  the coordinator exists.

## Phasing

| Phase | Layer / component | State |
|---|---|---|
| 0 | project skeleton | ✅ |
| 1 | **chain** — contract, deploy, gas, tests | ✅ |
| 2 | **client** — error model, StudentClient, router | scaffold |
| 3 | **coordinator** — S_hat, V, U, greedy selection | next |
| 4 | ZKP — Circom circuit, prover (client) + verifier (coordinator) | |
| 5 | Federated Learning — MLP + FedAvg | |
| 6 | chain gateway (web3) + challenge signing + signature verify | |
| 7 | IPFS (Kubo) storage + CID anchoring | |
| 8 | orchestration — full 40-session run, 7 metrics | |
| 9 | evaluation — 3 scenarios + figures | |
| 10 | optional — security analysis + real microservices | |
