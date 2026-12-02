from ot_engine.reschedule import reschedule_case
from tests.live_fixtures import at, blocks_for_next_two_days, make_case, make_state


def test_reschedule_uses_earliest_same_specialty_block_in_next_two_days():
    case = make_case("C1", theatre_id=None, specialty="ORTHO")
    state = make_state(cases=[case], blocks=blocks_for_next_two_days(), now=at(9))
    assert reschedule_case("C1", state)
    assert case.start == at(8, day_offset=1)
    assert case.theatre_id == "OT1"
    assert state.info["C1"].status == "SCHEDULED"
    assert not state.unscheduled


def test_no_matching_slot_in_two_days_marks_case_unscheduled():
    case = make_case("C1", theatre_id=None, specialty="ORTHO")
    state = make_state(cases=[case], now=at(9))
    assert reschedule_case("C1", state)
    assert state.info["C1"].status == "UNSCHEDULED"
    assert state.unscheduled == ["C1"]
    assert not case.is_placed


def test_reschedule_queue_is_idempotent_for_same_case():
    case = make_case("C1", theatre_id=None)
    state = make_state(cases=[case], blocks=blocks_for_next_two_days(), now=at(9))
    state.reschedule_queue.append("C1")
    assert reschedule_case("C1", state)
    assert state.reschedule_queue == []
    assert len([item for item in state.schedule if item.case_id == "C1"]) == 1
