# Design Document: Member C — Live events

**Project:** PS-170 Hospital Operation-Theatre Scheduling Engine  
**Member C:** Jewin Jinson (2462084)  
**Language:** Python 3.10+

## Responsibility and rule mapping

| Module | Main functions | Rule / responsibility |
|---|---|---|
| `live_models.py` | `LiveEvent`, `LiveCaseInfo`, `BumpRecord`, `LiveState` | Sidecar live state; leaves shared `Case` unchanged. |
| `event_loader.py` | `validate_event`, `sort_events`, `load_events` | Validate the assumed CSV schema, report file/line errors, and order by timestamp then file sequence. |
| `placement.py` | `can_place`, `place_case` | Single placement gate for resources, theatre conflicts, turnover, opening and overtime. |
| `b_adapter.py` | `turnover_minutes`, `is_infectious`, `handle_overrun`, `find_slot`, `load_cases`, `schedule_day` | Replaceable B-owned fallbacks while B's scheduler code is absent. |
| `bump.py` | `is_premedicated`, `is_bumpable`, `candidate_bumps`, `select_bump`, `apply_bump` | BR-10 latest feasible bump selection and BR-11 protection. |
| `emergency.py` | `compute_deadline`, `find_free_slot`, `insert_emergency`, `handle_no_slot`, `handle_emergency_add` | BR-10 free/emergency theatre first, then eligible elective bump; 60-minute deadline. |
| `reschedule.py` | `reschedule_case` | BR-12 earliest slot in the next two dates in the same specialty block; otherwise `UNSCHEDULED`. |
| `cancel.py` | `handle_cancel` | Reject unknown/begun cases, remove a future slot, and log the decision. |
| `surgeon_unavailable.py` | `affected_cases`, `handle_surgeon_unavailable` | Move affected future bookings through BR-12 in start/case-id order, without bump metadata. |
| `urgent.py` | `can_displace`, `schedule_urgent` | BR-13 24-hour horizon; elective displacement is limited to tomorrow's plan. |
| `bump_report.py` | `format_bump_report`, `write_bump_report` | Stable, provisional CSV bump report. |
| `dispatcher.py` | `handle_event`, `run_all_events` | Route live event types; log and skip invalid/unknown events; delegate overrun to B. |

## Shared-case policy and placement gate

Member C does not edit `models.py`. Priority, live status, bump history and
the last scheduled start live in `LiveCaseInfo`, keyed by `case_id`.
`LiveState.cases` retains the canonical `Case` objects, and a removed case is
represented by its queued id or its terminal `unscheduled` entry until
rescheduled. A queued case has status `UNSCHEDULED` while its id remains in
`reschedule_queue`; this avoids adding a new public status value.

All insertions use:

```python
def can_place(case: Case, theatre_id: str, start: datetime, state) -> bool:
def place_case(case: Case, theatre_id: str, start: datetime, state) -> bool:
```

`can_place` calls A's `check_resources`, then checks same-theatre
half-open-interval clashes, opening time, turnover and the 30-minute overtime
limit. Turnover is 60 minutes in cardiac theatres, 45 after an infectious
case, and 30 otherwise. The B adapter first reads `LiveCaseInfo.infectious` when explicitly set, then
falls back to an optional `case.infectious` flag because the shared `Case`
does not define one.
`place_case` mutates the schedule only after this gate passes. Bump candidate
probes remove the candidate from a shallow schedule copy before probing; the
live schedule remains unchanged until the selected bump is applied.

## BR-10 / BR-11 emergency and bump flow

1. Compute the inclusive deadline as event time plus `EMERGENCY_WINDOW_MIN`.
2. Try the designated emergency theatre first, then other theatres in stable
   theatre-id order. Search feasible starts and route each check through
   `can_place`.
3. If no free slot exists, rank not-yet-begun, unprotected electives by latest
   scheduled start, then lowest `case_id`. A candidate is retained only if
   removing it in a copy allows the emergency into that candidate's theatre
   within the deadline.
