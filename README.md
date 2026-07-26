# Proof of Presence

Scalable blockchain-based attendance system for large online courses, using
Federated Learning for attendance prediction and Zero-Knowledge Proofs for
cheat-resistant readiness declaration.

> Course project — Cryptocurrency, SBU.

## Architecture — three independent layers

The system is split into the spec's three layers, each a self-contained folder
with its **own config** and **own tests**, runnable on its own. A layer never
imports another layer; they connect only through routers (the seam where an HTTP
endpoint slots in later) and through the shared `packages/`.

```
chain/         # On-chain layer — Solidity contract on a local Hardhat node
client/        # Client layer — student device software (Python)
coordinator/   # Off-chain layer — Coordinator (Python)
packages/      # Independently distributable libraries (pip-installable units):
               #   schemas, signing, zkp, fl, chain-client, ipfs
               #   see packages/README.md
```

`packages/` holds infrastructure and reusable tooling — gateways, adapters,
crypto, models, message schemas — each a self-contained unit a layer installs on
its own server. Domain/business logic stays inside its layer. For the shared
crypto (`signing`, `zkp`, `fl`) capability is gated by which secret input you
hold (private key, or the ZKP witness `S_real`), not by which file you have —
the JWT model. Layers depend on `packages/`, never on each other.

| Layer | Tech | Status |
|---|---|---|
| `chain/` | Solidity 0.8.24, Hardhat | complete, runnable, 20 tests |
| `client/` | Python 3.11 | scaffold |
| `coordinator/` | Python 3.11 | scaffold |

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
