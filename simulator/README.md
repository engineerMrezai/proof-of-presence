# Simulator

The test harness that drives the whole system: it plays the environment (creates
N students, generates each session's `S_real` and true attendance), runs the
17-step session flow over HTTP against the live `coordinator` and `client`
services, computes the seven evaluation metrics, and writes the CSVs.

```
population.py     N students: keys, behavior profiles, base states, cheater flags
environment.py    S_real (Gaussian), attendance sampling, e_i (simulator-only)
orchestrator.py   one full session over HTTP (readiness -> select -> attend -> FL -> finalize)
metrics.py        FL accuracy + writes gas_logs / zkp_logs / metrics CSVs
run.py            runs M sessions of a scenario
config.yaml       N, K, M, sigma, profiles, cheater_ratio, service URLs
```

## Prerequisites (the full stack must be up)

- Hardhat node + deployed contract (`chain/`)
- Kubo daemon (`ipfs daemon`)
- Coordinator service (`coordinator/`, `python run.py`)
- Client service (`client/`, `python run.py`)

## Running the three scenarios

Each scenario should run against a **freshly started coordinator** so it begins
from a clean `S_hat` and model. `require_zkp` in `coordinator/config.yaml` gates
the no-ZKP scenario.

```bash
# Proposed + Random  (coordinator config: require_zkp: true)
python run.py proposed
python run.py random

# no-ZKP  (restart coordinator with require_zkp: false, then)
python run.py no_zkp
```

Scenarios: `proposed` (greedy U + ZKP), `random` (random K from ZKP-valid),
`no_zkp` (no verification, ~20% cheaters). Outputs land in `results/`.

## Test

```bash
pytest                # population/environment unit tests always run;
                      # the smoke test skips unless the services are up
```
