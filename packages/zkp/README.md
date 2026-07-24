# zkp

Zero-knowledge proof that `e_i < epsilon_max` without revealing `S_real` or
`e_i`. Circom circuit + snarkjs (Groth16).

`e_i = a1·(E-Ehat)² + a2·(Q-Qhat)² + a3·(D-Dhat)²` (weighted MSE). Every value is
fixed-point at scale 1000. The private witness is `E,Q,D` (range-checked to
[0,1000]); public inputs are `Ehat,Qhat,Dhat,a1,a2,a3,eps`. The circuit enforces
`ok === 1`, so a proof exists only when `e_i < eps` — a student who really has
`e_i >= eps` cannot produce one.

- `prove(...)` — client half; needs `S_real`. Returns proof, public signals, and
  `prove_ms`. Raises `ProofGenerationError` when `e_i >= eps`.
- `verify(...)` — coordinator half; needs only the proof + public signals.
  Returns `valid` and `verify_ms`. (The caller logs these times to
  `zkp_logs.csv`, and must also check the public inputs match the session.)

## Setup

```bash
# 1. install circom (binary) from github.com/iden3/circom/releases
# 2. install snarkjs + circomlib
npm install
# 3. compile the circuit + trusted setup
bash build.sh          # writes build/
```

## Test

```bash
pytest                 # encode tests always run; pipeline tests run once build/ exists
```

## Note (for the report / optional phase)

The circuit proves knowledge of *some* `S_real` satisfying the bound, but does
not bind it to the student's real device state — a cheater could input
`E=Ehat, Q=Qhat, D=Dhat` (`e_i = 0`). This is outside the spec's threat model
(which only prevents declaring ready without doing the computation); a real fix
commits `S_real` in advance (e.g. a Pedersen commitment) or uses hardware
attestation.
