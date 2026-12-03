"""Member B tests: BR-05 to BR-09 and B's edge cases."""
from datetime import date, datetime

from ot_engine.models import Theatre, Block, EquipmentItem, Anaesthetist
from ot_engine.loaders import Resources
from ot_engine.surgery_requests import SurgeryRequest, HistoryRecord, load_requests, load_history
from ot_engine.estimator import estimate, round_up
from ot_engine.scheduler import Scheduler, sequence
from ot_engine.overrun import handle_overrun
from ot_engine.reports import utilisation

DAY = date(2026, 12, 3)   # Thursday, weekday 3


def req(cid, dur=60, specialty="GEN", surgeon=None, **kw):
    d = dict(case_id=cid, patient="P", procedure="PROC", surgeon_id=surgeon or f"S_{cid}",
             specialty=specialty, urgency="ELECTIVE", requested_date=DAY,
             anaesthesia="GENERAL", asa=1, duration_min=dur)
    d.update(kw)
    return SurgeryRequest(**d)


def make(blocks=(("OT1", "GEN"),), types=None, anaesthetists=3):
    types = types or {}
    theatres = [Theatre(tid, types.get(tid, "general")) for tid, _ in blocks]
    return Scheduler(Resources(
        theatres=theatres,
        blocks=[Block(tid, 3, sp) for tid, sp in blocks],
        equipment=[EquipmentItem("C-arm", 1)],
        anaesthetists=[Anaesthetist(f"A0{i + 1}") for i in range(anaesthetists)]))


def hist(surgeon, mins, n, day0=1):
    return [HistoryRecord(surgeon, "PROC", mins, date(2026, 1, day0 + i)) for i in range(n)]


def hm(case):
    return f"{case.start:%H:%M}-{case.end:%H:%M}"


# ---- BR-05 -----------------------------------------------------------
def test_surgeon_with_exactly_three_prior_cases_uses_own_mean():
    h = hist("S1", 60, 3) + hist("S2", 180, 5)
    assert estimate(req("c", surgeon="S1"), h) == 60


def test_surgeon_with_two_prior_cases_uses_procedure_mean():
    h = hist("S1", 60, 2) + hist("S2", 180, 2)
    assert estimate(req("c", surgeon="S1"), h) == 120


def test_only_last_ten_cases_count():
    h = hist("S1", 300, 5) + hist("S1", 60, 10, day0=10)
    assert estimate(req("c", surgeon="S1"), h) == 60


def test_asa3_adds_15_percent_and_rounds_up():
    h = hist("S1", 60, 3)
    assert estimate(req("c", surgeon="S1", asa=3), h) == 75     # 69 -> 75
    assert round_up(300 * 1.15) == 345                          # no float spill to 360


# ---- BR-06 / BR-07 ---------------------------------------------------
def test_turnover_30_between_cases():
    s = make()
    s.schedule_day(DAY, [req("a", 60), req("b", 60)])
    a, b = sorted(s.schedule, key=lambda c: c.start)
    assert (hm(a), hm(b)) == ("08:00-09:00", "09:30-10:30")


def test_turnover_45_after_infectious_and_infectious_goes_last():
    s = make()
    s.schedule_day(DAY, [req("inf", 60, infectious=True), req("a", 60), req("b", 60)])
    order = [c.case_id for c in sorted(s.schedule, key=lambda c: c.start)]
    assert order[-1] == "inf"
    s2 = make()
    s2.requests["x"] = req("x", 60, infectious=True)
    s2.commit(s2.requests["x"], s2.find_slot(s2.requests["x"], [DAY]))
    nxt = req("y", 60)
    assert hm(s2.commit(nxt, s2.find_slot(nxt, [DAY]))) == "09:45-10:45"


def test_turnover_60_in_cardiac_theatre():
    s = make(blocks=(("OT1", "GEN"),), types={"OT1": "cardiac"})
    s.schedule_day(DAY, [req("a", 60), req("b", 60)])
    a, b = sorted(s.schedule, key=lambda c: c.start)
    assert hm(b) == "10:00-11:00"


def test_sequencing_order():
    rs = [req("old", 60, asa=1), req("diab", 60, diabetic=True, asa=3),
          req("paed", 30, paediatric=True, asa=2), req("inf", 200, infectious=True),
          req("long2", 120, asa=2), req("short2", 60, asa=2)]
    assert [r.case_id for r in sequence(rs)] == ["paed", "diab", "old", "long2", "short2", "inf"]


# ---- BR-08 -----------------------------------------------------------
def test_case_ending_exactly_30_min_after_close_is_scheduled():
    s = make()
    assert s.schedule_day(DAY, [req("a", 750)]) == []            # 08:00 + 12h30 = 20:30
    assert hm(s.schedule[0]) == "08:00-20:30"


def test_case_ending_45_min_after_close_is_rejected():
    s = make()
    assert [r.case_id for r in s.schedule_day(DAY, [req("a", 765)])] == ["a"]


