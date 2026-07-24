from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from snark import BUILD, run_snarkjs


def verify(proof: dict, public: list) -> dict:
    """Coordinator half — needs only the proof and its public signals. Returns
    whether the proof is valid and the verification time in ms."""
    work = Path(tempfile.mkdtemp(prefix="zkp_verify_"))
    (work / "proof.json").write_text(json.dumps(proof))
    (work / "public.json").write_text(json.dumps(public))
    vkey = BUILD / "verification_key.json"

    start = time.perf_counter()
    r = run_snarkjs("groth16", "verify", str(vkey), str(work / "public.json"), str(work / "proof.json"))
    verify_ms = (time.perf_counter() - start) * 1000

    valid = r.returncode == 0 and "OK!" in (r.stdout + r.stderr)
    return {"valid": valid, "verify_ms": verify_ms}
