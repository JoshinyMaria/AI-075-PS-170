"""Runs Member B's modules on the made-up files in sample_data/. Usage: python demo_b.py"""
from datetime import date

from ot_engine.loaders import load_resources
from ot_engine.surgery_requests import load_cases
from ot_engine.estimator import apply_estimates
from ot_engine.scheduler import Scheduler
from ot_engine.overrun import handle_overrun
from ot_engine.reports import print_schedule, print_utilisation

DAY = date(2026, 12, 3)   # a Thursday, matching the blocks in sample_data/blocks.csv

res = load_resources("sample_data/theatres.csv", "sample_data/blocks.csv", "sample_data/equipment.csv",
                     "sample_data/surgeons.csv", "sample_data/anaesthetists.csv")
requests, history, errors = load_cases("sample_data/history.csv", "sample_data/requests.csv",
                                       res.equipment_counts, {s.surgeon_id for s in res.surgeons})
requests, est_errors = apply_estimates(requests, history)
print("Load errors:", (res.errors + errors + est_errors) or "none")
for r in requests:
    print(f"  {r.case_id} {r.procedure:7s} ASA{r.asa} estimated {r.duration_min} min")

sch = Scheduler(res)
unscheduled = sch.schedule_day(DAY, requests)
print("\nUnscheduled:", [r.case_id for r in unscheduled] or "none")
print()
print_schedule(sch, DAY)
print("\nUtilisation")
print_utilisation(sch, DAY)

print("\nCASE_OVERRUN: R01 runs 45 minutes over")
displaced = handle_overrun(sch, "R01", 45)
print("Displaced for rescheduling:", [r.case_id for r in displaced] or "none")
print("Overtime log:", sch.overtime or "none")
