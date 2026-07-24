from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from encode import SCALE, encode_inputs
from snark import BUILD, run_snarkjs


class ProofGenerationError(RuntimeError):
    pass


def prove(s_real, s_hat, alphas, eps_max, scale: int = SCALE) -> dict:
    """Client half — needs S_real (the witness). Returns the proof, its public
    signals, and the generation time in ms. Raises if e_i >= eps_max (the
    circuit enforces ok === 1, so no witness exists)."""
    inputs = encode_inputs(s_real, s_hat, alphas, eps_max, scale)
    work = Path(tempfile.mkdtemp(prefix="zkp_prove_"))
    (work / "input.json").write_text(json.dumps(inputs))
    wasm = BUILD / "circuit_js" / "circuit.wasm"
    zkey = BUILD / "circuit_final.zkey"

    start = time.perf_counter()
    w = run_snarkjs("wtns", "calculate", str(wasm), str(work / "input.json"), str(work / "witness.wtns"))
    if w.returncode != 0:
        raise ProofGenerationError(f"witness generation failed (e_i >= eps_max?): {w.stderr.strip()}")
    p = run_snarkjs(
        "groth16", "prove", str(zkey), str(work / "witness.wtns"),
        str(work / "proof.json"), str(work / "public.json"),
    )
    if p.returncode != 0:
        raise ProofGenerationError(f"proving failed: {p.stderr.strip()}")
    prove_ms = (time.perf_counter() - start) * 1000

    return {
        "proof": json.loads((work / "proof.json").read_text()),
        "public": json.loads((work / "public.json").read_text()),
        "prove_ms": prove_ms,
    }
