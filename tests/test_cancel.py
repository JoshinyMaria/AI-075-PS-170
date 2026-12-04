from ot_engine.cancel import handle_cancel
from ot_engine.live_models import LiveEvent
from tests.live_fixtures import at, make_case, make_state


def test_cancel_releases_future_case_slot_and_logs():
    case = make_case("C1", at(10))
    state = make_state([case], now=at(9))
    assert handle_cancel(LiveEvent(1, at(9), "CANCEL", "C1"), state)
    assert not state.schedule
    assert state.info["C1"].status == "CANCELLED"
    assert "CANCEL accepted" in state.event_log[-1]


def test_cancel_rejects_unknown_or_begun_cases():
    case = make_case("C1", at(9))
    state = make_state([case], now=at(9))
    assert not handle_cancel(LiveEvent(1, at(9), "CANCEL", "NOPE"), state)
    assert not handle_cancel(LiveEvent(2, at(9), "CANCEL", "C1"), state)
    assert state.schedule == [case]
