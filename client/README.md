# Client (Client Layer)

Empty scaffold. Implemented in phase 2: student device software — read `S_real`,
compute `e_i` locally, decide `ready`, generate the ZKP proof, sign the
challenge, and train the local model. `S_real` and `e_i` never leave the device.

Like the other layers it carries its own `config` and `tests/` and runs
independently.
