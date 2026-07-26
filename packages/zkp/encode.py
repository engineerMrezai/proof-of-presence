from __future__ import annotations

SCALE = 1000


def to_fixed(x: float, scale: int = SCALE) -> int:
    return round(x * scale)


def encode_inputs(s_real, s_hat, alphas, eps_max, scale: int = SCALE) -> dict:
    """Circuit input.json: everything as fixed-point integers (as strings)."""
    keys = ["E", "Q", "D"]
    hats = ["Ehat", "Qhat", "Dhat"]
    alph = ["a1", "a2", "a3"]
    out = {}
    for k, v in zip(keys, s_real):
        out[k] = str(to_fixed(v, scale))
    for k, v in zip(hats, s_hat):
        out[k] = str(to_fixed(v, scale))
    for k, v in zip(alph, alphas):
        out[k] = str(to_fixed(v, scale))
    out["eps"] = str(to_fixed(eps_max, scale))
    return out


def expected_public(s_hat, alphas, eps_max, scale: int = SCALE) -> list[str]:
    """The public signals a proof MUST carry for this student, in circuit order:
    [ok, Ehat, Qhat, Dhat, a1, a2, a3, eps]. Comparing against this is what stops
    a valid proof issued for one student being replayed by another."""
    vals = [1] + [to_fixed(v, scale) for v in (*s_hat, *alphas, eps_max)]
    return [str(v) for v in vals]


def error_real(s_real, s_hat, alphas) -> float:
    return sum(a * (r - h) ** 2 for a, r, h in zip(alphas, s_real, s_hat))


def error_scaled(inputs: dict) -> int:
    """Mirrors the circuit's integer arithmetic; result is e_real * scale^3."""
    d = [int(inputs[k]) - int(inputs[h]) for k, h in (("E", "Ehat"), ("Q", "Qhat"), ("D", "Dhat"))]
    a = [int(inputs["a1"]), int(inputs["a2"]), int(inputs["a3"])]
    return sum(ai * di * di for ai, di in zip(a, d))


def rhs_scaled(inputs: dict, scale: int = SCALE) -> int:
    return int(inputs["eps"]) * scale * scale
