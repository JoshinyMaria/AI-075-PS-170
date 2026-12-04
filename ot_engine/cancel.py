"""CANCEL event handling."""
from __future__ import annotations

from .live_models import LiveCaseInfo


def handle_cancel(event, state):
    """Reject unknown/begun cases; otherwise release any slot and record cancellation."""
    state.now = event.timestamp
    case = state.cases.get(event.case_id)
    if case is None:
        state.event_log.append(f"{event.timestamp.isoformat()} CANCEL rejected: unknown case {event.case_id}")
        return False
    info = state.info.setdefault(event.case_id, LiveCaseInfo(event.case_id))
    if info.status == "BEGUN" or (
        case.is_placed and case.start <= event.timestamp
    ):
        state.event_log.append(f"{event.timestamp.isoformat()} CANCEL rejected: case {event.case_id} has begun")
        return False
    state.schedule[:] = [item for item in state.schedule if item.case_id != case.case_id]
    case.theatre_id = None
    case.start = None
    info.status = "CANCELLED"
    info.scheduled_start = None
    while case.case_id in state.reschedule_queue:
        state.reschedule_queue.remove(case.case_id)
    while case.case_id in state.unscheduled:
        state.unscheduled.remove(case.case_id)
    state.event_log.append(f"{event.timestamp.isoformat()} CANCEL accepted: {case.case_id}")
    return True
