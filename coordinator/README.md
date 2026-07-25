# Coordinator (Off-chain Layer)

The off-chain brain — a FastAPI service that runs the whole session: publishes
`S_hat` and `P(attend)`, verifies ZKP proofs, selects students, verifies signed
challenges, aggregates the model, and stores artifacts on IPFS. It never sees
`S_real` or `e_i`.

Layered `controller -> service -> utils`:

```
app.py                        composition root (builds the service, mounts the router)
run.py                        uvicorn entrypoint
controller/routes.py          thin HTTP routes — only call the service
service/coordinator_service.py all business logic (session flow)
service/state.py              CoordinatorState: per-student S_hat + history
utils/scoring.py              V_i and U_i
utils/selection.py            60% greedy by U, 40% random, no duplicates
utils/s_hat_update.py         the eta update rule (Y=1 up, Y=0 down), clipped
utils/clients.py              builds the Chain / IPFS clients
utils/serialization.py        model weights <-> JSON
utils/__init__.py             puts the shared packages on sys.path
```

The heavy lifting comes from the shared `packages/`: `P(attend)` and FedAvg from
`fl`, ZKP verify from `zkp`, signature verify from `signing`, the contract from
`chain-client`, storage from `ipfs`.

## Run

Needs a Hardhat node + deployed contract and a Kubo daemon (see `chain/README.md`).

```bash
cd coordinator && pip install -r requirements.txt && python run.py
```

Interactive API docs at `http://127.0.0.1:8100/docs`.

## Test

`test_logic.py` runs standalone. `test_service.py` hits the live service and
skips if it (with its node + contract + Kubo) isn't up.

```bash
pytest
```
