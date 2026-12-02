from datetime import timedelta

from ot_engine.emergency import compute_deadline, find_free_slot, handle_emergency_add
from ot_engine.live_models import LiveEvent
from tests.live_fixtures import THEATRES, at, blocks_for_next_two_days, make_case, make_state


def test_emergency_theatre_is_tried_before_another_free_theatre():
    case = make_case("EM", duration=45, theatre_id=None)
    state = make_state(cases=[case], emergency_theatre_id="OT2")
    assert find_free_slot(case, state, at(8)) == ("OT2", at(8))
    assert handle_emergency_add(LiveEvent(1, at(8), "EMERGENCY_ADD", "EM"), state)
    assert case.theatre_id == "OT2"


def test_free_theatre_is_tried_before_bumping_and_bump_occurs_if_removed():
    from ot_engine.models import Theatre

    theatres = [
        Theatre("TH-A", "general", 8 * 60, 17 * 60),
        Theatre("TH-B", "general", 8 * 60, 17 * 60),
    ]

    def run(theatre_list):
        begun = make_case("BEGUN", at(8), duration=15, theatre_id="TH-A")
        elective = make_case("ELECTIVE", at(9, 30), duration=30, theatre_id="TH-A")
        emergency = make_case("EMERGENCY", duration=30, theatre_id=None)
        state = make_state([begun, elective], [emergency], now=at(8),
                           theatres=theatre_list, emergency_theatre_id="TH-B")
        state.info["BEGUN"].status = "BEGUN"
        assert handle_emergency_add(
            LiveEvent(1, at(8), "EMERGENCY_ADD", "EMERGENCY"), state
        )
        return state, begun, elective, emergency

    state_with_free, _, elective_with_free, emergency_with_free = run(theatres)
    assert state_with_free.bump_log == []
    assert elective_with_free in state_with_free.schedule
    assert emergency_with_free.theatre_id == "TH-B"

    state_without_free, _, elective_without_free, emergency_without_free = run(theatres[:1])
    assert state_without_free.bump_log
    assert state_without_free.info[elective_without_free.case_id].bumped_once
    assert emergency_without_free.theatre_id == "TH-A"


def test_emergency_deadline_includes_exactly_60_minutes_not_61():
    scheduled = make_case("C1", at(8), duration=90)
    exact = make_case("EM-60", duration=30, theatre_id=None)
    too_late = make_case("EM-61", duration=30, theatre_id=None)
    state = make_state([scheduled], [exact, too_late], now=at(9), theatres=[THEATRES[0]])
    assert compute_deadline(at(9)) == at(10)
    assert find_free_slot(exact, state, at(9), at(10)) == ("OT1", at(10))
    assert find_free_slot(too_late, state, at(9), at(9) + timedelta(minutes=59)) is None


def test_free_slot_search_retries_when_shared_equipment_becomes_available():
    equipment_user = make_case("C1", at(8), duration=30, theatre_id="OT2",
                               equipment=("C-arm",))
    incoming = make_case("EM", duration=30, theatre_id=None, equipment=("C-arm",))
    state = make_state([equipment_user], [incoming], now=at(8),
                       equipment_counts={"C-arm": 1})
    assert find_free_slot(incoming, state, at(8)) == ("OT1", at(8, 45))


def test_second_emergency_during_reschedule_does_not_double_bump_or_lose_case(monkeypatch):
    from ot_engine import reschedule

    elective = make_case("E1", at(9), duration=60)
    first = make_case("EM1", duration=60, theatre_id=None)
    second = make_case("EM2", duration=20, theatre_id=None)
    state = make_state([elective], [first, second], now=at(8), theatres=[THEATRES[0]],
                       blocks=blocks_for_next_two_days(),
                       emergency_theatre_id="OT1")
    original = reschedule._find_next_slot
    nested = {"done": False}

    def call_second_while_first_is_pending(case, live_state):
        if not nested["done"]:
            nested["done"] = True
            result = handle_emergency_add(
                LiveEvent(2, at(8, 35), "EMERGENCY_ADD", "EM2"), live_state
            )
            assert result
        return original(case, live_state)

    monkeypatch.setattr(reschedule, "_find_next_slot", call_second_while_first_is_pending)
    assert handle_emergency_add(LiveEvent(1, at(7, 59), "EMERGENCY_ADD", "EM1"), state)
    assert state.info["E1"].bumped_once
    assert sum(record.case_id == "E1" for record in state.bump_log) == 1
    assert "E1" in {case.case_id for case in state.schedule}
    assert {case.case_id for case in state.schedule} >= {"EM1", "EM2", "E1"}
