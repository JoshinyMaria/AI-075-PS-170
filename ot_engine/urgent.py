"""BR-13 urgent scheduling; displacement is restricted to the next day's plan."""
from __future__ import annotations

from copy import copy
from datetime import timedelta

from .bump import apply_bump, candidate_bumps
from .emergency import compute_deadline, find_free_slot, insert_emergency
from .live_models import LiveCaseInfo, LiveEvent
from .placement import can_place
from .reschedule import reschedule_case


def can_displace(elective, urgent_case, state):
    """BR-13: an urgent case may replace a feasible elective from tomorrow only."""
    tomorrow = (state.now.date() + timedelta(days=1)) if state.now else None
    if (tomorrow is None or not elective.is_placed
            or elective.start.date() != tomorrow
            or state.info[elective.case_id].priority != "ELECTIVE"):
        return False
    schedule = [case for case in state.schedule if case.case_id != elective.case_id]
    trial_state = copy(state)
    trial_state.schedule = schedule
    return can_place(urgent_case, elective.theatre_id, elective.start, trial_state)


def schedule_urgent(case, state, event_time=None):
    """Schedule an urgent case within 24 hours; displace tomorrow's elective if needed."""
    current = event_time or state.now
    if current is None:
        state.event_log.append(f"URGENT rejected: no event time for {case.case_id}")
        return False
    state.now = current
    deadline = current + timedelta(hours=24)
    info = state.info.setdefault(case.case_id, LiveCaseInfo(case.case_id))
    info.priority = "URGENT"

    free = find_free_slot(case, state, current, deadline, prefer_emergency_theatre=False)
    if free is not None:
        return insert_emergency(case, state, free[0], free[1])

    placeholder = LiveEvent(0, current, "URGENT_ADD", case.case_id)
    candidates = candidate_bumps(
        case, state, allowed_dates={current.date() + timedelta(days=1)},
        not_before=current, not_after=deadline,
    )
    candidate = next((elective for elective in candidates
                      if can_displace(elective, case, state)), None)
    if candidate is None:
        info.status = "UNSCHEDULED"
        if case.case_id not in state.unscheduled:
            state.unscheduled.append(case.case_id)
        state.event_log.append(f"{current.isoformat()} URGENT: no slot for {case.case_id}")
        return False

    theatre_id = candidate.theatre_id
    record = apply_bump(candidate, state, placeholder, case.case_id)
    free = find_free_slot(
        case, state, current, deadline, {theatre_id}, prefer_emergency_theatre=False
    )
    if free is None or not insert_emergency(case, state, free[0], free[1]):
        state.schedule.append(candidate)
        state.schedule.sort(key=lambda item: (item.start, item.theatre_id, item.case_id))
        candidate.theatre_id, candidate.start = theatre_id, record.scheduled_start
        state.info[candidate.case_id].bumped_once = False
        state.info[candidate.case_id].status = "SCHEDULED"
        state.reschedule_queue.remove(candidate.case_id)
        state.bump_log.remove(record)
        info.status = "UNSCHEDULED"
        return False
    return reschedule_case(candidate.case_id, state, current)
