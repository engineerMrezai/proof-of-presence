# Proof of Presence

Scalable blockchain-based attendance system for large online courses, using
Federated Learning for attendance prediction and Zero-Knowledge Proofs for
cheat-resistant readiness declaration.

> Course project — Cryptocurrency, SBU.

## Architecture

| Layer | Component | Tech |
|---|---|---|
| On-chain | `AttendanceSessionRegistry` smart contract | Solidity 0.8.24, Hardhat (local node) |
| Off-chain | Coordinator, Student Client, Simulator | Python 3.11 |
| ML | Attendance MLP (3→8 ReLU→1 Sigmoid) + FedAvg | PyTorch |
| ZKP | Proof of `e_i < ε_max` without revealing `S_real`/`e_i` | Circom + snarkjs (Groth16) |
| Storage | Models, session reports, result JSONs | IPFS (local Kubo node) |

## Repository layout

Each layer is a top-level package so the trust boundaries hold at the directory
level. The client never imports the coordinator; the simulator is the harness
that drives every layer over its own interface (like an integration test at the
router level, not inside a service).

Each layer owns its logic, a `router` (the only interface other layers call —
the seam where an HTTP endpoint slots in later), and its own `tests/`.

```
config.yaml            # ALL tunable parameters (spec defaults) — no code edits needed
common/                # shared config loader (no business logic)
  config.py
  tests/
chain/                 # On-chain layer — Hardhat: contract, deploy, test/
  contracts/  scripts/  test/
coordinator/           # Off-chain layer — Coordinator (S_hat, selection, FedAvg, verify)
client/                # Client layer — student device (independent; future UI/port)
  student_client.py  error_model.py  router.py  tests/
simulator/             # Test harness — plays N students, wires the layers' routers
  student.py  state.py  tests/
circuits/              # Circom circuits (ZKP): client=prover, coordinator=verifier
results/               # simulation outputs (gitignored)
docs/                  # design notes for the final report
```

## Prerequisites

- Node.js ≥ 20, Python ≥ 3.11
- Later phases: `circom` + `snarkjs` (ZKP), Kubo `ipfs` daemon (storage)

## Setup

```bash
pip install -r requirements.txt
cd chain && npm install
```

## Running tests

```bash
# Python unit/integration tests
pytest

# Smart-contract tests (with gas report)
cd chain && npx hardhat test
```

## Design decisions (summary — full justification in the report)

- **Not-selected ≠ absent.** Students the Coordinator never challenged produce
  no attendance observation: their `S_hat` is left untouched and `V_i` is
  computed only over sessions in which they were selected. Only selected
  students receive a ground-truth label `Y`.
- **Cold start.** Initial `S_hat` is a uniform-random vector in [0,1]
  (explicitly permitted by the spec); afterwards the η-update rule takes over.
- **Local chain.** All 40 sessions run against a local Hardhat node
  (public Sepolia RPCs are far too slow for the full simulation; approved by TA).
