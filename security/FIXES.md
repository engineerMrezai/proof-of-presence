# Bonus phase — architecture fixes

Branch `bonus-fixes`. Every item here is a weakness of the **project's design**, not of
our implementation: each one survives a faithful reading of the spec. Our own
implementation choices (seeded nonce, `from_block=0`, no auth on the HTTP services,
the `V_i` denominator) are deliberately excluded — they are discussed in the report
instead.

Run `python security/verify_fixes.py` to re-run every attack against the fixed code
(needs a Hardhat node with this branch's contract deployed). Figures:
`python security/plot_fixes.py` → `security/figures/fixes.png`.

## Fixed

### 1 + 2. Challenge not bound to the student, and `submitResponse` trusted its caller

The spec defines `Challenge = hash(sessionID ‖ nonce)` — one value shared by every
selected student — and puts signature checking in the coordinator, off-chain. The
contract therefore accepted any non-empty blob from any sender, so an outsider could
store junk in a student's slot and lock the real response out forever
(`AlreadyResponded`), or relay a signature they had seen.

Fix: the challenge is now derived per student,
`keccak256(sessionId ‖ nonce ‖ studentAddress)`, exposed as `challengeFor()`, and
`submitResponse` runs `ecrecover` on-chain and requires the recovered address to equal
the student (with the malleable upper-half-order `s` rejected). The event now carries
the nonce and each student derives its own challenge.

Result: forged blobs and cross-student replays revert; a genuine signature is still
accepted from any relayer, so the coordinator keeps no special privilege here.

### 3. ZKP proof not bound to the submitter

The circuit's public inputs are `S_hat, α, ε` — no identity — and the coordinator called
`zkp_verify` without checking whose proof it was. A valid proof lifted from another
student verified fine and admitted the thief to the candidate pool.

Fix: `encode.expected_public()` reconstructs the exact public-signal vector the
coordinator published for that student, and `submit_readiness` rejects the package
unless the proof's signals match. Per-student `S_hat` makes this binding. No circuit
rebuild was needed.

### 5. `ΔW` accepted unconditionally (model poisoning)

The spec mandates a plain unweighted FedAvg with no bound, so one participant among
`K = 20` could send `-ΔW × 1000` and dictate the global model — and since `P(attend)`
feeds `U_i`, that corrupts selection too. ZKP and signatures do nothing here: the
attacker is a legitimately selected, genuinely present student.

Fix: `fedavg(deltas, max_norm, robust)` clips each `ΔW` to an L2 bound and replaces the
mean with a coordinate-wise median, which a minority cannot drag. Enabled through
`coordinator/config.yaml → aggregation`.

Measured: max shift a single attacker can cause in `P(attend)` drops from **0.555 to
0.0018 (~300×)**, while honest-only accuracy is unchanged.

### 6. `ΔW` leaks `S_real` (privacy claim broken)

The spec promises the device state never reaches the coordinator, but for the first
Linear layer `grad_W1[j,:] = grad_b1[j]·x`, so `ΔW1[j,:] / Δb1[j]` returns the input
directly. With a one-entry history — every student's first selected session — recovery
is exact.

Fix: `train_local(..., clip_norm, noise_std)` clips then adds Gaussian noise **on the
device** before `ΔW` leaves. Enabled through `client/config.yaml →
federated_learning`.

Measured: reconstruction error rises from **6.5e-07 to a median 0.62** over 30 trials —
no usable reconstruction.

## Not fixed — outside what we can do here

### 4. Proof not bound to the *real* device state

The circuit proves "I know some `(E,Q,D)` whose weighted error is under `ε`". Nothing
ties that witness to the machine's actual sensors, so a student can simply feed
`S_real = S_hat`, get `e_i = 0`, and produce a perfectly valid proof while its real
device is in any state at all.

This cannot be closed inside the circuit, because the gap is between the circuit and
the physical world. A real fix needs an outside root of trust: either the device
commits to `S_real` before `S_hat` is published (a Pedersen commitment anchored
on-chain, with the circuit proving it opened that commitment), or hardware attestation
(TPM/TEE) signs the sensor reading so the circuit can verify a manufacturer signature.
Both require infrastructure we do not have in this project.

### 7. The coordinator is a single point of failure

It alone holds `S_hat`, scores `U`, runs the selection, verifies every proof,
aggregates the model and writes the record — 11 of the spec's 17 flow steps depend on
trusting it. ZKP constrains what a *student* may claim and nothing constrains the
coordinator. `security/proof_coordinator_spf.py` shows an honest selection and a rigged
one producing on-chain records that are identical on every audit-relevant field: the
chain stores the outcome and never the candidate pool, the `U` scores or the proofs, so
a wrongly-excluded student cannot prove anything.

Fixing this properly means removing the single party, not patching it: several
coordinators with BFT agreement on the selection, or moving selection on-chain, or
having the coordinator publish a ZKP that it really picked the true top-K from the
committed candidate set, plus a VRF for the random 40 %. Each is a redesign of the
trust model rather than a code change, so we describe it and leave it out.

A partial, cheap mitigation worth noting: anchoring `keccak(candidate set ‖ U scores)`
on-chain at selection time would at least make a rigged pick *detectable* after the
fact, without changing who does the work.
