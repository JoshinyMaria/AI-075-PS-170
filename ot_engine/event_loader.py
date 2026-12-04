"""CSV event loading and deterministic validation (assumed headers pending official data)."""
from __future__ import annotations

import csv
from datetime import datetime

from .live_models import LiveEvent

COLUMNS = ("timestamp", "type", "case_id", "surgeon_id", "payload")
EVENT_TYPES = {"EMERGENCY_ADD", "CANCEL", "SURGEON_UNAVAILABLE", "CASE_OVERRUN"}
REQUIRED_FIELDS = {
    "EMERGENCY_ADD": ("case_id",),
    "CANCEL": ("case_id",),
    "SURGEON_UNAVAILABLE": ("surgeon_id",),
    "CASE_OVERRUN": ("case_id",),
}


def _known_ids(records) -> set[str]:
    if records is None:
        return set()
    if hasattr(records, "keys"):
        return {str(key) for key in records.keys()}
    return {
        str(getattr(record, "case_id", getattr(record, "surgeon_id", record)))
        for record in records
    }


def _error(source, line, reason):
    return f"{source} line {line}: {reason}"


def _parse_timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.utcoffset() is not None:
            return None
        return parsed
    except (ValueError, TypeError):
        return None


def validate_event(row, known_cases, known_surgeons, seen=None,
                   source="<event>", line=0):
    """Return ``(event, None)`` or ``(None, one_error_message)``."""
    clean = {(key or "").strip().lower(): (value or "").strip()
             for key, value in row.items()}
    for field in ("timestamp", "type"):
        if not clean.get(field):
            return None, _error(source, line, f"missing field {field}")

    event_type = clean["type"].upper()
    if event_type not in EVENT_TYPES:
        return None, _error(source, line, f"unknown event type '{clean['type']}'")

    required = ("timestamp",) + REQUIRED_FIELDS[event_type]
    missing = [field for field in required if not clean.get(field)]
    if missing:
        label = "missing field" if len(missing) == 1 else "missing fields"
        return None, _error(source, line, f"{label} {', '.join(missing)}")

    timestamp = _parse_timestamp(clean["timestamp"])
    if timestamp is None:
        return None, _error(source, line, f"bad timestamp '{clean['timestamp']}'")

    case_id = clean.get("case_id") or None
    surgeon_id = clean.get("surgeon_id") or None
    if case_id is not None and case_id not in _known_ids(known_cases):
        return None, _error(source, line, f"unknown case ID '{case_id}'")
    if surgeon_id is not None and surgeon_id not in _known_ids(known_surgeons):
        return None, _error(source, line, f"unknown surgeon ID '{surgeon_id}'")

    identity = (timestamp.isoformat(), event_type, case_id, surgeon_id,
                clean.get("payload", ""))
    seen = seen if seen is not None else set()
    if identity in seen:
        return None, _error(source, line, "duplicate event")
    seen.add(identity)

    payload_text = clean.get("payload", "")
    payload = {"raw": payload_text} if payload_text else {}
    return LiveEvent(line, timestamp, event_type, case_id, surgeon_id, payload), None


def sort_events(events):
    """Sort by event timestamp, preserving original file order for equal timestamps."""
    return sorted(events, key=lambda event: (event.timestamp, event.seq))


def load_events(path, known_cases, known_surgeons):
    """Load valid CSV events and return ``(events, errors)``."""
    source = str(path)
    events, errors, seen = [], [], set()
    try:
        stream = open(path, newline="", encoding="utf-8-sig")
    except OSError as exc:
        return [], [f"{source}: cannot open file ({exc})"]

    with stream:
        reader = csv.DictReader(stream)
        headers = [(header or "").strip().lower()
                   for header in (reader.fieldnames or [])]
        missing = [column for column in COLUMNS if column not in headers]
        if missing:
            return [], [f"{source}: missing column(s) {', '.join(missing)}"]
        for row in reader:
            event, error = validate_event(
                row, known_cases, known_surgeons, seen, source, reader.line_num
            )
            if error is not None:
                errors.append(error)
            else:
                events.append(event)
    return sort_events(events), errors
