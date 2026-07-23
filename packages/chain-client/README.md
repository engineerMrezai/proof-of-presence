# chain-client

web3 gateway to the `AttendanceSessionRegistry` contract: a thin library that
wraps `startSession` / `submitResponse` / `closeSession` and the read views.
Installed wherever a layer needs to talk to the chain (the coordinator today).
Reads the RPC URL and contract address from the caller's config, so switching
from a local Hardhat node to a real network is a config change. Built in phase 6.
