"""Surgeon availability event flow."""
from __future__ import annotations

import json
from datetime import datetime, time, timedelta

from .intervals import overlaps
from .reschedule import reschedule_case


def _payload_fields(payload):
    if not isinstance(payload, dict):
        return {}
    if any(key in payload for key in ("start", "end", "date")):
        return payload
    raw = payload.get("raw", "")
    if not raw:
        return {}
    try:
        decoded = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        decoded = {}
    if isinstance(decoded, dict):
        return decoded
    fields = {}
    for pair in raw.split(";"):
        key, separator, value = pair.partition("=")
        if separator:
            fields[key.strip().lower()] = value.strip()
    return fields


def _window_for_event(event):
    fields = _payload_fields(event.payload)
    if fields.get("start") and fields.get("end"):
        start = datetime.fromisoformat(str(fields["start"]))
        end = datetime.fromisoformat(str(fields["end"]))
        if start.utcoffset() is not None or end.utcoffset() is not None or start >= end:
            raise ValueError("unavailable window must use naive start < end timestamps")
        return start, end, False
    if fields.get("date"):
        day = datetime.fromisoformat(str(fields["date"])).date()
        start = datetime.combine(day, time.min)
        return start, start + timedelta(days=1), False

    # Assumption: without a supplied window, block this surgeon through the end
    # of the two complete dates that BR-12 searches.
    start = event.timestamp
    end = datetime.combine(start.date() + timedelta(days=3), time.min)
    return start, end, True


def affected_cases(surgeon_id, state, event_time=None, window=None):
    """Return future bookings intersecting the unavailability interval in fixed order."""
    current = event_time or state.now
    window_start, window_end = window or (current, current + timedelta(days=3))
    cases = [
        case for case in state.schedule
        if case.is_placed
        and case.surgeon_id == surgeon_id
        and (current is None or case.start > current)
        and overlaps(case.start, case.end, window_start, window_end)
        and state.info[case.case_id].status == "SCHEDULED"
    ]
    return sorted(cases, key=lambda case: (case.start, case.case_id))


def handle_surgeon_unavailable(event, state):
    """BR-12: move only window-overlapping future bookings, without bump metadata."""
    state.now = event.timestamp
    try:
        window_start, window_end, assumed = _window_for_event(event)
    except (TypeError, ValueError) as exc:
        state.event_log.append(
            f"{event.timestamp.isoformat()} SURGEON_UNAVAILABLE rejected: {exc}"
        )
        return False
    windows = state.surgeon_unavailable.setdefault(event.surgeon_id, [])
    windows.append((window_start, window_end))
    windows.sort()
    if assumed:
        state.event_log.append(
            f"{event.timestamp.isoformat()} SURGEON_UNAVAILABLE assumption: no window supplied; "
            f"using {window_start.isoformat()} to {window_end.isoformat()}"
        )
    cases = affected_cases(
        event.surgeon_id, state, event.timestamp, (window_start, window_end)
    )
    for case in cases:
        info = state.info[case.case_id]
        state.schedule.remove(case)
        case.theatre_id = None
        case.start = None
        info.status = "UNSCHEDULED"
        if case.case_id not in state.reschedule_queue:
            state.reschedule_queue.append(case.case_id)
    if not cases:
        state.event_log.append(
            f"{event.timestamp.isoformat()} SURGEON_UNAVAILABLE: no future cases for {event.surgeon_id}"
        )
        return True
    # One queue drain preserves the fixed order while removing all old bookings.
    return reschedule_case(cases[0].case_id, state, event.timestamp)
