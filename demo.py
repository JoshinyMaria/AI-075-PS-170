"""Runs Member A's modules on the made-up files in sample_data/. Usage: python demo.py"""
from datetime import date, datetime

from ot_engine.loaders import load_resources
from ot_engine.models import Case, GENERAL, LOCAL, REGIONAL
from ot_engine.resources import check_resources, check_anaesthesia_switch
from ot_engine.blocks import is_block_released

D = date(2026, 12, 3)  # a Thursday


def t(h, m=0):
    return datetime(D.year, D.month, D.day, h, m)


res = load_resources("sample_data/theatres.csv", "sample_data/blocks.csv", "sample_data/equipment.csv",
                     "sample_data/surgeons.csv", "sample_data/anaesthetists.csv")
print("Load errors:", res.errors or "none")
print(f"Loaded {len(res.theatres)} theatres, {len(res.blocks)} blocks, "
      f"{len(res.equipment)} equipment types, {len(res.surgeons)} surgeons, "
      f"{len(res.anaesthetists)} anaesthetists\n")

counts = res.equipment_counts
c1 = Case("C1", "S01", "A01", REGIONAL, ("C-arm",), 60, "ORTHO", "OT4", t(9))      # 09:00-10:00
schedule = [c1]


def show(label, case, theatre, start):
    r = check_resources(case, theatre, start, schedule, counts)
    print(f"{label}: {'OK' if r else 'REJECTED'}")
    for reason in r.reasons:
        print("   -", reason)


show("Same surgeon, 09:30 in OT2", Case("C2", "S01", "A02", GENERAL, (), 60), "OT2", t(9, 30))
show("C-arm needed 10:10 (5 min inside reprocessing)", Case("C3", "S02", "A02", GENERAL, ("C-arm",), 60), "OT1", t(10, 10))
show("C-arm needed 10:15 (reprocessing just ended)", Case("C4", "S02", "A02", GENERAL, ("C-arm",), 60), "OT1", t(10, 15))
show("Anaesthetist A01 shared, both regional", Case("C5", "S03", "A01", REGIONAL, (), 60), "OT2", t(9, 30))
show("Anaesthetist A01 shared, new case general", Case("C6", "S03", "A01", GENERAL, (), 60), "OT2", t(9, 30))

schedule.append(Case("C5", "S03", "A01", REGIONAL, (), 60, "ENT", "OT2", t(9, 30)))
sw = check_anaesthesia_switch("C1", GENERAL, schedule)
print(f"\nC1 switches regional -> general while A01 also covers C5: {'OK' if sw else 'CONFLICT'}")
for reason in sw.reasons:
    print("   -", reason)

print("\nBlock release for OT4 (ORTHO, 720 open minutes):")
block = next(b for b in res.blocks if b.theatre_id == "OT4")
theatre = next(x for x in res.theatres if x.theatre_id == "OT4")
for minutes in (539, 540):
    booked = [Case("B", "S01", None, GENERAL, (), minutes, "ORTHO", "OT4", t(8))]
    print(f"  {minutes} booked minutes ({minutes / 7.2:.2f}%): released = {is_block_released(block, theatre, booked, D)}")
