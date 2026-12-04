"""Day scheduler: BR-06 turnover, BR-07 sequencing, BR-08 overtime, slot allocation (Member B).

Uses Member A's check_resources (BR-01..03) and is_block_released (BR-04).
Theatre double-booking, turnover and overtime are checked here, as agreed.
"""
from __future__ import annotations
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import NamedTuple, Optional

from .blocks import is_block_released
from .intervals import overlaps
from .resources import check_resources

OVERTIME_LIMIT_MIN = 30      # BR-08
STEP_MIN = 15                # start times are tried every 15 minutes
EMERGENCY_BLOCK = "EMERGENCY"  # reserved theatre: never used for electives


class Slot(NamedTuple):
    day: date
    theatre_id: str
    start: datetime
    anaesthetist_id: Optional[str]


def sequence(requests):
    """BR-07. Infectious last. Otherwise paediatric, then diabetic, then ASA ascending, then
    longest first. Case id is the final tie-break so the output is always the same."""
    return sorted(requests, key=lambda r: (r.infectious, not r.paediatric, not r.diabetic,
                                           r.asa, -r.duration_min, r.case_id))


def turnover_minutes(theatre, previous_infectious: bool) -> int:
    """BR-06. 30 normally, 45 after an infectious case, 60 in a cardiac theatre."""
    mins = 30
    if previous_infectious:
        mins = 45
    if theatre.type == "cardiac":
        mins = max(mins, 60)
    return mins


class Scheduler:
    def __init__(self, resources):
        """resources = the object returned by Member A's load_resources()."""
        self.theatres = sorted(resources.theatres, key=lambda t: t.theatre_id)
        self.blocks = list(resources.blocks)
        self.counts = resources.equipment_counts
        self.anaesthetist_ids = sorted(a.anaesthetist_id for a in resources.anaesthetists)
        self.requests = {}      # case_id -> SurgeryRequest
        self.schedule = []      # placed Cases, all days
        self.overtime = {}      # case_id -> minutes past close (live overruns)

    # ---- small helpers -------------------------------------------------
    def theatre(self, theatre_id):
        return next(t for t in self.theatres if t.theatre_id == theatre_id)

    def register(self, requests):
        for r in requests:
            self.requests[r.case_id] = r

    def block_for(self, theatre_id, day):
        return next((b for b in self.blocks
                     if b.theatre_id == theatre_id and b.weekday == day.weekday()), None)

    @staticmethod
    def at(day, minute):
        return datetime.combine(day, time()) + timedelta(minutes=minute)

    def turnover_after(self, case, theatre):
        req = self.requests.get(case.case_id)
        return timedelta(minutes=turnover_minutes(theatre, bool(req and req.infectious)))

    def cases_in(self, theatre_id, day):
        return sorted((c for c in self.schedule
                       if c.theatre_id == theatre_id and c.start.date() == day),
                      key=lambda c: c.start)

    # ---- placement rules -----------------------------------------------
    def _free_in_theatre(self, request, theatre, start):
        """No double-booking. Turnover counts as occupied time on both sides (BR-06),
        and the case may not end more than 30 minutes after close (BR-08)."""
        day = start.date()
        end = start + timedelta(minutes=request.duration_min)
        if end > self.at(day, theatre.close_min) + timedelta(minutes=OVERTIME_LIMIT_MIN):
            return False
        my_turn = timedelta(minutes=turnover_minutes(theatre, request.infectious))
        for c in self.cases_in(theatre.theatre_id, day):
            if c.case_id == request.case_id:
                continue
            if overlaps(start, end + my_turn, c.start, c.end + self.turnover_after(c, theatre)):
                return False
        return True

    def _eligible(self, request, theatre, day, released):
        block = self.block_for(theatre.theatre_id, day)
        if block is None:
            return True
        if block.specialty == EMERGENCY_BLOCK:
            return False
        return block.specialty == request.specialty or theatre.theatre_id in released

    def _best_slot(self, request, day, released):
        base = request.to_case()
        best = None
        for t in self.theatres:
            if not self._eligible(request, t, day, released):
                continue
            limit = self.at(day, t.close_min) + timedelta(minutes=OVERTIME_LIMIT_MIN)
            length = timedelta(minutes=request.duration_min)
            s = self.at(day, t.open_min)
            while s + length <= limit:
                if best and (s, t.theatre_id) >= (best.start, best.theatre_id):
                    break                      # cannot beat the slot already found
                if self._free_in_theatre(request, t, s):
                    for a in (self.anaesthetist_ids or [None]):
                        trial = replace(base, anaesthetist_id=a)
                        if check_resources(trial, t.theatre_id, s, self.schedule, self.counts):
                            best = Slot(day, t.theatre_id, s, a)
                            break
                    if best and best.theatre_id == t.theatre_id and best.start == s:
                        break
                s += timedelta(minutes=STEP_MIN)
        return best

    # ---- public API ----------------------------------------------------
    def find_slot(self, request, days, allow_released=False):
        """Earliest feasible slot over `days` in the request's own specialty block (BR-12).
        Returns a Slot or None. Does not place the case."""
        for day in days:
            released = self.released_blocks(day) if allow_released else set()
            slot = self._best_slot(request, day, released)
            if slot:
                return slot
        return None

    def commit(self, request, slot):
        case = request.to_case(slot.theatre_id, slot.start, slot.anaesthetist_id)
        self.requests[request.case_id] = request
        self.schedule.append(case)
        return case

    def remove(self, case_id):
        self.schedule = [c for c in self.schedule if c.case_id != case_id]

    def released_blocks(self, day):
        """Theatre ids whose block is released under BR-04, using the cases placed on `day`."""
        day_cases = [c for c in self.schedule if c.start.date() == day]
        out = set()
        for t in self.theatres:
            block = self.block_for(t.theatre_id, day)
            if block and block.specialty != EMERGENCY_BLOCK \
                    and is_block_released(block, t, day_cases, day):
                out.add(t.theatre_id)
        return out

    def schedule_day(self, day, requests):
        """Pass 1: every case into its own specialty block, in BR-07 order.
        Pass 2: leftover cases into blocks that BR-04 releases. Returns unscheduled requests."""
        self.register(requests)
        leftover = []
        for r in sequence(requests):
            slot = self._best_slot(r, day, set())
            if slot:
                self.commit(r, slot)
            else:
                leftover.append(r)
        released = self.released_blocks(day)
        unscheduled = []
        for r in leftover:
            slot = self._best_slot(r, day, released)
            if slot:
                self.commit(r, slot)
            else:
                unscheduled.append(r)
        return unscheduled
