from datetime import timedelta

from ot_engine.bump import (
    apply_bump, candidate_bumps, is_bumpable, is_premedicated, select_bump,
)
from tests.live_fixtures import at, make_case, make_state


def test_latest_start_then_lowest_case_id_wins():
    earlier = make_case("C-1", at(10), theatre_id="OT1")
    tie_z = make_case("C-Z", at(12), theatre_id="OT1")
    tie_a = make_case("C-A", at(12), theatre_id="OT2")
    incoming = make_case("EM-1", duration=30, theatre_id=None)
    state = make_state([earlier, tie_z, tie_a], [incoming], now=at(8))
    assert select_bump(incoming, state).case_id == "C-A"


def test_premedication_59_and_exactly_60_minute_boundary():
    case = make_case("C1", at(12))
    state = make_state([case], now=at(11, 1))
    assert is_premedicated("C1", state)
    assert not is_bumpable(case, state)
    state.now = at(11, 0)
    assert is_premedicated("C1", state)
    assert not is_bumpable(case, state)
    state.now = at(10, 59)
    assert not is_premedicated("C1", state)
    assert is_bumpable(case, state)


def test_latest_candidate_that_fails_resource_check_is_skipped():
    latest = make_case("LATEST", at(12), surgeon_id="SHARED")
    next_latest = make_case("NEXT", at(10))
    busy = make_case("BUSY", at(12), theatre_id="OT2", surgeon_id="SHARED")
    incoming = make_case("EM", duration=30, theatre_id=None, surgeon_id="SHARED")
    latest.surgeon_id = "S-OTHER"
    state = make_state([next_latest, latest, busy], [incoming], now=at(8))
    state.info["BUSY"].status = "BEGUN"
    assert select_bump(incoming, state).case_id == "NEXT"
    assert [case.case_id for case in candidate_bumps(incoming, state)] == ["NEXT"]


def test_bump_candidate_in_different_theatre_frees_emergency_surgeon():
    from ot_engine.models import Theatre
    from ot_engine.emergency import handle_emergency_add
    from ot_engine.live_models import LiveEvent

    theatres = [
        Theatre("TH-A", "general", 8 * 60, 17 * 60),
        Theatre("TH-B", "general", 8 * 60, 17 * 60),
    ]
    blocking_case = make_case("BLOCK", at(8), duration=90, theatre_id="TH-A")
    early_case = make_case("EARLY", at(8), duration=15, theatre_id="TH-B")
    candidate = make_case("CANDIDATE", at(9, 5), duration=30, theatre_id="TH-B",
                          surgeon_id="SURGEON-X")
    incoming = make_case("EMERGENCY", duration=20, theatre_id=None,
                         surgeon_id="SURGEON-X")
    state = make_state(
        [blocking_case, early_case, candidate], [incoming], now=at(8),
        theatres=theatres,
    )
    assert handle_emergency_add(
        LiveEvent(1, at(8), "EMERGENCY_ADD", "EMERGENCY"), state
    )
    assert state.info["CANDIDATE"].bumped_once
    assert incoming.theatre_id == "TH-B"
    assert incoming.start == at(8, 45)


def test_bumped_case_cannot_be_bumped_again():
    case = make_case("C1", at(12))
    incoming = make_case("EM", theatre_id=None)
    state = make_state([case], [incoming], now=at(8))
    record = apply_bump(case, state, type("Event", (), {
        "timestamp": at(8), "case_id": "EM"
    })())
    assert record.case_id == "C1"
    assert not is_bumpable(case, state)
    assert "C1" not in [item.case_id for item in state.schedule]


def test_explicit_premedication_timestamp_and_fallback_are_both_used():
    case = make_case("C1", at(12))
    state = make_state([case], now=at(10))
    assert not is_premedicated("C1", state)
    state.info["C1"].premedication_timestamp = at(11, 10)
    assert is_premedicated("C1", state)
    state.info["C1"].premedication_timestamp = at(10, 59)
    assert not is_premedicated("C1", state)
