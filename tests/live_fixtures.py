from datetime import datetime, timedelta
import csv
import json
from pathlib import Path

from ot_engine.live_models import LiveCaseInfo, LiveState
from ot_engine.loaders import load_resources
from ot_engine.models import Block, Case, Theatre

BASE = datetime(2026, 12, 3, 8, 0)
THEATRES = [Theatre("OT1", "general", 8 * 60, 17 * 60),
            Theatre("OT2", "general", 8 * 60, 17 * 60)]


def at(hour, minute=0, day_offset=0):
    return BASE + timedelta(days=day_offset, hours=hour - 8, minutes=minute)


def make_case(case_id, start=None, duration=60, theatre_id="OT1",
              surgeon_id=None, specialty="ORTHO", equipment=()):
    return Case(case_id, surgeon_id or f"S-{case_id}", None, "GENERAL",
                tuple(equipment), duration, specialty, theatre_id, start)


def make_state(schedule=(), cases=(), now=None, theatres=None, blocks=None,
               emergency_theatre_id=None, equipment_counts=None):
    schedule = list(schedule)
    all_cases = {case.case_id: case for case in schedule}
    all_cases.update({case.case_id: case for case in cases})
    info = {}
    for case in all_cases.values():
        status = "SCHEDULED" if case.is_placed else "UNSCHEDULED"
        info[case.case_id] = LiveCaseInfo(
            case.case_id, scheduled_start=case.start, status=status
        )
    return LiveState(
        schedule=schedule, info=info, now=now or BASE,
        cases=all_cases, theatres=list(theatres or THEATRES),
        blocks=list(blocks or []), emergency_theatre_id=emergency_theatre_id,
        equipment_counts=dict(equipment_counts or {}),
    )


def blocks_for_next_two_days(specialty="ORTHO", theatre_id="OT1"):
    return [
        Block(theatre_id, (BASE.date() + timedelta(days=offset)).weekday(), specialty)
        for offset in (1, 2)
    ]


