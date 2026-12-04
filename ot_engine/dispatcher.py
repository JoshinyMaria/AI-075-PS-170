"""Deterministic live-event routing."""
from __future__ import annotations

import json
from datetime import datetime

from .b_adapter import handle_overrun
from .cancel import handle_cancel
from .emergency import handle_emergency_add
from .event_loader import sort_events
from .live_models import LiveCaseInfo, LiveEvent
from .surgeon_unavailable import handle_surgeon_unavailable
from .urgent import schedule_urgent

URGENT_PRIORITY_FIELD = "priority"


def _is_urgent_add(event, state):
    info = state.info.get(event.case_id)
    if info is not None and info.priority == "URGENT":
        return True
    payload = event.payload if isinstance(event.payload, dict) else {}
    priority = payload.get(URGENT_PRIORITY_FIELD)
    raw = payload.get("raw", "")
    if not priority and isinstance(raw, str):
        try:
            decoded = json.loads(raw)
        except json.JSONDecodeError:
            decoded = {}
        if isinstance(decoded, dict):
            priority = decoded.get(URGENT_PRIORITY_FIELD)
        if not priority and "=" in raw:
            key, _, value = raw.partition("=")
            if key.strip().lower() == URGENT_PRIORITY_FIELD:
                priority = value.strip()
        if not priority and raw.strip().upper() == "URGENT":
            priority = "URGENT"
    return isinstance(priority, str) and priority.upper() == "URGENT"


def handle_event(event, state):
    """Route one event; report invalid or unsupported events without crashing the run."""
    if (not isinstance(event, LiveEvent)
            or not isinstance(event.timestamp, datetime)
            or event.timestamp.utcoffset() is not None
            or not isinstance(event.type, str)
            or not isinstance(event.seq, int)):
        state.event_log.append("invalid event skipped: expected LiveEvent with datetime timestamp")
        return False
    state.now = event.timestamp
    if event.type == "EMERGENCY_ADD" and _is_urgent_add(event, state):
        case = state.cases.get(event.case_id)
        if case is None:
            state.event_log.append(
                f"{event.timestamp.isoformat()} URGENT: unknown case {event.case_id}"
            )
            return False
        state.info.setdefault(event.case_id, LiveCaseInfo(event.case_id)).priority = "URGENT"
        state.event_log.append(
            f"{event.timestamp.isoformat()} EMERGENCY_ADD routed as URGENT "
            f"using payload field '{URGENT_PRIORITY_FIELD}'"
        )
        return schedule_urgent(case, state, event.timestamp)
    if event.type == "CASE_OVERRUN":
        try:
            result = handle_overrun(event, state)
            status = result["status"] if isinstance(result, dict) else str(result)
            state.event_log.append(
                f"{event.timestamp.isoformat()} CASE_OVERRUN: "
                f"{status} case={event.case_id}"
            )
            return result
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            state.event_log.append(
                f"{event.timestamp.isoformat()} CASE_OVERRUN rejected: "
                f"{type(exc).__name__}: {exc}"
            )
            return False
    handlers = {
        "EMERGENCY_ADD": handle_emergency_add,
        "CANCEL": handle_cancel,
        "SURGEON_UNAVAILABLE": handle_surgeon_unavailable,
    }
    handler = handlers.get(event.type)
    if handler is None:
        state.event_log.append(
            f"{event.timestamp.isoformat()} unknown event type skipped: {event.type}"
        )
        return False
    try:
        return handler(event, state)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        state.event_log.append(
            f"{event.timestamp.isoformat()} {event.type} rejected: {type(exc).__name__}: {exc}"
        )
        return False


def run_all_events(events, state):
    """Process timestamp/file-ordered events and normalize unordered output collections."""
    valid_events = []
    for event in events:
        if (isinstance(event, LiveEvent)
                and isinstance(event.timestamp, datetime)
                and event.timestamp.utcoffset() is None
                and isinstance(event.type, str)
                and isinstance(event.seq, int)):
            valid_events.append(event)
        else:
            state.event_log.append(
                "invalid event skipped: expected LiveEvent with datetime timestamp"
            )
    results = [handle_event(event, state) for event in sort_events(valid_events)]
    state.schedule.sort(key=lambda case: (case.start, case.theatre_id, case.case_id))
    state.unscheduled.sort()
    state.event_log.sort()
    state.bump_log.sort(
        key=lambda record: (record.event_time, record.emergency_case_id, record.case_id)
    )
    return results
