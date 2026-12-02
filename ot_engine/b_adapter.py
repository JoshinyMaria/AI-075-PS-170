"""Temporary, replaceable adapters for Member B's scheduler-owned checks."""
from __future__ import annotations

from .models import Case, Theatre


def is_infectious(case: Case, state=None) -> bool:
    """Prefer live overlay metadata, then tolerate an optional legacy Case attribute."""
    if state is not None:
        info = state.info.get(case.case_id)
        if info is not None and info.infectious is not None:
            return info.infectious
    return bool(getattr(case, "infectious", False))


def _fallback_turnover_minutes(after_case: Case, theatre: Theatre, state=None) -> int:
    """BR-06 fallback: 60 cardiac, otherwise 45 after infectious, else 30."""
    if theatre.type.lower() == "cardiac":
        return 60
    if is_infectious(after_case, state):
        return 45
    return 30


turnover_minutes = _fallback_turnover_minutes


def _fallback_handle_overrun(event):
    """BR-08 fallback result; actual overrun processing belongs to Member B."""
    return {"status": "DEFERRED_TO_MEMBER_B", "case_id": event.case_id}


handle_overrun = _fallback_handle_overrun


class BNotIntegratedError(RuntimeError):
    """Raised when the command-line workflow needs a Member B function."""


def _fallback_find_slot(case, theatre_id, first, last, state):
    """Probe C's feasibility-change boundaries; replace when B's slot finder lands."""
    from .placement import can_place, candidate_start_times

    for start in candidate_start_times(theatre_id, first, last, state, case):
        if can_place(case, theatre_id, start, state):
            return start
    return None


find_slot = _fallback_find_slot


def _fallback_load_cases(command, resources):
    """B's request/history formats are not available in the shared repository."""
    raise BNotIntegratedError(
        "B not integrated yet: implement load_cases(command, resources)"
    )


load_cases = _fallback_load_cases


def _fallback_schedule_day(day, cases, resources):
    """Do not claim a day schedule until Member B's scheduler is integrated."""
    raise BNotIntegratedError(
        "B not integrated yet: implement schedule_day(day, cases, resources)"
    )


schedule_day = _fallback_schedule_day
