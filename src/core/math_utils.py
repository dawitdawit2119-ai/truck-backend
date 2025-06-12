from __future__ import annotations


def constrain(X: float, a: float, b: float) -> float:
    return min(max(X, a), b)
