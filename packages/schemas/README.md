# schemas

Shared message shapes exchanged between layers — the interface contract, like an
ABI but for the off-chain messages. Pure dataclasses (no dependencies), each with
`to_dict`/`from_dict` and `to_json`/`from_json` for passing over the wire.

- `ReadinessPackage` — client to coordinator: `(student_id, ready, proof)`;
  `proof` is set only when `ready == 1`.
- `GasBreakdown` — per-session gas (start / submit / close) with a `total`.
- `SessionReport` — end-of-session summary carrying the seven evaluation metrics
  and the IPFS CIDs.
