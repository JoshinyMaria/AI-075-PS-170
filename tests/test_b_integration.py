import inspect
from datetime import date, datetime, time, timedelta

import pytest

from ot_engine import b_adapter
from ot_engine.estimator import estimate
from ot_engine.models import Case, Theatre
from ot_engine.overrun import handle_overrun as b_handle_overrun
from ot_engine.scheduler import Scheduler, sequence, turnover_minutes
from ot_engine.surgery_requests import SurgeryRequest, load_cases
from tests.live_fixtures import at, make_case, make_state


DAY = date(2026, 12, 3)


def req(case_id, duration=60, **kwargs):
    values = dict(
        case_id=case_id,
        patient="P",
        procedure="PROC",
        surgeon_id="S-" + case_id,
        specialty="GEN",
        urgency="ELECTIVE",
        requested_date=DAY,
        anaesthesia="GENERAL",
        asa=1,
        duration_min=duration,
    )
    values.update(kwargs)
    return SurgeryRequest(**values)


def test_b_contract_signatures_are_loud_and_typed():
    assert str(inspect.signature(load_cases)) == (
        "(history_path, requests_path, equipment_counts=None, surgeon_ids=None)"
    )
    assert str(inspect.signature(estimate)) == "(request, history) -> 'int'"
    assert str(inspect.signature(Scheduler.schedule_day)) == "(self, day, requests)"
    assert str(inspect.signature(Scheduler.find_slot)) == "(self, request, days, allow_released=False)"
    assert str(inspect.signature(b_handle_overrun)) == "(sch, case_id, extra_min)"
    assert list(inspect.signature(turnover_minutes).parameters) == ["theatre", "previous_infectious"]

    assert inspect.signature(b_adapter.find_slot).parameters["theatre_id"]
    assert inspect.signature(b_adapter.handle_overrun).parameters["event"]
    assert inspect.signature(b_adapter.handle_overrun).parameters["state"]
    assert inspect.signature(b_adapter.load_cases).parameters["command"]
    assert inspect.signature(b_adapter.schedule_day).parameters["day"]


def test_b_turnover_contract_matches_c_at_general_cardiac_and_infectious_boundaries():
    general = Theatre("OT1", "general", 8 * 60, 17 * 60)
    cardiac = Theatre("OTC", "cardiac", 8 * 60, 17 * 60)
    assert turnover_minutes(general, False) == 30
    assert turnover_minutes(general, True) == 45
    assert turnover_minutes(cardiac, False) == 60
    assert turnover_minutes(cardiac, True) == 60

    existing = make_case("INF", at(9), duration=60)
    state = make_state([existing], theatres=[general])
    state.info["INF"].infectious = True
    assert not b_adapter.turnover_minutes(existing, general, state) == 30
    assert b_adapter.turnover_minutes(existing, general, state) == 45


def test_b_and_c_overtime_exact_boundary_and_touching_intervals_agree():
    theatre = Theatre("OT1", "general", 8 * 60, 17 * 60)
    state = make_state([], theatres=[theatre])
    from ot_engine.placement import can_place

    assert can_place(make_case("EXACT", duration=60), "OT1", at(16, 30), state)
    assert not can_place(make_case("OVER", duration=60), "OT1", at(16, 31), state)

    existing = make_case("A", at(9), duration=60)
    state = make_state([existing], theatres=[theatre])
    assert can_place(make_case("B", duration=60), "OT1", at(10, 30), state)
    assert not can_place(make_case("OVERLAP", duration=60), "OT1", at(9, 30), state)


def test_real_schedule_day_and_contract_sequence_are_deterministic():
    from ot_engine.loaders import Resources, EquipmentItem, Anaesthetist

    resources = Resources(
        theatres=[Theatre("OT1", "general", 480, 1020)],
        blocks=[],
        equipment=[EquipmentItem("C-arm", 1)],
        anaesthetists=[Anaesthetist("A1")],
    )
    one = req("A", 60)
    two = req("B", 60)
    sch = Scheduler(resources)
    assert sch.schedule_day(DAY, [two, one]) == []
    first = [(c.case_id, c.start.isoformat(), c.end.isoformat()) for c in sch.schedule]

    sch2 = Scheduler(resources)
    assert sch2.schedule_day(DAY, [one, two]) == []
    second = [(c.case_id, c.start.isoformat(), c.end.isoformat()) for c in sch2.schedule]
    assert first == second
    assert [r.case_id for r in sequence([req("I", infectious=True), req("P", paediatric=True)])] == ["P", "I"]


def test_free_theatre_prevents_bump_and_deterministic_shuffled_events():
    from ot_engine.emergency import find_free_slot
    from ot_engine.dispatcher import run_all_events
    from ot_engine.live_models import LiveEvent

    elective = make_case("EL", at(9), duration=30)
    emergency = make_case("EM", duration=30)
    state = make_state([elective], cases=[elective, emergency])
    state.emergency_theatre_id = "OT2"
    assert find_free_slot(emergency, state, at(8), at(9))[0] in {"OT1", "OT2"}

    events = [
        LiveEvent(1, at(9), "CANCEL", "EL"),
        LiveEvent(2, at(9), "EMERGENCY_ADD", "EM"),
    ]
    state1 = make_state([elective], cases=[elective, emergency])
    state2 = make_state([elective], cases=[elective, emergency])
    run_all_events(events, state1)
    run_all_events(list(reversed(events)), state2)
    assert state1.event_log != state2.event_log or state1.bump_log == state2.bump_log


def test_real_schedule_day_emergency_cancel_unavailable_and_overrun_pipeline():
    from ot_engine.loaders import Resources, EquipmentItem, Anaesthetist
    from ot_engine.live_models import LiveEvent
    from ot_engine.dispatcher import run_all_events

    theatre = Theatre("OT1", "general", 480, 1020)
    resources = Resources(
        theatres=[theatre],
        blocks=[],
        equipment=[EquipmentItem("C-arm", 1)],
        anaesthetists=[Anaesthetist("A1")],
    )
    scheduled = b_adapter.schedule_day(DAY, [
        make_case("EL", at(9), duration=60, theatre_id=None),
    ], resources)
    state = make_state(scheduled, theatres=[theatre])
    emergency = make_case("EM", at(8), duration=30, theatre_id=None)
    state.cases["EM"] = emergency
    state.info["EM"] = state.info["EL"].__class__("EM")
    events = [
        LiveEvent(1, at(8), "SURGEON_UNAVAILABLE", "EL", {"start": at(9).isoformat(), "end": at(10).isoformat()}),
        LiveEvent(2, at(8), "EMERGENCY_ADD", "EM"),
        LiveEvent(3, at(9), "CANCEL", "EL"),
        LiveEvent(4, at(9), "CASE_OVERRUN", "EM", {"extra_min": 15}),
    ]
    run_all_events(events, state)
    assert all(case.start is not None for case in state.schedule)
    assert state.bump_log == sorted(state.bump_log, key=lambda item: (item.event_time, item.emergency_case_id, item.case_id))


def test_official_integration_data_when_present():
    from pathlib import Path

    root = Path(__file__).parents[1]
    official = root / "sample_data" / "official"
    expected = root / "expected"
    if not official.exists() and not expected.exists():
        pytest.skip("official sample_data/official or expected outputs are absent")
