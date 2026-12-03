"""CASE_OVERRUN handling (Member B). Live overruns are allowed and logged as OVERTIME."""
from __future__ import annotations
from dataclasses import replace
from datetime import timedelta

from .resources import check_resources
from .scheduler import OVERTIME_LIMIT_MIN


def handle_overrun(sch, case_id, extra_min):
    """Extend a running case by extra_min minutes and push later cases in the same theatre.
    A later case that would end more than 30 min after close, or that no longer passes
    check_resources at its new time, is removed from the plan and returned (as requests)
    so Member C can reschedule it. Returns the list of displaced requests."""
    case = next((c for c in sch.schedule if c.case_id == case_id), None)
    if case is None:
        raise ValueError(f"case {case_id} is not scheduled")
    theatre = sch.theatre(case.theatre_id)
    day = case.start.date()
    limit = sch.at(day, theatre.close_min) + timedelta(minutes=OVERTIME_LIMIT_MIN)
    case.duration_min += extra_min

    later = [c for c in sch.cases_in(theatre.theatre_id, day) if c.start > case.start]
    prev, displaced = case, []
    for c in later:
        earliest = prev.end + sch.turnover_after(prev, theatre)
        if c.start < earliest:
            new_end = earliest + timedelta(minutes=c.duration_min)
            moved_ok = new_end <= limit and bool(
                check_resources(replace(c), c.theatre_id, earliest, sch.schedule, sch.counts))
            if not moved_ok:
                displaced.append(c)
                continue
            c.start = earliest
        prev = c

    for c in displaced:
        sch.remove(c.case_id)

    close = sch.at(day, theatre.close_min)
    for c in sch.cases_in(theatre.theatre_id, day):
        if c.end > close:
            sch.overtime[c.case_id] = int((c.end - close).total_seconds() // 60)
    return [sch.requests[c.case_id] for c in displaced]
