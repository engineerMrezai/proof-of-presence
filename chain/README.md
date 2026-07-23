# Chain (On-chain Layer)

`AttendanceSessionRegistry` — the only data that must be tamper-proof: session
start/close, the challenge, students' signed responses, and the IPFS CIDs.
`Challenge = keccak256(sessionId || nonce)`, exactly as the spec.

Runs fully locally on a Hardhat node — no testnet, no deployment to a public
chain required.

## Install

```bash
cd chain
npm install
```

## Test (with gas report)

```bash
npx hardhat test
```

20 tests cover the full lifecycle, access control, the challenge formula, and
every revert path. The gas table is printed on each run.

## Run locally and deploy

```bash
# terminal 1 — start a local node on 127.0.0.1:8545
npx hardhat node

# terminal 2 — deploy against it (writes deployment.local.json)
npx hardhat run scripts/deploy.js --network localhost
```

`deployment.local.json` holds the deployed address + coordinator account for the
off-chain layers to connect to.

## Public functions

| Function | Caller | Purpose |
|---|---|---|
| `startSession(sessionId, selected[], nonce)` | coordinator | open session, publish challenge |
| `submitResponse(sessionId, student, signature)` | relayed | record a signed challenge |
| `closeSession(sessionId, modelCID, logCID)` | coordinator | close + anchor IPFS CIDs |

Read views: `getSession`, `getSelectedStudents`, `getResponse`, `isSelected`.
