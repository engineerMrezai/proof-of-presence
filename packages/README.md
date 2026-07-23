# Shared packages

Independently distributable libraries. Each is a self-contained unit that could
be published (e.g. `pip install`) and installed wherever it is needed — so a
layer on its own server installs only the packages it uses, rather than reaching
into another layer's files.

The rule for what lives here: **infrastructure and reusable tooling** (gateways,
adapters, crypto, models, message schemas) become packages; **domain/business
logic** stays inside its layer (`S_hat`/`V`/`U`/selection in `coordinator/`,
`e_i`/`S_real` in `client/`).

Two kinds of sharing:

- **Interface sharing** — `schemas`: the data/message shapes exchanged between
  layers. Like an ABI or an OpenAPI schema; everyone uses it freely.
- **Capability sharing, gated by inputs** — `signing`, `zkp`, `fl`: the same
  code ships to both sides, but *what you can actually do depends on which
  secret input you hold*, not on which file you have. This is the JWT model:
  everyone imports the library, but only the holder of the private key can
  `sign`; anyone with the public key can `verify`. Security comes from the
  secret **input** (private key, or the ZKP witness `S_real`), never from hiding
  the code (Kerckhoffs's principle).

| Package | Purpose | Installed by | 
|---|---|---|---|
| `schemas` | message/data shapes between layers | client, coordinator | 
| `signing` | `sign` (private key) / `verify` (public key) | client, coordinator | 
| `zkp` | `prove` (needs `S_real`) / `verify` (proof + public inputs) | client, coordinator | 
| `fl` | shared MLP + `train_local` / `fedavg` | client, coordinator |
| `chain-client` | web3 gateway to the contract | coordinator |
| `ipfs` | storage adapter (Kubo / hosted), swappable | coordinator |

A package installed by only one layer today (e.g. `chain-client`, `ipfs`) still
belongs here because it is a distributable unit, not that layer's business logic
— and a second consumer can install it later without moving code.

A layer importing a package does **not** mean it runs both halves. Just as a
verifier-only service imports the whole JWT library yet never calls `sign`
(it has no signing key), the coordinator never calls `prove` — it has no
`S_real` to feed it.
