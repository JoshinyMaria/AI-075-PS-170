"""Adapters between C-owned live types and Member B's real scheduler types."""
from __future__ import annotations

from datetime import datetime

from .estimator import apply_estimates
from .models import Case, Theatre
from .overrun import handle_overrun as b_handle_overrun
from .reports import schedule_lines, utilisation_lines
from .scheduler import Scheduler, turnover_minutes as b_turnover_minutes
from .surgery_requests import SurgeryRequest, load_cases as b_load_cases


def is_infectious(case: Case, state=None) -> bool:
    """Prefer live overlay metadata, then tolerate an optional legacy Case attribute."""
    if state is not None:
        info = state.info.get(case.case_id)
        if info is not None and info.infectious is not None:
            return info.infectious
    return bool(getattr(case, "infectious", False))


def turnover_minutes(after_case: Case, theatre: Theatre, state=None) -> int:
    """BR-06: wrap B's canonical precedence, with C's live/infectious fallback."""
    return b_turnover_minutes(theatre, is_infectious(after_case, state))


def estimate(request, history):
    """BR-05: use Member B's real estimator."""
    from .estimator import estimate as b_estimate
    return b_estimate(request, history)


def _overrun_extra(payload: dict) -> int:
    if not isinstance(payload, dict):
        return 0
    for key in ("extra_min", "overrun_min", "minutes", "duration_min"):
        if key in payload:
            try:
                return max(0, int(payload[key]))
            except (TypeError, ValueError):
                return 0
    return 0


def handle_overrun(event, state):
    """BR-08: adapt C LiveState and LiveEvent to B's Scheduler/overrun contract."""
    case = state.cases.get(event.case_id)
    if case is None or not case.is_placed:
        return {"status": "REJECTED", "case_id": event.case_id,
                "displaced_case_ids": []}

    sch = Scheduler.__new__(Scheduler)
    sch.theatres = sorted(state.theatres, key=lambda item: item.theatre_id)
    sch.blocks = list(state.blocks)
    sch.counts = dict(state.equipment_counts)
    sch.anaesthetist_ids = sorted(
        getattr(state, "anaesthetist_ids", [])
        if hasattr(state, "anaesthetist_ids") else []
    )
    sch.requests = {}
    sch.schedule = state.schedule
    sch.overtime = {}
    for current in state.schedule:
        if current.is_placed:
            sch.requests[current.case_id] = SurgeryRequest(
                case_id=current.case_id,
                patient="",
                procedure=getattr(current, "procedure", ""),
                surgeon_id=current.surgeon_id,
                specialty=current.specialty,
                urgency=getattr(current, "urgency", "ELECTIVE"),
                requested_date=event.timestamp.date(),
                anaesthesia=current.anaesthesia,
                asa=getattr(current, "asa", 1),
                equipment=current.equipment,
                paediatric=getattr(current, "paediatric", False),
                diabetic=getattr(current, "diabetic", False),
                infectious=is_infectious(current, state),
                duration_min=current.duration_min,
            )

    displaced_requests = b_handle_overrun(
        sch, event.case_id, _overrun_extra(event.payload)
    )
    state.schedule[:] = sch.schedule

    overtime = []
    for case_id, minutes in sorted(sch.overtime.items()):
        overtime.append((case_id, int(minutes)))
        state.event_log.append(
            f"{event.timestamp.isoformat()} OVERTIME: {case_id} "
            f"{minutes} minutes past close"
        )
    displaced_ids = [request.case_id for request in displaced_requests]
    from .reschedule import reschedule_case
    for case_id in displaced_ids:
        reschedule_case(case_id, state, event.timestamp)
    return {"status": "OVERTIME" if overtime else "OK",
            "case_id": event.case_id,
            "overtime": overtime,
            "displaced_case_ids": displaced_ids}


class BNotIntegratedError(RuntimeError):
    """Raised when the command-line workflow needs a Member B function."""


