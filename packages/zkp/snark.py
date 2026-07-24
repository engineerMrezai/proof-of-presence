from __future__ import annotations

import subprocess
from pathlib import Path

PKG = Path(__file__).resolve().parent
BUILD = PKG / "build"
_CLI = PKG / "node_modules" / "snarkjs" / "build" / "cli.cjs"


def run_snarkjs(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", str(_CLI), *args], capture_output=True, text=True)


def is_built() -> bool:
    return (
        (BUILD / "circuit_final.zkey").exists()
        and (BUILD / "verification_key.json").exists()
        and (BUILD / "circuit_js" / "circuit.wasm").exists()
    )
