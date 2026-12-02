"""Deterministic bump report; the template remains provisional until official output arrives."""
from __future__ import annotations

import csv
import io

BUMP_REPORT_COLUMNS = (
    "event_time", "emergency_case_id", "bumped_case_id",
    "theatre_id", "scheduled_start", "reschedule_status",
)


def format_bump_report(records):
    """Format the assumed CSV header/order and stable event/case row ordering."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(BUMP_REPORT_COLUMNS)
    ordered = sorted(
        records,
        key=lambda record: (record.event_time, record.emergency_case_id, record.case_id),
    )
    for record in ordered:
        writer.writerow((
            record.event_time.isoformat(), record.emergency_case_id, record.case_id,
            record.theatre_id, record.scheduled_start.isoformat(),
            record.reschedule_status,
        ))
    return output.getvalue()


def write_bump_report(path, records):
    """Write the bump report as UTF-8 with deterministic newlines."""
    text = format_bump_report(records)
    with open(path, "w", encoding="utf-8", newline="") as stream:
        stream.write(text)
    return text