def build_synthetic_day3(tmp_path, reverse_equal_events=False):
    """Create a non-sample end-to-end live scenario with resource and event CSVs."""
    day = datetime(2031, 2, 4)
    tomorrow = day + timedelta(days=1)
    day_after = day + timedelta(days=2)
    root = Path(tmp_path)

    def write_csv(name, header, rows):
        path = root / name
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)
        return path

    theatres_path = write_csv(
        "theatres.csv", ("theatre_id", "type", "open", "close"),
        (("THX9", "general", "07:30", "17:30"),
         ("THY8", "general", "07:30", "17:30"),
         ("THZ7", "general", "07:30", "17:30")),
    )
    blocks_path = write_csv(
        "blocks.csv", ("theatre_id", "weekday", "specialty"),
        (("THY8", tomorrow.weekday(), "NEURO-TEST"),
         ("THY8", day_after.weekday(), "NEURO-TEST"),
         ("THZ7", tomorrow.weekday(), "SURGERY-TEST"),
         ("THZ7", day_after.weekday(), "SURGERY-TEST")),
    )
    equipment_path = write_csv("equipment.csv", ("item", "count"), ())
    surgeons = (
        ("SR-Z1", "Surgeon Synthetic One", "NEURO-TEST"),
        ("SR-Z2", "Surgeon Synthetic Two", "NEURO-TEST"),
        ("SR-Z3", "Surgeon Synthetic Three", "SURGERY-TEST"),
        ("SR-Z4", "Surgeon Synthetic Four", "SURGERY-TEST"),
        ("SR-Z5", "Surgeon Synthetic Five", "SURGERY-TEST"),
    )
    surgeons_path = write_csv(
        "surgeons.csv", ("surgeon_id", "name", "specialty"), surgeons
    )
    anaesthetists_path = write_csv(
        "anaesthetists.csv", ("anaesthetist_id", "name"),
        (("AN-Z9", "Anaesthetist Synthetic"),),
    )
    resources = load_resources(
        theatres_path, blocks_path, equipment_path, surgeons_path,
        anaesthetists_path,
    )
    assert not resources.errors

    cases = {
        "ZX-901": make_case("ZX-901", duration=30, theatre_id=None,
                            surgeon_id="SR-Z1"),
        "ZX-902": make_case("ZX-902", duration=30, theatre_id=None,
                            surgeon_id="SR-Z2"),
        "ZX-903": make_case("ZX-903", datetime.combine(tomorrow.date(), datetime.min.time())
                            + timedelta(hours=7, minutes=30), duration=30,
                            theatre_id="THZ7", surgeon_id="SR-Z3",
                            specialty="SURGERY-TEST"),
        "ZX-904": make_case("ZX-904", datetime.combine(tomorrow.date(), datetime.min.time())
                            + timedelta(hours=11), duration=30,
                            theatre_id="THZ7", surgeon_id="SR-Z4",
                            specialty="SURGERY-TEST"),
        "ZX-905": make_case("ZX-905", datetime.combine(tomorrow.date(), datetime.min.time())
                            + timedelta(hours=12), duration=30,
                            theatre_id="THZ7", surgeon_id="SR-Z5",
                            specialty="SURGERY-TEST"),
    }
    blocker = make_case(
        "ZX-BLOCK", datetime.combine(day.date(), datetime.min.time())
        + timedelta(hours=8), duration=195, theatre_id="THX9",
        surgeon_id="SR-Z5", specialty="SURGERY-TEST",
    )
    premedicated = make_case(
        "ZX-PRE", datetime.combine(day.date(), datetime.min.time())
        + timedelta(hours=9, minutes=15), duration=15, theatre_id="THY8",
        surgeon_id="SR-Z2", specialty="NEURO-TEST",
    )
    elective = make_case(
        "ZX-BUMP", datetime.combine(day.date(), datetime.min.time())
        + timedelta(hours=10, minutes=15), duration=30, theatre_id="THY8",
        surgeon_id="SR-Z2", specialty="NEURO-TEST",
    )
    cases["ZX-BLOCK"] = blocker
    theatres_blocker = make_case(
        "ZX-THIRD-BLOCK",
        datetime.combine(day.date(), datetime.min.time()) + timedelta(hours=8),
        duration=150, theatre_id="THZ7", surgeon_id="SR-Z4",
        specialty="SURGERY-TEST",
    )
    cases["ZX-THIRD-BLOCK"] = theatres_blocker
    cases["ZX-PRE"] = premedicated
    cases["ZX-BUMP"] = elective

    payload_window = json.dumps({
        "start": (datetime.combine(tomorrow.date(), datetime.min.time())
                  + timedelta(hours=7, minutes=30)).isoformat(),
        "end": (datetime.combine(tomorrow.date(), datetime.min.time())
                + timedelta(hours=8, minutes=30)).isoformat(),
    }, separators=(",", ":"))
    event_rows = [
        (day.replace(hour=8).isoformat(), "EMERGENCY_ADD", "ZX-901", "", ""),
        (day.replace(hour=9).isoformat(), "EMERGENCY_ADD", "ZX-902", "", ""),
        (day.replace(hour=9, minute=1).isoformat(), "SURGEON_UNAVAILABLE", "",
         "SR-Z3", payload_window),
        (day.replace(hour=9, minute=2).isoformat(), "CANCEL", "ZX-904", "", ""),
        (day.replace(hour=9, minute=2).isoformat(), "CANCEL", "ZX-905", "", ""),
    ]
    if reverse_equal_events:
        event_rows[-2:] = reversed(event_rows[-2:])
    events_path = write_csv("events.csv", (
        "timestamp", "type", "case_id", "surgeon_id", "payload"
    ), event_rows)
    state = LiveState(
        schedule=[blocker, theatres_blocker, premedicated, elective, cases["ZX-903"],
                  cases["ZX-904"], cases["ZX-905"]],
        cases=cases, theatres=resources.theatres, blocks=resources.blocks,
        equipment_counts=resources.equipment_counts,
        emergency_theatre_id="THY8", now=day,
    )
    return resources, state, events_path
