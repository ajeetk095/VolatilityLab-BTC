"""Number formatting that works for both $90,000 assets and $0.00001 assets."""
from __future__ import annotations

import math


def usd(x: float | None) -> str:
    if x is None or not math.isfinite(x):
        return "n/a"
    a = abs(x)
    if a >= 1000:
        return f"${x:,.0f}"
    if a >= 1:
        return f"${x:,.2f}"
    if a >= 0.01:
        return f"${x:,.4f}"
    if a == 0:
        return "$0"
    return "$" + f"{x:.8f}".rstrip("0").rstrip(".")


def pct(x: float | None, digits: int = 1, signed: bool = False) -> str:
    if x is None or not math.isfinite(x):
        return "n/a"
    return f"{x:+.{digits}%}" if signed else f"{x:.{digits}%}"


def compact_usd(x: float | None) -> str:
    if x is None or not math.isfinite(x):
        return "n/a"
    for div, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= div:
            return f"${x / div:,.2f}{suffix}"
    return f"${x:,.0f}"


def pvalue(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "n/a"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"
