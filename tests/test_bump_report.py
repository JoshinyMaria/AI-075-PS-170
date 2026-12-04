from ot_engine.bump_report import BUMP_REPORT_COLUMNS, format_bump_report, write_bump_report
from ot_engine.live_models import BumpRecord
from tests.live_fixtures import at


def test_bump_report_has_stable_assumed_header_and_order(tmp_path):
    records = [
        BumpRecord(at(9), "EM2", "C2", "OT2", at(10), "RESCHEDULED"),
        BumpRecord(at(8), "EM1", "C1", "OT1", at(11), "UNSCHEDULED"),
    ]
    text = format_bump_report(records)
    assert text.splitlines()[0] == ",".join(BUMP_REPORT_COLUMNS)
    assert text.splitlines()[1].startswith("2026-12-03T08:00:00,EM1,C1,")
    output = tmp_path / "bumps.csv"
    assert write_bump_report(output, records) == text
    assert output.read_text(encoding="utf-8") == text
