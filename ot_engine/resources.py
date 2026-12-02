"""Resource checks (BR-01 surgeon, BR-02 anaesthetist, BR-03 equipment) and check_resources().

Every check returns a CheckResult(ok, reasons) so a failure says WHY (useful for the decision log
and the viva). `schedule` is the list of already-placed Case objects, across all theatres.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Iterable

from .intervals import overlaps, max_concurrency, clip
from .models import Case, LIGHT_ANAESTHESIA, GENERAL

REPROCESSING_MIN = 15          # BR-03: equipment is blocked 15 min after each use
MAX_THEATRES_PER_ANAESTHETIST = 2


@dataclass
class CheckResult:
    ok: bool = True
    reasons: list = field(default_factory=list)

    def __bool__(self):
        return self.ok

    def merge(self, other: "CheckResult") -> "CheckResult":
        return CheckResult(self.ok and other.ok, self.reasons + other.reasons)


def _others(case: Case, schedule: Iterable[Case]):
    """Placed cases other than `case` itself."""
    return [c for c in schedule if c.is_placed and c.case_id != case.case_id]


def _fmt(t: datetime) -> str:
    return t.strftime("%H:%M")


# ---- BR-01 ---------------------------------------------------------------
def check_surgeon(case: Case, schedule: Iterable[Case]) -> CheckResult:
    """A surgeon cannot be in two theatres at once."""
    bad = [c for c in _others(case, schedule)
           if c.surgeon_id == case.surgeon_id
           and overlaps(case.start, case.end, c.start, c.end)]
    if not bad:
        return CheckResult()
    return CheckResult(False, [
        f"BR-01 surgeon {case.surgeon_id} busy with {c.case_id} in {c.theatre_id} "
        f"{_fmt(c.start)}-{_fmt(c.end)}" for c in bad])


# ---- BR-02 ---------------------------------------------------------------
def check_anaesthetist(case: Case, schedule: Iterable[Case]) -> CheckResult:
    """One anaesthetist may supervise up to 2 theatres at once, only if every overlapping
    case is under local or regional anaesthesia. Otherwise only 1."""
    if not case.anaesthetist_id:
        return CheckResult()
    sharing = [c for c in _others(case, schedule)
               if c.anaesthetist_id == case.anaesthetist_id
               and overlaps(case.start, case.end, c.start, c.end)]
    if not sharing:
        return CheckResult()
    reasons = []
    for c in sharing:
        if case.anaesthesia not in LIGHT_ANAESTHESIA or c.anaesthesia not in LIGHT_ANAESTHESIA:
            reasons.append(
                f"BR-02 anaesthetist {case.anaesthetist_id} already on {c.case_id} in {c.theatre_id} "
                f"{_fmt(c.start)}-{_fmt(c.end)}; sharing needs local/regional for both "
                f"({case.case_id}={case.anaesthesia}, {c.case_id}={c.anaesthesia})")
    window = [clip(c.start, c.end, case.start, case.end) for c in sharing] + [(case.start, case.end)]
    if max_concurrency(window) > MAX_THEATRES_PER_ANAESTHETIST:
        reasons.append(f"BR-02 anaesthetist {case.anaesthetist_id} would cover more than "
                       f"{MAX_THEATRES_PER_ANAESTHETIST} theatres at once")
    return CheckResult(not reasons, reasons)


def check_anaesthesia_switch(case_id: str, new_type: str, schedule: Iterable[Case]) -> CheckResult:
    """Edge case: a case switches (e.g. regional -> general) while its anaesthetist is also covering
    another theatre. Re-checks the case with the new anaesthesia type."""
    schedule = list(schedule)
    target = next((c for c in schedule if c.case_id == case_id), None)
    if target is None or not target.is_placed:
        return CheckResult(False, [f"case {case_id} is not scheduled"])
    return check_anaesthetist(replace(target, anaesthesia=new_type), schedule)


# ---- BR-03 ---------------------------------------------------------------
def _with_reprocessing(case: Case):
    return case.start, case.end + timedelta(minutes=REPROCESSING_MIN)


def check_equipment(case: Case, schedule: Iterable[Case], equipment_counts: dict) -> CheckResult:
    """Overlapping cases may not use more of an item than its count. Each use also blocks the
    item for REPROCESSING_MIN minutes after the case ends."""
    ns, ne = _with_reprocessing(case)
    reasons = []
    others = _others(case, schedule)
    for item in case.equipment:
        if item not in equipment_counts:
            reasons.append(f"BR-03 unknown equipment '{item}' for {case.case_id}")
            continue
        cap = equipment_counts[item]
        users = []
        for c in others:
            if item in c.equipment:
                s, e = _with_reprocessing(c)
                if overlaps(ns, ne, s, e):
                    users.append(c)
        windows = [clip(*_with_reprocessing(c), ns, ne) for c in users] + [(ns, ne)]
        if max_concurrency(windows) > cap:
            who = ", ".join(f"{c.case_id} ({c.theatre_id} {_fmt(c.start)}-{_fmt(c.end)}+{REPROCESSING_MIN}m)"
                            for c in users)
            reasons.append(f"BR-03 {item} count {cap} exceeded; in use by {who}")
    return CheckResult(not reasons, reasons)


# ---- combined ------------------------------------------------------------
def check_resources(case: Case, theatre_id: str, start: datetime, schedule: Iterable[Case],
                    equipment_counts: dict) -> CheckResult:
    """Can `case` run in `theatre_id` starting at `start`? Checks surgeon, anaesthetist, equipment.
    (Theatre double-booking, turnover and overtime are the day scheduler's job.)"""
    trial = replace(case, theatre_id=theatre_id, start=start)
    schedule = list(schedule)
    return (check_surgeon(trial, schedule)
            .merge(check_anaesthetist(trial, schedule))
            .merge(check_equipment(trial, schedule, equipment_counts)))
