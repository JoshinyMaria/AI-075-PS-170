"""Time-interval helpers. Intervals are half-open [start, end): touching ends do NOT overlap."""
from __future__ import annotations


def overlaps(s1, e1, s2, e2) -> bool:
    """True if [s1, e1) and [s2, e2) share any time."""
    return s1 < e2 and s2 < e1


def max_concurrency(intervals) -> int:
    """Largest number of intervals active at the same moment. intervals = [(start, end), ...]."""
    events = []
    for s, e in intervals:
        if s < e:
            events.append((s, 1))
            events.append((e, -1))
    events.sort()                      # at equal times, -1 (end) sorts before +1 (start)
    peak = cur = 0
    for _, delta in events:
        cur += delta
        peak = max(peak, cur)
    return peak


def clip(s, e, lo, hi):
    """Clip [s, e) to the window [lo, hi)."""
    return max(s, lo), min(e, hi)
