from __future__ import annotations


def v_value(attended_count: int, selected_count: int) -> float:
    """Participation value: successful attendances over sessions the student was
    selected in (not-invited sessions are not counted)."""
    return attended_count / selected_count if selected_count > 0 else 0.0


def utility(p_attend: float, v: float, beta1: float, beta2: float) -> float:
    """U_i = beta1 * P(attend) + beta2 * V_i."""
    return beta1 * p_attend + beta2 * v
