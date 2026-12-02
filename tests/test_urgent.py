from ot_engine.urgent import can_displace, schedule_urgent
from ot_engine.dispatcher import handle_event
from ot_engine.live_models import LiveEvent
from ot_engine.models import Theatre
from tests.live_fixtures import at, make_case, make_state


def test_urgent_never_displaces_current_day_elective():
    today_case = make_case("TODAY", at(9), duration=480)
    urgent = make_case("URG", duration=30, theatre_id=None)
    state = make_state([today_case], [urgent], now=at(9),
                       theatres=[Theatre("OT1", "general", 8 * 60, 17 * 60)])
    assert not can_displace(today_case, urgent, state)
    assert schedule_urgent(urgent, state)
    assert today_case in state.schedule
    assert not state.info["TODAY"].bumped_once
    assert urgent.start.date() != today_case.start.date()


def test_urgent_can_displace_a_feasible_elective_tomorrow_only():
    today_case = make_case("TODAY", at(9), duration=480)
    tomorrow_case = make_case("TOMORROW", at(8, day_offset=1), duration=540)
    urgent = make_case("URG", duration=30, theatre_id=None)
    state = make_state([today_case, tomorrow_case], [urgent], now=at(9),
                       theatres=[Theatre("OT1", "general", 8 * 60, 17 * 60)])
    assert can_displace(tomorrow_case, urgent, state)
    assert schedule_urgent(urgent, state)
    assert state.info["TOMORROW"].bumped_once
    assert urgent.start.date() == at(9, day_offset=1).date()


def test_emergency_add_with_urgent_priority_reaches_urgent_scheduler():
    urgent = make_case("URG", duration=30, theatre_id=None)
    state = make_state(cases=[urgent], now=at(8))
    event = LiveEvent(
        1, at(8), "EMERGENCY_ADD", "URG", payload={"raw": '{"priority":"URGENT"}'}
    )
    assert handle_event(event, state)
    assert state.info["URG"].priority == "URGENT"
    assert urgent.is_placed
    assert any("routed as URGENT" in entry for entry in state.event_log)


def test_existing_urgent_priority_reaches_urgent_scheduler():
    urgent = make_case("URG", duration=30, theatre_id=None)
    state = make_state(cases=[urgent], now=at(8))
    state.info["URG"].priority = "URGENT"
    assert handle_event(LiveEvent(1, at(8), "EMERGENCY_ADD", "URG"), state)
    assert urgent.is_placed
