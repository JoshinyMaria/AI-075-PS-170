from datetime import datetime

from ot_engine.live_models import LiveEvent
from ot_engine.surgeon_unavailable import affected_cases, handle_surgeon_unavailable
from tests.live_fixtures import at, blocks_for_next_two_days, make_case, make_state


def test_window_moves_only_overlapping_bookings_and_gate_keeps_surgeon_out():
    affected = make_case("AFFECTED", at(8, 30, day_offset=1), duration=30)
    unaffected = make_case("UNRELATED", at(10, 30, day_offset=1), duration=30,
                           theatre_id="OT2")
    state = make_state([affected, unaffected],
                       blocks=blocks_for_next_two_days(theatre_id="OT1"),
                       now=at(8))
    event = LiveEvent(
        1, at(8), "SURGEON_UNAVAILABLE", surgeon_id=affected.surgeon_id,
        payload={"start": at(8, day_offset=1).isoformat(),
                 "end": at(9, day_offset=1).isoformat()},
    )
    assert handle_surgeon_unavailable(event, state)
    assert unaffected in state.schedule
    assert affected in state.schedule
    assert affected.start == at(9, day_offset=1)
    assert state.surgeon_unavailable[affected.surgeon_id] == [
        (at(8, day_offset=1), at(9, day_offset=1))
    ]
    assert not state.info[affected.case_id].bumped_once


def test_missing_window_uses_and_logs_two_day_reschedule_horizon():
    case = make_case("AFFECTED", at(9), duration=30)
    state = make_state([case], blocks=blocks_for_next_two_days(), now=at(8))
    event = LiveEvent(1, at(8), "SURGEON_UNAVAILABLE",
                      surgeon_id=case.surgeon_id)
    assert handle_surgeon_unavailable(event, state)
    start, end = state.surgeon_unavailable[case.surgeon_id][0]
    assert start == at(8)
    assert end == datetime.combine(at(8, day_offset=3).date(), datetime.min.time())
    assert any("no window supplied" in entry for entry in state.event_log)
    assert state.info[case.case_id].status == "UNSCHEDULED"


def test_affected_cases_use_fixed_start_then_case_id_order_and_do_not_bump():
    later = make_case("Z", at(11), surgeon_id="S1")
    tied_z = make_case("Z-TIE", at(10), surgeon_id="S1")
    tied_a = make_case("A-TIE", at(10), surgeon_id="S1")
    state = make_state([later, tied_z, tied_a], blocks=blocks_for_next_two_days(), now=at(9))
    assert [case.case_id for case in affected_cases("S1", state, at(9))] == [
        "A-TIE", "Z-TIE", "Z"
    ]
    assert handle_surgeon_unavailable(
        LiveEvent(
            1, at(9), "SURGEON_UNAVAILABLE", surgeon_id="S1",
            payload={"start": at(9, 30).isoformat(), "end": at(10, 30).isoformat()},
        ), state
    )
    assert all(not state.info[case.case_id].bumped_once for case in (later, tied_z, tied_a))
    assert all(state.info[case.case_id].status == "SCHEDULED" for case in (later, tied_z, tied_a))
