from ot_engine.dispatcher import run_all_events
from ot_engine.live_models import LiveEvent
from tests.live_fixtures import at, make_case, make_state
from unittest.mock import patch


def result(events):
    state = make_state(
        [make_case("C1", at(10)), make_case("C2", at(11))], now=at(9)
    )
    run_all_events(events, state)
    return (
        [(case.case_id, case.theatre_id, case.start.isoformat()) for case in state.schedule],
        sorted(state.unscheduled),
        sorted(state.event_log),
    )


def test_repeated_and_equal_timestamp_shuffled_events_are_identical():
    events = [
        LiveEvent(1, at(9), "CANCEL", "C1"),
        LiveEvent(2, at(9), "CANCEL", "C2"),
    ]
    shuffled = [
        LiveEvent(1, at(9), "CANCEL", "C2"),
        LiveEvent(2, at(9), "CANCEL", "C1"),
    ]
    assert result(events) == result(events)
    assert result(events) == result(shuffled)


def test_case_overrun_is_delegated_to_member_b_adapter_only():
    event = LiveEvent(1, at(9), "CASE_OVERRUN", "C1")
    state = make_state(now=at(8))
    with patch("ot_engine.dispatcher.handle_overrun", return_value="delegated") as handler:
        from ot_engine.dispatcher import handle_event

        assert handle_event(event, state) == "delegated"
        # BR-08 integration requires C LiveState so B can mutate and reschedule consistently.
        handler.assert_called_once_with(event, state)


def test_unknown_and_malformed_events_are_logged_and_skipped():
    state = make_state(now=at(8))
    events = [
        LiveEvent(1, at(9), "NOT_A_REAL_EVENT"),
        None,
    ]
    assert run_all_events(events, state) == [False]
    assert any("unknown event type skipped" in line for line in state.event_log)
    assert any("invalid event skipped" in line for line in state.event_log)
