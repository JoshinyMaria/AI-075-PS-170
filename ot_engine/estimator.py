"""BR-05 duration estimate (Member B)."""
from __future__ import annotations
import math
from statistics import mean

MIN_SURGEON_CASES = 3
LAST_N = 10
ASA_UPLIFT = 1.15
ROUND_TO = 15


def round_up(minutes: float, step: int = ROUND_TO) -> int:
    # round(.., 6) removes float noise such as 23.000000000000004 before ceil
    return int(math.ceil(round(minutes / step, 6)) * step)


def estimate(request, history) -> int:
    """Mean of the surgeon's last 10 durations for the procedure (needs >= 3 cases), else the
    procedure mean over all surgeons. +15% for ASA >= 3. Rounded up to 15 minutes."""
    same = [h for h in history if h.procedure == request.procedure]
    mine = sorted((h for h in same if h.surgeon_id == request.surgeon_id),
                  key=lambda h: h.date)[-LAST_N:]
    if len(mine) >= MIN_SURGEON_CASES:
        base = mean(h.duration_min for h in mine)
    elif same:
        base = mean(h.duration_min for h in same)
    else:
        raise ValueError(f"no history for procedure {request.procedure}")
    if request.asa >= 3:
        base *= ASA_UPLIFT
    return round_up(base)


def apply_estimates(requests, history):
    """Sets duration_min on every request. Returns (usable_requests, errors)."""
    ok, errors = [], []
    for r in requests:
        try:
            r.duration_min = estimate(r, history)
            ok.append(r)
        except ValueError as e:
            errors.append(f"case {r.case_id}: {e}")
    return ok, errors
