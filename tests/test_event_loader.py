from datetime import datetime

from ot_engine.event_loader import COLUMNS, load_events, sort_events, validate_event


def test_loads_and_orders_events_by_timestamp_then_file_order(tmp_path):
    path = tmp_path / "events.csv"
    path.write_text(
        ",".join(COLUMNS) + "\n"
        "2026-12-03T09:00:00,CANCEL,C1,,\n"
        "2026-12-03T08:00:00,CANCEL,C2,,\n"
        "2026-12-03T09:00:00,CANCEL,C3,,\n",
        encoding="utf-8",
    )
    events, errors = load_events(path, {"C1", "C2", "C3"}, set())
    assert not errors
    assert [event.case_id for event in events] == ["C2", "C1", "C3"]
    assert sort_events(events) == events


def test_event_validation_reports_one_clear_error_per_bad_row(tmp_path):
    path = tmp_path / "events.csv"
    path.write_text(
        ",".join(COLUMNS) + "\n"
        "2026-12-03T08:00:00,UNKNOWN,C1,,\n"
        "bad,CANCEL,C1,,\n"
        "2026-12-03T08:00:00,CANCEL,,,\n"
        "2026-12-03T08:00:00,CANCEL,NOPE,,\n"
        "2026-12-03T08:00:00,SURGEON_UNAVAILABLE,,NOPE,\n"
        "2026-12-03T08:00:00,CANCEL,C1,,\n"
        "2026-12-03T08:00:00,CANCEL,C1,,\n",
        encoding="utf-8",
    )
    _, errors = load_events(path, {"C1"}, {"S1"})
    assert len(errors) == 6
    assert "unknown event type" in errors[0]
    assert "bad timestamp" in errors[1]
    assert "missing field" in errors[2]
    assert "unknown case ID" in errors[3]
    assert "unknown surgeon ID" in errors[4]
    assert "duplicate event" in errors[5]


def test_validate_event_rejects_missing_timestamp_and_unknown_case():
    event, error = validate_event(
        {"type": "CANCEL", "case_id": "C1"}, {"C1"}, set(), line=4
    )
    assert event is None
    assert error == "<event> line 4: missing field timestamp"


def test_missing_event_file_has_a_reported_error(tmp_path):
    events, errors = load_events(tmp_path / "absent.csv", set(), set())
    assert events == []
    assert "cannot open file" in errors[0]
