"""BR-12 rescheduling into the next two dates in the case's specialty block."""
from __future__ import annotations

from datetime import datetime, time, timedelta

from .b_adapter import find_slot
from .blocks import is_block_released
from .live_models import LiveCaseInfo
from .placement import place_case


def _blocks_for(case, day, state):
    """Return the matching specialty blocks, ordered by theatre id."""
    return sorted(
        (block for block in state.blocks
         if block.weekday == day.weekday() and block.specialty == case.specialty),
        key=lambda block: block.theatre_id,
    )


def _find_slot_in_day(case, theatre, day, state):
    opening = datetime.combine(day, time.min) + timedelta(minutes=theatre.open_min)
    end_of_day = datetime.combine(day, time.max)
    return find_slot(case, theatre.theatre_id, opening, end_of_day, state)


def _released_state(block, theatre, day, state):
    # BR-04 release lets other specialties use an unfilled block; it does not
    # remove the owning specialty's right to its own block.
    cases = state.cases_booked_by_cutoff.get(day)
    if cases is None:
        cases = [case for case in state.schedule
                 if case.is_placed and case.start.date() == day]
    return is_block_released(block, theatre, cases, day)


def _find_next_slot(case, state):
    if state.now is None:
        return None
    first_day = state.now.date() + timedelta(days=1)
    for offset in range(2):
        day = first_day + timedelta(days=offset)
        for block in _blocks_for(case, day, state):
            theatre = next((item for item in state.theatres
                            if item.theatre_id == block.theatre_id), None)
            if theatre is None:
                continue
            _released_state(block, theatre, day, state)
            start = _find_slot_in_day(case, theatre, day, state)
            if start is not None and place_case(case, theatre.theatre_id, start, state):
                return theatre.theatre_id, start
    return None


def reschedule_case(case_id, state, event_time=None):
    """Queue and drain BR-12 work without losing in-flight cases to nested events."""
    case = state.cases.get(case_id)
    if case is None:
        state.event_log.append(f"reschedule rejected: unknown case {case_id}")
        return False
    if event_time is not None:
        state.now = event_time

    info = state.info.setdefault(case_id, LiveCaseInfo(case_id, status="UNSCHEDULED"))
    if case_id not in state.reschedule_queue:
        state.reschedule_queue.append(case_id)
    info.status = "UNSCHEDULED"
    case.theatre_id = None
    case.start = None

    if state.rescheduling:
        return True

    state.rescheduling = True
    try:
        while state.reschedule_queue:
            current_id = state.reschedule_queue[0]
            current_case = state.cases[current_id]
            current_info = state.info[current_id]
            if current_case.is_placed:
                state.reschedule_queue.pop(0)
                continue
            result = _find_next_slot(current_case, state)
            if result is None:
                current_info.status = "UNSCHEDULED"
                if current_id not in state.unscheduled:
                    state.unscheduled.append(current_id)
                for record in state.bump_log:
                    if record.case_id == current_id and record.reschedule_status == "PENDING":
                        record.reschedule_status = "UNSCHEDULED"
            else:
                current_info.status = "SCHEDULED"
                for record in state.bump_log:
                    if record.case_id == current_id and record.reschedule_status == "PENDING":
                        record.reschedule_status = "RESCHEDULED"
            if state.reschedule_queue and state.reschedule_queue[0] == current_id:
                state.reschedule_queue.pop(0)
        return True
    finally:
        state.rescheduling = False
