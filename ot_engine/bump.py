"""BR-10/11 bump selection and state transitions."""
from __future__ import annotations

from copy import copy
from datetime import timedelta

from .b_adapter import find_slot
from .live_models import BumpRecord

PREMEDICATION_WINDOW_MIN = 60


def is_premedicated(case_id, state, now=None) -> bool:
    """BR-11: exactly 60 minutes before start is inside the protected window."""
    info = state.info.get(case_id)
    scheduled_start = info.scheduled_start if info else None
    current = now or state.now
    if scheduled_start is None or current is None:
        return False
    premedicated_at = info.premedication_timestamp if info else None
    reference = premedicated_at or current
    until_start = scheduled_start - reference
    return timedelta(0) <= until_start <= timedelta(minutes=PREMEDICATION_WINDOW_MIN)


def is_bumpable(case, state, now=None) -> bool:
    """BR-11: only a not-yet-begun elective without bump/premedication protection."""
    info = state.info.get(case.case_id)
    current = now or state.now
    if info is None or info.priority != "ELECTIVE" or info.status != "SCHEDULED":
        return False
    if info.bumped_once or not case.is_placed:
        return False
    if current is not None and case.start <= current:
        return False
    return not is_premedicated(case.case_id, state, current)


def _trial_schedule_without(case_id, schedule):
    return [item for item in schedule if item.case_id != case_id]


def candidate_bumps(incoming, state, allowed_dates=None, not_before=None, not_after=None):
    """Return feasible bump candidates, latest start first then lowest case id."""
    candidates = []
    for case in state.schedule:
        if not is_bumpable(case, state):
            continue
        if allowed_dates is not None and case.start.date() not in allowed_dates:
            continue
        trial_state = copy(state)
        trial_state.schedule = _trial_schedule_without(case.case_id, state.schedule)
        theatre = next((item for item in state.theatres
                        if item.theatre_id == case.theatre_id), None)
        if theatre is None:
            continue
        first = not_before or case.start
        last = not_after or case.start
        feasible = find_slot(incoming, case.theatre_id, first, last, trial_state) is not None
        if feasible:
            candidates.append(case)
    return sorted(
        candidates,
        key=lambda item: (-item.start.toordinal(),
                          -(item.start.hour * 3_600_000_000
                            + item.start.minute * 60_000_000
                            + item.start.second * 1_000_000
                            + item.start.microsecond),
                          item.case_id),
    )


def select_bump(incoming, state, allowed_dates=None, not_before=None, not_after=None):
    """Return the first resource- and placement-feasible candidate, if any."""
    candidates = candidate_bumps(incoming, state, allowed_dates, not_before, not_after)
    return candidates[0] if candidates else None


def apply_bump(case, state, event, incoming_case_id=None) -> BumpRecord:
    """Remove a case from the schedule and queue it once for BR-12 rescheduling."""
    info = state.info[case.case_id]
    record = BumpRecord(
        event_time=event.timestamp,
        emergency_case_id=incoming_case_id or event.case_id or "",
        case_id=case.case_id,
        theatre_id=case.theatre_id or "",
        scheduled_start=case.start,
    )
    state.schedule[:] = [item for item in state.schedule if item.case_id != case.case_id]
    case.theatre_id = None
    case.start = None
    info.bumped_once = True
    info.status = "UNSCHEDULED"
    if case.case_id not in state.reschedule_queue:
        state.reschedule_queue.append(case.case_id)
    state.bump_log.append(record)
    return record
