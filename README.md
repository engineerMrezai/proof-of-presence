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

```
config.yaml          # ALL tunable parameters (spec defaults) — no code edits needed
chain/               # Hardhat project: contract, tests, deploy scripts
offchain/            # Python: coordinator, client, simulator, fl, zkp glue
circuits/            # Circom circuits (ZKP)
tests/               # pytest suites
results/             # simulation outputs (gitignored)
docs/                # design notes for the final report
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