4. `is_premedicated` uses the named `PREMEDICATION_WINDOW_MIN` constant and
   treats the exact 60-minute boundary as protected. A case already begun,
   bumped before, or premedicated is skipped.
5. Apply only the chosen bump; insert the emergency via the placement gate,
   then queue the affected case for BR-12. If no eligible bump works, the
   emergency is explicitly marked `UNSCHEDULED` and logged.

## BR-12 queue and BR-13 urgent flow

Rescheduling examines calendar dates `event_date + 1` and `event_date + 2`,
blocks matching the case specialty and weekday, and candidate starts from
opening time and the end/turnover of existing bookings. It attempts earliest
starts first. `is_block_released` is consulted; a released block is available
to other specialties, but does not revoke the block owner's right to its own
specialty block. No feasible slot leaves the case `UNSCHEDULED`.

The reschedule queue keeps the active case present while a slot search runs.
Nested events can enqueue more cases, but cannot select the active case as a
scheduled bump candidate. The queue drains once, in insertion order, and every
case finishes in a slot or the terminal unscheduled list. This prevents a
second emergency during rescheduling from duplicating a bump or losing a case.

Urgent cases use a 24-hour inclusive horizon. A free slot is attempted first.
If displacement is necessary, only scheduled electives dated exactly one
calendar day after the event date are considered; current-day electives are
never eligible.

## Event and report assumptions

`event_loader.COLUMNS` currently assumes
`timestamp,type,case_id,surgeon_id,payload`. Timestamps use naive ISO
date-times in the same local time basis as the schedule. The official sample
schema has not been supplied. Invalid records produce one `file line N: reason`
error and do not enter dispatch.

`SURGEON_UNAVAILABLE` accepts an optional naive `start`/`end` interval or
`date` in the payload. JSON objects and semicolon-separated `key=value` text
are accepted provisionally. Without a window, the event time through the end
of the two following calendar dates is stored in `LiveState`, and the
assumption is logged. The single placement gate rejects any placement that
overlaps the stored interval. An emergency addition is routed to urgent
scheduling when its payload field `priority` is `URGENT` or its live-case
priority is already `URGENT`.

No expected bump report is in the repository. The provisional CSV header and
column order are isolated in `BUMP_REPORT_COLUMNS`; the report sorts by event
time, emergency id and bumped-case id. Confirm this format when the official
output file arrives.

Equal event timestamps retain the event-file sequence (`seq`). Final
collections and logs are normalized before return for stable output. When
events at the same timestamp are independent, input-order shuffling yields
identical final state; conflicting same-time events remain governed by file
order.

## B integration points and current limitations

- Replace `b_adapter.py`'s single alias line
  `handle_overrun = _fallback_handle_overrun` with the import of Member B's
  real `handle_overrun(event)` once its module is confirmed.
- Replace `b_adapter.py`'s single alias line
  `turnover_minutes = _fallback_turnover_minutes` with the import of B's final
  turnover function once its signature is supplied. The `is_infectious`
  fallback also needs B's infectious-case metadata interface. While no explicit
  live flag is set, it tolerates an optional `case.infectious` attribute.
- `find_slot(case, theatre_id, first, last, state)` is a temporary wrapper over
  C's candidate-boundary search. Replace the adapter alias when B confirms an
  equivalent function or wrap the confirmed API there; all C callers continue
  importing from `b_adapter`.
- `load_cases` and `schedule_day` fallbacks raise a clear
  `BNotIntegratedError`. `main.py` can use a B module named by `b_module`; it
  expects `load_cases(command, resources)` and
  `schedule_day(day, cases, resources)` until B provides confirmed contracts.
- `CASE_OVERRUN` is not implemented here; dispatcher delegates only.
- Event column names, official report layout, emergency-theatre identifier,
  timestamp timezone convention, infectious metadata interface, and exact
  B API contracts need confirmation.
