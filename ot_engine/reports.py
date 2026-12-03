"""Schedule and utilisation reports, BR-09 (Member B).
The line format is a placeholder: match it to the official expected files in Week 2."""
from __future__ import annotations
from datetime import timedelta

UNDER_PCT, OVER_PCT = 70, 95


def schedule_lines(sch, day):
    lines = []
    for t in sch.theatres:
        lines.append(f"Theatre {t.theatre_id} {day.isoformat()}")
        for c in sch.cases_in(t.theatre_id, day):
            equip = ",".join(c.equipment) or "-"
            lines.append(f"  {c.start:%H:%M}-{c.end:%H:%M} {c.case_id} {c.surgeon_id} "
                         f"{c.anaesthetist_id or '-'} {equip}")
    return lines


def case_minutes_in_hours(sch, theatre, day):
    """Case minutes inside opening hours. Turnover is excluded."""
    lo, hi = sch.at(day, theatre.open_min), sch.at(day, theatre.close_min)
    total = timedelta()
    for c in sch.cases_in(theatre.theatre_id, day):
        s, e = max(c.start, lo), min(c.end, hi)
        if e > s:
            total += e - s
    return int(total.total_seconds() // 60)


def utilisation(sch, day):
    """[(theatre_id, percent, flag)] where flag is UNDER-UTILISED, OVER-UTILISED or ''."""
    rows = []
    for t in sch.theatres:
        used, opening = case_minutes_in_hours(sch, t, day), t.open_minutes
        flag = ""
        if used * 100 < UNDER_PCT * opening:
            flag = "UNDER-UTILISED"
        elif used * 100 > OVER_PCT * opening:
            flag = "OVER-UTILISED"
        rows.append((t.theatre_id, round(100 * used / opening, 1), flag))
    return rows


def utilisation_lines(sch, day):
    return [f"{tid} {pct}% {flag}".rstrip() for tid, pct, flag in utilisation(sch, day)]


def print_schedule(sch, day):
    print("\n".join(schedule_lines(sch, day)))


def print_utilisation(sch, day):
    print("\n".join(utilisation_lines(sch, day)))
