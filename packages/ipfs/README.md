# ipfs

Storage adapter for the coordinator: `add(bytes) -> cid` and `get(cid) -> bytes`.
`KuboClient` talks to a local Kubo daemon over its HTTP API (default `:5001`) and
returns real CIDs; the endpoint comes from `config.yaml`. `IPFSClient` is the
interface so another backend (e.g. a hosted service) can be added later without
touching the caller.

Tests run against a real Kubo daemon and skip when it isn't running:

```bash
ipfs daemon          # in another terminal
cd packages/ipfs && pytest
```
