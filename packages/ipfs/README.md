# ipfs

Storage adapter: `add(bytes) -> cid` and `get(cid) -> bytes`, behind an
interface so the backend (local Kubo node, or a hosted service like Pinata) can
be swapped without touching the caller. Reads its endpoint from the caller's
config. Built in phase 7.
