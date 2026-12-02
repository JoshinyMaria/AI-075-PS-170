from datetime import datetime, date, timedelta

from ot_engine.intervals import overlaps, max_concurrency
from ot_engine.models import Case, Theatre, Block, GENERAL, LOCAL, REGIONAL
from ot_engine.resources import (check_surgeon, check_anaesthetist, check_anaesthesia_switch,
                                 check_equipment, check_resources)
from ot_engine.blocks import is_block_released

D = date(2026, 12, 3)


def t(h, m=0):
    return datetime(2026, 12, 3, h, m)


def case(cid, theatre, start, dur=60, surgeon="S1", anae="A1", typ=GENERAL, equip=(), spec="ORTHO"):
    return Case(cid, surgeon, anae, typ, tuple(equip), dur, spec, theatre, start)


# ---- interval helper -----------------------------------------------------
def test_touching_intervals_do_not_overlap():
    assert not overlaps(t(9), t(10), t(10), t(11))
    assert overlaps(t(9), t(10), t(9, 59), t(11))


def test_max_concurrency():
    assert max_concurrency([(t(9), t(10)), (t(10), t(11))]) == 1
    assert max_concurrency([(t(9), t(11)), (t(10), t(12)), (t(10, 30), t(11, 30))]) == 3


# ---- BR-01 surgeon -------------------------------------------------------
def test_surgeon_cannot_be_in_two_theatres():
    sched = [case("C1", "OT1", t(9), 120)]
    assert not check_surgeon(case("C2", "OT2", t(10)), sched)
    assert check_surgeon(case("C2", "OT2", t(11)), sched)          # starts exactly when C1 ends
    assert check_surgeon(case("C2", "OT2", t(10), surgeon="S2"), sched)


# ---- BR-02 anaesthetist --------------------------------------------------
def test_anaesthetist_two_theatres_only_for_local_or_regional():
    sched = [case("C1", "OT1", t(9), 120, surgeon="S1", typ=REGIONAL)]
    assert check_anaesthetist(case("C2", "OT2", t(10), surgeon="S2", typ=LOCAL), sched)
    assert not check_anaesthetist(case("C2", "OT2", t(10), surgeon="S2", typ=GENERAL), sched)


def test_anaesthetist_never_three_theatres():
    sched = [case("C1", "OT1", t(9), 120, surgeon="S1", typ=LOCAL),
             case("C2", "OT2", t(9), 120, surgeon="S2", typ=LOCAL)]
    assert not check_anaesthetist(case("C3", "OT3", t(10), surgeon="S3", typ=LOCAL), sched)


def test_edge_regional_case_switches_to_general_while_covering_two_theatres():
    sched = [case("C1", "OT1", t(9), 120, surgeon="S1", typ=REGIONAL),
             case("C2", "OT2", t(10), 120, surgeon="S2", typ=REGIONAL)]
    assert check_anaesthesia_switch("C1", REGIONAL, sched)         # fine as booked
    res = check_anaesthesia_switch("C1", GENERAL, sched)           # now a conflict
    assert not res and "BR-02" in res.reasons[0]


# ---- BR-03 equipment -----------------------------------------------------
COUNTS = {"C-arm": 1, "Microscope": 2}


def test_equipment_count_respected():
    sched = [case("C1", "OT1", t(9), 60, equip=["C-arm"])]
    assert not check_equipment(case("C2", "OT2", t(9, 30), surgeon="S2", anae="A2", equip=["C-arm"]), sched, COUNTS)
    assert check_equipment(case("C2", "OT2", t(9, 30), surgeon="S2", anae="A2", equip=["Microscope"]), sched, COUNTS)


def test_edge_reprocessing_window_overlaps_next_case_by_5_minutes():
    sched = [case("C1", "OT1", t(9), 60, equip=["C-arm"])]          # ends 10:00, reprocessing to 10:15
    clash = case("C2", "OT2", t(10, 10), surgeon="S2", anae="A2", equip=["C-arm"])
    assert not check_equipment(clash, sched, COUNTS)                # 5-minute overlap -> rejected
    ok = case("C2", "OT2", t(10, 15), surgeon="S2", anae="A2", equip=["C-arm"])
    assert check_equipment(ok, sched, COUNTS)                       # exactly when reprocessing ends


def test_equipment_reprocessing_applies_before_a_later_case_too():
    sched = [case("C1", "OT1", t(10, 10), 60, equip=["C-arm"])]
    new = case("C2", "OT2", t(9), 60, surgeon="S2", anae="A2", equip=["C-arm"])   # ends 10:00 (+15 -> 10:15)
    assert not check_equipment(new, sched, COUNTS)


def test_unknown_equipment_is_reported():
    res = check_equipment(case("C1", "OT1", t(9), equip=["Laser"]), [], COUNTS)
    assert not res and "unknown equipment" in res.reasons[0]


# ---- combined ------------------------------------------------------------
def test_check_resources_collects_all_reasons():
    sched = [case("C1", "OT1", t(9), 120, equip=["C-arm"])]
    res = check_resources(case("C2", "OT2", t(0), 60, equip=["C-arm"]), "OT2", t(10), sched, COUNTS)
    assert not res
    assert {r[:5] for r in res.reasons} == {"BR-01", "BR-02", "BR-03"}
    assert check_resources(case("C2", "OT2", t(0), 60, surgeon="S2", anae="A2"), "OT2", t(10), sched, COUNTS)


# ---- BR-04 block release -------------------------------------------------
OT = Theatre("OT1", "ortho")                  # 08:00-20:00 = 720 min
BLOCK = Block("OT1", D.weekday(), "ORTHO")


def booked(minutes):
    return [case("C1", "OT1", t(8), minutes, spec="ORTHO")]


def test_edge_block_exactly_75_percent_is_not_released():
    assert not is_block_released(BLOCK, OT, booked(540), D)       # 540/720 = 75.0%
    assert is_block_released(BLOCK, OT, booked(539), D)           # just under
    assert not is_block_released(BLOCK, OT, booked(600), D)


def test_block_ignores_other_specialties_and_days():
    other = [case("C1", "OT1", t(8), 720, spec="ENT")]
    assert is_block_released(BLOCK, OT, other, D)
    assert is_block_released(BLOCK, OT, [], D)
