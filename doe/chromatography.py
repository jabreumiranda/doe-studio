"""Chromatographic response helpers (resolution, plates) from peak measurements."""
from __future__ import annotations


def resolution_half_height(
    tr1: float | None,
    wh1: float | None,
    tr2: float | None,
    wh2: float | None,
) -> float | None:
    """EP/USP resolution from width at half-height.

    Rs = 1.18 * |tR2 - tR1| / (Wh1 + Wh2)

    Uses absolute retention-time difference so the value does not depend on
    elution order. Each Wh must belong to the analyte whose tR is paired with it.
    """
    if None in (tr1, wh1, tr2, wh2):
        return None
    if wh1 <= 0 or wh2 <= 0:
        return None
    return 1.18 * abs(tr2 - tr1) / (wh1 + wh2)


def theoretical_plates_half_height(tr: float | None, wh: float | None) -> float | None:
    """N = 5.54 * (tR / Wh)^2 using width at half-height."""
    if tr is None or wh is None or wh <= 0 or tr <= 0:
        return None
    return 5.54 * (tr / wh) ** 2
