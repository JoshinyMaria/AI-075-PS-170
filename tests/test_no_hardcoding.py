import ast
import re
from pathlib import Path

from ot_engine.bump_report import format_bump_report
from ot_engine.dispatcher import run_all_events
from ot_engine.event_loader import load_events
from tests.live_fixtures import build_synthetic_day3


_DATA_ID = re.compile(
    r"\b(?:OT|TH)(?:-[A-Z0-9]+|[A-Z0-9]+(?:-[A-Z0-9]+)*)\b"
    r"|\b(?:ZX|C|EM|S|AN)-[A-Z0-9][A-Z0-9-]*\b",
)

C_MODULES = (
    "live_models.py", "event_loader.py", "placement.py", "b_adapter.py",
    "bump.py", "emergency.py", "reschedule.py", "cancel.py",
    "surgeon_unavailable.py", "urgent.py", "bump_report.py", "dispatcher.py",
)
STATIC_LITERAL_ALLOWLIST = {
    "EMERGENCY_ADD", "CANCEL", "SURGEON_UNAVAILABLE", "CASE_OVERRUN",
    "ELECTIVE", "URGENT", "EMERGENCY", "SCHEDULED", "BEGUN", "CANCELLED",
    "UNSCHEDULED",
}


def _run_synthetic(tmp_path, reverse_equal_events=False):
    tmp_path.mkdir(parents=True, exist_ok=True)
    resources, state, event_path = build_synthetic_day3(
        tmp_path, reverse_equal_events=reverse_equal_events
    )
    events, errors = load_events(event_path, state.cases, resources.surgeons)
    assert errors == []
    run_all_events(events, state)
    return state, format_bump_report(state.bump_log)


def test_programmatic_day_three_dataset_exercises_live_pipeline(tmp_path):
    state, report = _run_synthetic(tmp_path)
    scheduled = {case.case_id: case for case in state.schedule}

    assert scheduled["ZX-901"].theatre_id == state.emergency_theatre_id
    assert scheduled["ZX-902"].is_placed
    assert [record.case_id for record in state.bump_log] == ["ZX-BUMP"]
    assert report.count("ZX-BUMP") == 1
    assert state.info["ZX-PRE"].status == "SCHEDULED"
    assert not state.info["ZX-PRE"].bumped_once
    assert state.info["ZX-BUMP"].status == "SCHEDULED"
    assert scheduled["ZX-BUMP"].start.date() > state.now.date()
    assert state.info["ZX-904"].status == "CANCELLED"
    assert state.info["ZX-905"].status == "CANCELLED"

    unavailable_start, unavailable_end = state.surgeon_unavailable["SR-Z3"][0]
    moved = scheduled["ZX-903"]
    assert moved.start >= unavailable_end or moved.end <= unavailable_start
    assert not state.info["ZX-903"].bumped_once


def test_synthetic_run_is_byte_identical_with_shuffled_equal_time_events(tmp_path):
    first_state, first_report = _run_synthetic(tmp_path / "first")
    second_state, second_report = _run_synthetic(
        tmp_path / "second", reverse_equal_events=True
    )
    first_schedule = "\n".join(
        f"{case.case_id},{case.theatre_id},{case.start.isoformat()}"
        for case in first_state.schedule
    )
    second_schedule = "\n".join(
        f"{case.case_id},{case.theatre_id},{case.start.isoformat()}"
        for case in second_state.schedule
    )

    assert first_report.encode() == second_report.encode()
    assert first_schedule.encode() == second_schedule.encode()
    assert "\n".join(first_state.event_log).encode() == "\n".join(
        second_state.event_log
    ).encode()


def test_live_modules_do_not_embed_sample_ids_or_theatre_names():
    root = Path(__file__).parents[1] / "ot_engine"
    violations = []
    for filename in C_MODULES:
        tree = ast.parse((root / filename).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if (node.value not in STATIC_LITERAL_ALLOWLIST
                        and _DATA_ID.search(node.value)):
                    violations.append(f"{filename}: {node.value!r}")

    assert violations == []
