# zkp

Zero-knowledge proof of `e_i < epsilon_max` without revealing `S_real` or `e_i`.
Circom circuit + `prove(...)` (client, needs the witness `S_real`) and
`verify(...)` (coordinator, needs only the proof + public inputs). Built in
phase 4 — requires `circom` + `snarkjs` installed.
