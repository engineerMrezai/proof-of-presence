import sys
from pathlib import Path

_PKGS = Path(__file__).resolve().parents[2] / "packages"
for _n in ("zkp", "signing", "fl", "schemas", "chain-client"):
    _p = str(_PKGS / _n)
    if _p not in sys.path:
        sys.path.append(_p)