def test_overrun_pushes_later_case_past_limit():
    s = make()
    s.schedule_day(DAY, [req("a", 600), req("b", 120)])          # a 08:00-18:00, b 18:30-20:30
    assert hm(s.schedule[1]) == "18:30-20:30"
    displaced = handle_overrun(s, "a", 15)
    assert [r.case_id for r in displaced] == ["b"]
    assert [c.case_id for c in s.schedule] == ["a"]


def test_overrun_shifts_later_case_and_logs_overtime():
    s = make()
    s.schedule_day(DAY, [req("a", 240), req("b", 240)])          # b 12:30-16:30
    assert handle_overrun(s, "a", 30) == []
    assert hm(next(c for c in s.schedule if c.case_id == "b")) == "13:00-17:00"
    s2 = make()
    s2.schedule_day(DAY, [req("a", 690)])                        # ends 19:30
    handle_overrun(s2, "a", 45)                                  # ends 20:15
    assert s2.overtime == {"a": 15}


# ---- resources through A's check_resources ----------------------------
def test_same_surgeon_cannot_be_in_two_theatres():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "GEN")))
    s.schedule_day(DAY, [req("a", 60, surgeon="S1"), req("b", 60, surgeon="S1")])
    a, b = sorted(s.schedule, key=lambda c: c.start)
    assert b.start >= a.end


def test_each_overlapping_general_case_gets_a_different_anaesthetist():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "GEN")))
    s.schedule_day(DAY, [req("a", 60), req("b", 60)])
    assert {c.start for c in s.schedule} == {datetime(2026, 12, 3, 8)}
    assert len({c.anaesthetist_id for c in s.schedule}) == 2


def test_equipment_reprocessing_pushes_second_case():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "GEN")))
    s.schedule_day(DAY, [req("a", 60, equipment=("C-arm",)), req("b", 60, equipment=("C-arm",))])
    a, b = sorted(s.schedule, key=lambda c: c.start)
    assert b.start == datetime(2026, 12, 3, 9, 15)               # 09:00 end + 15 min reprocessing


# ---- BR-04 through the scheduler -------------------------------------
def test_released_block_takes_overflow():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "ORTHO")))
    left = s.schedule_day(DAY, [req("g1", 720), req("g2", 720)])
    assert left == [] and {c.theatre_id for c in s.schedule} == {"OT1", "OT2"}


def test_block_exactly_75_percent_is_not_released():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "ORTHO")))
    left = s.schedule_day(DAY, [req("g1", 720), req("g2", 720), req("o1", 540, specialty="ORTHO")])
    assert [r.case_id for r in left] == ["g2"]


def test_emergency_theatre_is_never_used_for_electives():
    s = make(blocks=(("OT1", "GEN"), ("OT6", "EMERGENCY")))
    left = s.schedule_day(DAY, [req("g1", 720), req("g2", 720)])
    assert [r.case_id for r in left] == ["g2"]


# ---- BR-09 -----------------------------------------------------------
def test_utilisation_flags():
    s = make(blocks=(("OT1", "GEN"), ("OT2", "GEN"), ("OT3", "GEN")))
    s.schedule_day(DAY, [req("a", 360), req("b", 700), req("c", 540)])
    rows = {tid: (pct, flag) for tid, pct, flag in utilisation(s, DAY)}
    assert rows["OT1"] == (97.2, "OVER-UTILISED")
    assert rows["OT2"] == (75.0, "")
    assert rows["OT3"] == (50.0, "UNDER-UTILISED")


# ---- loaders ---------------------------------------------------------
def test_bad_request_rows_are_rejected_with_line_numbers(tmp_path):
    f = tmp_path / "requests.csv"
    f.write_text("case_id,patient,procedure,surgeon_id,specialty,urgency,requested_date,anaesthesia,asa\n"
                 "R1,P1,PROC,S1,GEN,ELECTIVE,2026-12-03,GENERAL,2\n"
                 "R2,P2,PROC,S1,GEN,SOMETIME,2026-12-03,GENERAL,2\n"
                 "R1,P3,PROC,S1,GEN,ELECTIVE,2026-12-03,GENERAL,2\n"
                 "R4,P4,PROC,S1,GEN,ELECTIVE,2026-12-03,GENERAL,9\n")
    out, errors = load_requests(f)
    assert [r.case_id for r in out] == ["R1"]
    assert len(errors) == 3 and "line 3" in errors[0] and "duplicate" in errors[1]


def test_history_loader_rejects_bad_duration(tmp_path):
    f = tmp_path / "history.csv"
    f.write_text("surgeon_id,procedure,duration_min,date\nS1,PROC,90,2026-01-01\nS1,PROC,abc,2026-01-02\n")
    out, errors = load_history(f)
    assert len(out) == 1 and "line 3" in errors[0]


def test_alternative_header_names_are_accepted(tmp_path):
    f = tmp_path / "requests.csv"
    f.write_text("request_id,patient_id,procedure_code,surgeon,specialty,urgency,requested_date,"
                 "equipment_needed,anaesthesia_type,asa_grade\n"
                 "R1,P1,PROC,S1,GEN,ELECTIVE,2026-12-03,C-arm;Microscope,regional,3\n")
    out, errors = load_requests(f)
    assert errors == [] and out[0].equipment == ("C-arm", "Microscope") and out[0].asa == 3
