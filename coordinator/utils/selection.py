from __future__ import annotations

import math


def select(candidates: list[int], u_scores: dict[int, float], k: int, greedy_ratio: float, rng) -> list[int]:
    """60% greedy by U (descending), 40% random from the rest, no duplicates.
    If eligible candidates are fewer than needed, take all available."""
    if len(candidates) <= k:
        return list(candidates)

    greedy_count = math.floor(k * greedy_ratio + 1e-9)
    random_count = k - greedy_count

    ordered = sorted(candidates, key=lambda c: u_scores[c], reverse=True)
    greedy_selected = ordered[:greedy_count]

    picked = set(greedy_selected)
    remaining = [c for c in candidates if c not in picked]
    if len(remaining) <= random_count:
        random_selected = remaining
    else:
        idx = rng.choice(len(remaining), size=random_count, replace=False)
        random_selected = [remaining[i] for i in idx]

    return greedy_selected + random_selected