def _fallback_find_slot(case, theatre_id, first, last, state):
    """Probe C's feasibility-change boundaries; replace when B's slot finder lands."""
    from .placement import can_place, candidate_start_times

    for start in candidate_start_times(theatre_id, first, last, state, case):
        if can_place(case, theatre_id, start, state):
            return start
    return None


find_slot = _fallback_find_slot


def load_cases(command, resources):
    """BR-05: load B request/history files and return estimated C Case objects."""
    history_path = command.get("cases")
    requests_path = command.get("requests")
    if not history_path or not requests_path:
        raise BNotIntegratedError(
            "B load_cases needs both 'cases' history and 'requests' request paths"
        )
    surgeon_ids = {surgeon.surgeon_id for surgeon in resources.surgeons}
    requests, history, errors = b_load_cases(
        history_path,
        requests_path,
        resources.equipment_counts,
        surgeon_ids,
    )
    usable, estimate_errors = apply_estimates(requests, history)
    errors = list(errors) + list(estimate_errors)
    cases = {}
    for request in usable:
        case = request.to_case()
        case.infectious = request.infectious
        case.paediatric = request.paediatric
        case.diabetic = request.diabetic
        case.asa = request.asa
        case.procedure = request.procedure
        case.urgency = request.urgency
        cases[case.case_id] = case
    return cases


def schedule_day(day, cases, resources):
    """BR-06..08: run B's real Scheduler and return placed C Case objects."""
    scheduler = Scheduler(resources)
    requests = []
    for case in cases:
        request = SurgeryRequest(
            case_id=case.case_id,
            patient="",
            procedure=getattr(case, "procedure", ""),
            surgeon_id=case.surgeon_id,
            specialty=case.specialty,
            urgency=getattr(case, "urgency", "ELECTIVE"),
            requested_date=day,
            anaesthesia=case.anaesthesia,
            asa=getattr(case, "asa", 1),
            equipment=case.equipment,
            paediatric=getattr(case, "paediatric", False),
            diabetic=getattr(case, "diabetic", False),
            infectious=is_infectious(case),
            duration_min=case.duration_min,
        )
        requests.append(request)
    scheduler.schedule_day(day, requests)
    return scheduler.schedule


def schedule_report(schedule, day=None, state=None):
    """Wrap B's real schedule-lines formatter when main supplies a day schedule."""
    from .models import Theatre

    if day is None:
        day = min(
            (case.start.date() for case in schedule if case.is_placed),
            default=datetime.now().date(),
        )
    sch = Scheduler.__new__(Scheduler)
    sch.schedule = list(schedule)
    theatre_ids = {case.theatre_id for case in schedule if case.theatre_id}
    sch.theatres = sorted(
        (theatre for theatre in (state.theatres if state is not None else [])
         if theatre.theatre_id in theatre_ids),
        key=lambda theatre: theatre.theatre_id,
    )
    if not sch.theatres:
        sch.theatres = sorted(
            (Theatre(theatre_id, "general") for theatre_id in theatre_ids),
            key=lambda theatre: theatre.theatre_id,
        )
    sch.requests = {}
    return "\n".join(schedule_lines(sch, day))


def utilisation_report(schedule, day=None, state=None):
    """Wrap B's real utilisation-lines formatter."""
    if day is None:
        day = min(
            (case.start.date() for case in schedule if case.is_placed),
            default=datetime.now().date(),
        )
    theatre_ids = {case.theatre_id for case in schedule if case.theatre_id}
    sch = Scheduler.__new__(Scheduler)
    sch.schedule = list(schedule)
    from .models import Theatre
    if state is not None:
        sch.theatres = sorted(
            (theatre for theatre in state.theatres if theatre.theatre_id in theatre_ids),
            key=lambda theatre: theatre.theatre_id,
        )
    else:
        sch.theatres = sorted(
            (Theatre(theatre_id, "general") for theatre_id in theatre_ids),
            key=lambda theatre: theatre.theatre_id,
        )
    return "\n".join(utilisation_lines(sch, day))
