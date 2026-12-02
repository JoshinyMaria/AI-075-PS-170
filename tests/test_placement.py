from unittest.mock import patch

from ot_engine.b_adapter import find_slot
from ot_engine.emergency import insert_emergency
from ot_engine.placement import can_place, place_case
from ot_engine.models import Theatre
from tests.live_fixtures import at, make_case, make_state


def test_every_live_insert_uses_the_single_can_place_gate():
    case = make_case("C1", theatre_id=None)
    state = make_state(cases=[case])
    with patch("ot_engine.placement.can_place", wraps=can_place) as gate:
        assert place_case(case, "OT1", at(8), state)
        other = make_case("C2", theatre_id=None)
        state.cases[other.case_id] = other
        state.info[other.case_id] = state.info["C1"].__class__(other.case_id)
        assert insert_emergency(other, state, "OT2", at(8))
        assert gate.call_count == 2


def test_theatre_conflicts_turnover_and_overtime_are_in_the_gate():
    theatre = Theatre("OT1", "general", 8 * 60, 17 * 60)
    existing = make_case("C1", at(9), duration=60)
    state = make_state([existing], theatres=[theatre])
    assert not can_place(make_case("OVERLAP", duration=30), "OT1", at(9, 30), state)
    assert not can_place(make_case("TURNOVER", duration=30), "OT1", at(10), state)
    assert can_place(make_case("TURNOVER-OK", duration=30), "OT1", at(10, 30), state)
    assert can_place(make_case("EXACT-OT", duration=60), "OT1", at(16, 30), state)
    assert not can_place(make_case("OVER-OT", duration=60), "OT1", at(16, 31), state)


def test_infectious_and_cardiac_turnover_use_b_rule_fallback():
    general = Theatre("OT1", "general", 8 * 60, 17 * 60)
    infectious = make_case("INF", at(9), duration=60)
    state = make_state([infectious], theatres=[general])
    state.info["INF"].infectious = True
    assert not can_place(make_case("TOO-SOON", duration=30), "OT1", at(10, 44), state)
    assert can_place(make_case("OK", duration=30), "OT1", at(10, 45), state)

    cardiac = Theatre("OT-CARD", "cardiac", 8 * 60, 17 * 60)
    cardiac_case = make_case("CARD-1", at(9), duration=60, theatre_id="OT-CARD")
    cardiac_state = make_state([cardiac_case], theatres=[cardiac])
    assert not can_place(make_case("CARD-2", duration=30), "OT-CARD", at(10, 59), cardiac_state)
    assert can_place(make_case("CARD-3", duration=30), "OT-CARD", at(11), cardiac_state)


def test_surgeon_unavailability_window_blocks_a_live_placement():
    case = make_case("C1", duration=30, theatre_id=None)
    state = make_state(cases=[case])
    state.surgeon_unavailable[case.surgeon_id] = [(at(9), at(10))]
    assert not can_place(case, "OT1", at(9), state)
    assert can_place(case, "OT1", at(10), state)


def test_b_adapter_find_slot_is_the_shared_swap_point():
    existing = make_case("C1", at(9), duration=30, theatre_id="OT1")
    incoming = make_case("C2", duration=30, theatre_id=None)
    state = make_state([existing])
    assert find_slot(incoming, "OT1", at(9), at(11), state) == at(10)
