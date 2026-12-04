"""Single gate for every live-case placement."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

from .b_adapter import is_infectious, turnover_minutes
from .live_models import LiveCaseInfo
from .models import Case
from .resources import REPROCESSING_MIN, check_resources
from .intervals import overlaps


def can_place(case: Case, theatre_id: str, start: datetime, state) -> bool:
    """BR-01..03, BR-06 and BR-08: check every live placement constraint."""
    theatre = next((item for item in state.theatres if item.theatre_id == theatre_id), None)
    if theatre is None or start is None or case.duration_min <= 0:
        return False

    trial = replace(case, theatre_id=theatre_id, start=start)
    if start.hour * 60 + start.minute < theatre.open_min:
        return False
    close = start.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
        minutes=theatre.close_min + 30
    )
    if trial.end is None or trial.end > close:
        return False

    result = check_resources(
        trial, theatre_id, start, state.schedule, state.equipment_counts
    )
    if not result:
        return False

    # BR-10/12: never place a surgeon during a recorded unavailable interval.
    for unavailable_start, unavailable_end in state.surgeon_unavailable.get(
        trial.surgeon_id, []
    ):
        if overlaps(start, trial.end, unavailable_start, unavailable_end):
            return False

    for existing in state.schedule:
        if not existing.is_placed or existing.case_id == case.case_id:
            continue
        if existing.theatre_id != theatre_id:
            continue
        if overlaps(start, trial.end, existing.start, existing.end):
            return False
        if existing.end <= start:
            gap = start - existing.end
            if gap < timedelta(minutes=turnover_minutes(existing, theatre, state)):
                return False
        elif trial.end <= existing.start:
            gap = existing.start - trial.end
            if gap < timedelta(minutes=turnover_minutes(trial, theatre, state)):
                return False
    return True


def candidate_start_times(theatre_id: str, first: datetime, last: datetime, state, case=None):
    """Return deterministic opening/resource/turnover boundaries to probe through can_place."""
    theatre = next((item for item in state.theatres if item.theatre_id == theatre_id), None)
    if theatre is None or first > last:
        return []
    starts = {first}
    day_count = (last.date() - first.date()).days
    for offset in range(day_count + 1):
        day = first.date() + timedelta(days=offset)
        opening = datetime.combine(day, datetime.min.time()) + timedelta(
            minutes=theatre.open_min
        )
        starts.add(opening)
    for existing in state.schedule:
        if not existing.is_placed:
            continue
        boundaries = [existing.end, existing.end + timedelta(minutes=REPROCESSING_MIN)]
        if existing.theatre_id == theatre_id:
            boundaries.append(
                existing.end + timedelta(minutes=turnover_minutes(existing, theatre, state))
            )
        if is_infectious(existing, state):
            boundaries.append(existing.end + timedelta(minutes=45))
        starts.update(boundary for boundary in boundaries if first <= boundary <= last)
    if case is not None:
        for unavailable_start, unavailable_end in state.surgeon_unavailable.get(
            case.surgeon_id, []
        ):
            if first <= unavailable_end <= last:
                starts.add(unavailable_end)
    return sorted(start for start in starts if first <= start <= last)


def place_case(case: Case, theatre_id: str, start: datetime, state) -> bool:
    """Place a case only after passing the shared live placement gate."""
    if not can_place(case, theatre_id, start, state):
        return False
    state.schedule[:] = [item for item in state.schedule if item.case_id != case.case_id]
    case.theatre_id = theatre_id
    case.start = start
    state.schedule.append(case)
    state.schedule.sort(key=lambda item: (item.start, item.theatre_id, item.case_id))
    state.cases[case.case_id] = case
    info = state.info.setdefault(case.case_id, LiveCaseInfo(case.case_id))
    info.scheduled_start = start
    info.status = "SCHEDULED"
    while case.case_id in state.unscheduled:
        state.unscheduled.remove(case.case_id)
    return True
