"""BR-10 emergency insertion, deadline and fallback bump flow."""
from __future__ import annotations

from datetime import datetime, timedelta

from .bump import apply_bump, select_bump
from .b_adapter import find_slot
from .live_models import LiveCaseInfo
from .placement import place_case
from .reschedule import reschedule_case

EMERGENCY_WINDOW_MIN = 60


def compute_deadline(event_time: datetime) -> datetime:
    """BR-10: the exact 60-minute deadline is inclusive."""
    return event_time + timedelta(minutes=EMERGENCY_WINDOW_MIN)


def _theatre_order(state, theatre_ids=None, prefer_emergency_theatre=True):
    available = {theatre.theatre_id for theatre in state.theatres}
    if theatre_ids is not None:
        available.intersection_update(theatre_ids)
    return sorted(
        available,
        key=lambda theatre_id: (
            prefer_emergency_theatre and theatre_id != state.emergency_theatre_id,
            theatre_id,
        ),
    )


def find_free_slot(case, state, event_time=None, deadline=None, theatre_ids=None,
                   prefer_emergency_theatre=True):
    """Find the earliest free slot; emergency theatre wins ties/order among theatres."""
    event_time = event_time or state.now
    if event_time is None:
        return None
    deadline = deadline or compute_deadline(event_time)
    for theatre_id in _theatre_order(state, theatre_ids, prefer_emergency_theatre):
        start = find_slot(case, theatre_id, event_time, deadline, state)
        if start is not None:
            return theatre_id, start
    return None


def insert_emergency(case, state, theatre_id, start):
    """Insert through the single placement gate and update live metadata."""
    info = state.info.setdefault(case.case_id, LiveCaseInfo(case.case_id))
    if info.priority not in {"EMERGENCY", "URGENT"}:
        info.priority = "EMERGENCY"
    if not place_case(case, theatre_id, start, state):
        return False
    info.status = "SCHEDULED"
    return True


def handle_no_slot(case, state, event):
    """Record an emergency that cannot meet the deadline without a safe bump."""
    info = state.info.setdefault(case.case_id, LiveCaseInfo(case.case_id))
    info.priority = "EMERGENCY"
    info.status = "UNSCHEDULED"
    if case.case_id not in state.unscheduled:
        state.unscheduled.append(case.case_id)
    state.event_log.append(
        f"{event.timestamp.isoformat()} {event.type}: no emergency slot for {case.case_id}"
    )
    return False


def handle_emergency_add(event, state):
    """Try free theatres first, then the latest feasible elective bump."""
    state.now = event.timestamp
    case = state.cases.get(event.case_id)
    if case is None:
        state.event_log.append(f"{event.timestamp.isoformat()} EMERGENCY_ADD: unknown case {event.case_id}")
        return False
    state.info.setdefault(case.case_id, LiveCaseInfo(case.case_id)).priority = "EMERGENCY"
    deadline = compute_deadline(event.timestamp)

    free = find_free_slot(case, state, event.timestamp, deadline)
    if free is not None:
        return insert_emergency(case, state, free[0], free[1])

    candidate = select_bump(case, state, not_before=event.timestamp, not_after=deadline)
    if candidate is None:
        return handle_no_slot(case, state, event)

    theatre_id = candidate.theatre_id
    record = apply_bump(candidate, state, event, case.case_id)
    free = find_free_slot(case, state, event.timestamp, deadline, {theatre_id})
    if free is None or not insert_emergency(case, state, free[0], free[1]):
        candidate.theatre_id = theatre_id
        candidate.start = record.scheduled_start
        state.cases[candidate.case_id].theatre_id = theatre_id
        state.cases[candidate.case_id].start = record.scheduled_start
        state.schedule.append(candidate)
        state.schedule.sort(key=lambda item: (item.start, item.theatre_id, item.case_id))
        state.info[candidate.case_id].bumped_once = False
        state.info[candidate.case_id].status = "SCHEDULED"
        state.reschedule_queue.remove(candidate.case_id)
        state.bump_log.remove(record)
        return handle_no_slot(case, state, event)
    return reschedule_case(candidate.case_id, state, event.timestamp)
