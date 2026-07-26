# Security analysis (optional bonus phase)

Reproducible proofs for the weaknesses reported in the final report. Every claim
here is measured, not argued — each script prints its evidence and writes a figure
to `figures/`.

A weakness only counts for the bonus if it survives a *correct* implementation of
the spec, so each finding is labelled accordingly.

| script | finding | needs |
|---|---|---|
| `proof_gradient_leak.py` | ΔW reveals S_real exactly — the spec's privacy claim does not hold | nothing |
| `proof_fl_poisoning.py` | one of K students can dictate the global model (plain FedAvg) | nothing |
| `proof_zkp_replay.py` | a valid proof replayed verbatim is accepted for another student | built ZKP circuit |
| `proof_challenge_presence.py` | the challenge proves key possession, not presence; open `submitResponse` allows a lock-out | Hardhat node + deployed contract |
| `proof_coordinator_spf.py` | a rigged selection is indistinguishable from an honest one on chain | Hardhat node + deployed contract |
| `plot_summary.py` | overview: which attacks the spec's threat model actually covers | nothing |

## Running

```bash
cd security
python proof_gradient_leak.py
python proof_fl_poisoning.py
python proof_zkp_replay.py
python plot_summary.py

# these two need the chain up:
#   cd chain && npx hardhat node
#   cd chain && npx hardhat run scripts/deploy.js --network localhost
python proof_challenge_presence.py
python proof_coordinator_spf.py
```

The chain-backed scripts exit with a `SKIP:` message instead of failing when the
node or contract is missing.

## Spec gaps vs our implementation

**Spec/architecture gaps** — these are the bonus material; they remain even if the
spec is implemented perfectly:

1. ΔW leaks the private state (contradicts the spec's stated privacy goal).
2. Plain FedAvg has no defence against a malicious update.
3. The ZKP has no binding to student identity, so proofs are transferable.
4. The ZKP has no binding to the real device state, so S_real can be fabricated.
5. `challenge = hash(sessionId ‖ nonce)` has no per-student component, and the spec
   puts signature verification off-chain, so `submitResponse` accepts anything.
6. Selection is unverifiable — the chain records the outcome, never the inputs.

**Our own implementation notes** — worth stating for honesty, but not bonus findings:

- The nonce comes from a seeded RNG so runs stay reproducible; production wants a CSPRNG.
- `listen_for_session` polls from block 0 each call.
- `/aggregate` accepts a bare list of deltas with no student id, so we cannot even
  check the submitter was selected — fix this before the spec-level poisoning issue.
- The FastAPI services carry no authentication. The HTTP topology was our own design
  decision, not something the spec asks for, so this gap is ours to own.
