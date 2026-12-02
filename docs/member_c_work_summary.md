# Member C implementation summary — Live events

**Project:** PS-170 Hospital Operation-Theatre Scheduling Engine  
**Repository:** `AI-075-PS-170`  
**Owner:** Jewin Jinson (2462084)  
**Implementation date:** 2026-12-02  
**Scope:** BR-10 through BR-13, event loading/dispatch, live bump reporting

## 1. Executive summary

Member C's live-event layer has been implemented without changing the shared
`Case` class or any of Member A's resource-layer files. It adds a C-owned
sidecar model for live status, priorities and bump history; validates and
orders event CSV records; routes supported events; and funnels live placement
through one gate that combines Member A's resource checks with theatre
occupancy, turnover and overtime.

The emergency workflow tries an emergency theatre first, then other theatres
in a stable order. When there is no feasible free slot before the inclusive
60-minute deadline, it selects a feasible, not-yet-begun elective with the
latest scheduled start, using lowest `case_id` as the tie-break. Cases that
were bumped before or are inside the configured premedication window are
protected. Bumped and otherwise affected cases are queued for a search of
the next two calendar days; cases without a feasible slot become
`UNSCHEDULED`.

The urgent workflow searches for a free slot within 24 hours and may displace
only an elective in the next day's plan. Cancellation and surgeon unavailability
are handled separately; surgeon unavailability does not count as a bump.
`CASE_OVERRUN` is routed to a replaceable Member B adapter and is not
implemented in Member C.

**Validation at initial implementation:** `python -m pytest -q` — **43 passed,
1 warning** (16 existing A tests and 27 new C tests). Follow-up verification
and the latest test totals are recorded in Section 10.

## 2. Scope boundaries and shared-code integration

### Member C owns

- Event CSV validation, sorting and dispatch for `EMERGENCY_ADD`, `CANCEL`,
  `SURGEON_UNAVAILABLE`, and delegation of `CASE_OVERRUN`.
- C-specific live state, including priority, scheduled/begun/cancelled status,
  bump protection, queue membership and bump records.
- Live candidate-time search and a single placement gate.
- Emergency and urgent insertion, bump selection, cancellation, rescheduling,
  surgeon-unavailable handling and bump report formatting.
- Tests and Member C documentation.

### Files intentionally left unchanged

Member A's files were not edited: `models.py`, `intervals.py`, `resources.py`,
`blocks.py`, and `loaders.py`. In particular:

- `Case` remains the shared surgery object; live metadata is stored in
  `LiveCaseInfo`, indexed by `case_id`.
- A's half-open interval helper `overlaps` and `check_resources` are reused.
- The live placement gate handles the constraints that A's `check_resources`
  explicitly does not handle: theatre conflicts, turnover and overtime.
- No B-owned file was edited. At implementation time, B's scheduler APIs were
  absent, so B-specific hooks remain isolated in `b_adapter.py`.

The initial repository had no C implementation, no B scheduler modules, no
official live-event input, no Day 1/Day 2 expected outputs, and no expected
bump report. The initial `python -m pytest -q` could not run because pytest was
not installed. The dependency already declared in `requirements.txt` was
installed, after which the complete suite ran successfully.

## 3. Source modules and responsibilities

| File | Main contents | Responsibility |
|---|---|---|
| `ot_engine/live_models.py` | `LiveEvent`, `LiveCaseInfo`, `BumpRecord`, `LiveState` | Live-event and overlay state without modifying shared models. |
| `ot_engine/event_loader.py` | `COLUMNS`, `validate_event`, `sort_events`, `load_events` | Assumed event CSV schema, validation errors and stable event ordering. |
| `ot_engine/placement.py` | `can_place`, `candidate_start_times`, `place_case` | Single placement gate and deterministic feasibility-change boundaries. |
| `ot_engine/b_adapter.py` | `turnover_minutes`, `is_infectious`, `handle_overrun`, `find_slot`, `load_cases`, `schedule_day` | Temporary, replaceable B integration points and clear missing-B stubs. |
| `ot_engine/bump.py` | `is_premedicated`, `is_bumpable`, `candidate_bumps`, `select_bump`, `apply_bump` | BR-10 candidate ordering and BR-11 protection. |
| `ot_engine/emergency.py` | `compute_deadline`, `find_free_slot`, `insert_emergency`, `handle_no_slot`, `handle_emergency_add` | Emergency search/insertion, bump trigger and fallback. |
| `ot_engine/reschedule.py` | `reschedule_case` | BR-12 queue drain, future block/date search and terminal state. |
| `ot_engine/cancel.py` | `handle_cancel` | Reject or process a cancellation and update logs/state. |
| `ot_engine/surgeon_unavailable.py` | `affected_cases`, `handle_surgeon_unavailable` | Stable affected-case order and BR-12 rescheduling without bump status. |
| `ot_engine/urgent.py` | `can_displace`, `schedule_urgent` | BR-13 24-hour schedule and next-day-only elective displacement. |
| `ot_engine/bump_report.py` | `BUMP_REPORT_COLUMNS`, `format_bump_report`, `write_bump_report` | Stable, provisional CSV bump report. |
| `ot_engine/dispatcher.py` | `handle_event`, `run_all_events` | Event routing, error logging, sorted processing and output normalization. |

### State model

`LiveState` carries the placed `schedule`, canonical `cases` keyed by id,
`info` overlay, `bump_log`, `unscheduled` IDs, `event_log`, current time,
resource configuration, emergency theatre configuration, cutoff booking
snapshots, and the reschedule queue.

The shared `Case` is not expanded with mutable live fields. `LiveCaseInfo`
stores:

- Priority: `ELECTIVE`, `URGENT`, or `EMERGENCY`.
- Status: `SCHEDULED`, `BEGUN`, `CANCELLED`, or `UNSCHEDULED`.
- `bumped_once`, to prohibit repeat displacement.
- `scheduled_start`, retained separately when the case is removed from the
  schedule so premedication and bump reports can still use the old start.

A case being actively processed remains at the reschedule queue head. Its
status remains `UNSCHEDULED` until a feasible placement is committed; queue
membership denotes pending work. It cannot be selected as a scheduled bump
candidate while out of the schedule.

## 4. Placement gate and candidate search

All actual insertions use `place_case`, which first calls `can_place`. The
gate:

1. Verifies that the theatre exists and the proposed case has a positive
   duration.
2. Rejects starts before theatre opening.
3. Rejects a case ending more than 30 minutes after theatre close.
4. Calls A's `check_resources(case, theatre_id, start, schedule,
   equipment_counts)` for surgeon, anaesthetist and equipment constraints.
5. Uses A's `overlaps` helper (half-open intervals) to reject same-theatre
   overlap.
6. Enforces turnover through the adapter: 60 minutes for cardiac theatres,
   otherwise 45 after an infectious case, otherwise 30 minutes.

Candidate starts are not generated from a guessed fixed interval. They include
the earliest requested time, theatre opening times, scheduled case ends,
equipment reprocessing release boundaries and same-theatre turnover
boundaries. Each candidate is still accepted only by `can_place`; candidate
generation never bypasses the gate.

For a bump probe, C shallow-copies the state and creates a schedule list with
the proposed elective removed. It probes the emergency against that copy. The
live schedule changes only after candidate selection.

## 5. Business-rule behavior

### BR-10 — emergency addition and bump

- `compute_deadline(event_time)` adds `EMERGENCY_WINDOW_MIN` (60) minutes.
- Equality at the deadline is accepted.
- A free slot is sought before displacement. The configured emergency theatre
  has priority; all other theatres are ordered by theatre ID.
- If no free slot exists, `select_bump` searches feasible future elective
  cases in the proposed theatre(s), using the placement gate on the
  candidate-removed schedule.
- The bumped elective is moved to the reschedule queue after emergency
  placement succeeds.
- If no free slot or safe bump can meet the deadline, the emergency is recorded
  as `UNSCHEDULED` and an event log entry is written.

### BR-11 — bump and premedication protection

- Only scheduled electives that have not begun and have not already been
  bumped are candidates.
- A case is premedicated if its scheduled start is from zero through
  `PREMEDICATION_WINDOW_MIN` minutes in the future, inclusive.
- Thus 59 minutes and exactly 60 minutes before start are both protected.
- `PREMEDICATION_WINDOW_MIN` is the single change point for the boundary.
- A case explicitly marked `BEGUN` or whose start is at/before the event time
  cannot be cancelled or bumped.
- Latest scheduled start wins; same-time ties use the lexicographically
  lowest case ID.
- Candidates that fail the feasibility/resource check are skipped; selection
  can continue to the next eligible candidate.

### BR-12 — rescheduling

- Search the two full calendar dates after the event date: `event_date + 1`
  then `event_date + 2`.
- Only blocks matching the case specialty are selected; the block weekday is
  matched to the candidate date.
- Candidate starts are tried earliest first, and all placements go through
  `place_case` / `can_place`.
- `is_block_released` is consulted using the provided cutoff snapshot, with
  the current schedule as a fallback if no snapshot is supplied.
- A released block is treated as open to other specialties; this implementation
  does not take the block owner's own specialty access away.
- No feasible slot results in explicit `UNSCHEDULED` status and list
  membership.
- A pending queue prevents nested emergency processing from bumping an
  in-flight unscheduled case a second time or losing it.

### BR-13 — urgent cases

- Search for a free placement through the inclusive 24-hour horizon first.
- If displacement is necessary, only an elective scheduled on the next
  calendar date can be displaced.
- Current-day electives are never candidates for an urgent bump.
- If there is no free slot or permissible next-day displacement, mark urgent
  work `UNSCHEDULED` and log the no-slot outcome.

### Other live events

- `CANCEL` rejects unknown or begun cases. An accepted future cancellation
  removes the slot, clears placement fields, sets `CANCELLED`, removes pending
  queue/list entries and logs acceptance.
- `SURGEON_UNAVAILABLE` selects future bookings for that surgeon in
  `(start, case_id)` order, removes them from their current bookings and sends
  them through the BR-12 queue. It does not set `bumped_once` or create a bump
  record.
- `CASE_OVERRUN` is only delegated to Member B's adapter; C does not process
  overtime overruns.
- Unknown event types and malformed event objects are logged and skipped.
  Supported event handlers catch only expected input/state errors; they do not
  silently convert arbitrary exceptions to success.

## 6. Event-file and report formats

### Provisional event input

`event_loader.COLUMNS` currently assumes:

```text
timestamp,type,case_id,surgeon_id,payload
```

Required IDs vary by event type. Timestamps are naive ISO date-times in the
same local time basis as the schedule; offset-aware timestamps are rejected
until the team agrees a timezone convention. Payload is retained as raw text.
The loader returns valid events and errors separately. Each bad row has one
file/line/reason message, including unknown event type, missing field, bad
timestamp, unknown case, unknown surgeon and duplicate event. Duplicate event
identity currently uses timestamp, type, IDs and payload.

Events are sorted by `(timestamp, seq)` so equal timestamps retain file order.
The event-file schema is an assumption because no official event input is in
the repository.

### Provisional bump output

No expected bump report file exists. `BUMP_REPORT_COLUMNS` isolates the
unverified CSV schema:

```text
event_time,emergency_case_id,bumped_case_id,theatre_id,scheduled_start,reschedule_status
```

Rows are stably ordered by event time, incoming case ID and bumped case ID.
For urgent displacement, the incoming urgent case ID occupies the
`emergency_case_id` column. The report uses ISO datetime values and `\n`
line endings. Match this against the official expected output when it arrives.

## 7. Tests and verification

### New C tests

The 27 new tests cover:

- Event order, missing file, validation messages and duplicate handling.
- Latest-start bump selection and lowest-ID tie-break.
- Premedication exactly at 60 minutes and at 59 minutes.
- Skipping resource-conflicted candidates and protecting a previously bumped
  case.
- Emergency-theatre priority, inclusive 60-minute deadline and impossible
  61-minute deadline.
- Shared resource release candidate search.
- Second emergency arriving during a reschedule without a duplicate bump or
  lost case.
- Earliest same-specialty rescheduling and no-slot `UNSCHEDULED`.
- Cancellation of future bookings and rejection of unknown/begun cases.
- Surgeon-unavailable ordering and no bump metadata.
- Urgent current-day non-displacement and next-day displacement.
- Deterministic bump report headers, order and writing.
- Placement-gate invocation, theatre overlap, standard/infectious/cardiac
  turnover and overtime boundaries.
- Determinism for repeated processing and shuffled independent equal-time
  events, malformed/unknown-event skipping, and overrun delegation.

### Final verification output

```text
python -m pytest -q
...........................................                              [100%]
43 passed, 1 warning in 0.32s
```

There are 16 pre-existing A tests and 27 new C tests. The single warning is
from the installed `anyio` pytest plugin (`PytestRemovedIn10Warning` about
`CallSpec2` being renamed to `CallSpec`). Also verified:

```text
python -m compileall -q ot_engine tests    PASS
git diff --check                           PASS
```

The test dependency was installed from the existing `requirements.txt`; the
manifest itself was not changed.

## 8. Documentation and project tracking updated

- [Audit and final report](member_c_audit.md) records the initial read-only
  audit, baseline test issue, final file list, assumptions, B adapter seams,
  and questions for the team.
- [Design](design_member_c.md) documents module contracts and BR mapping.
- [Viva notes](viva_notes_member_c.md) explain bump selection, premedication,
  queue handling and five suggested live changes.
- [Decision log](decision_log.md) contains Member C decisions C-01 through
  C-28.
- [README](../README.md) contains the Member C summary and status row:
  implemented, B integration pending.

No commit was created.

## 9. Remaining integration and confirmation work

### Member B integration

The following exact alias lines in `ot_engine/b_adapter.py` are replaceable
when Member B's real functions and contracts are available:

- `turnover_minutes = _fallback_turnover_minutes`
- `handle_overrun = _fallback_handle_overrun`
- `find_slot = _fallback_find_slot`
- `load_cases = _fallback_load_cases`
- `schedule_day = _fallback_schedule_day`

The dispatcher calls `handle_overrun(event)` with one argument. Confirm B's
actual module and signature before replacing the overrun alias. The turnover
fallback currently treats cardiac as 60 minutes, infectious as 45, and all
other theatres as 30. Infectious state currently reads an optional
`case.infectious` attribute because the shared `Case` model has no such field.

The B-owned functions `load_cases`, `estimate`, `schedule_day`, `find_slot`,
`handle_overrun`, and the B-owned double-booking/turnover/overtime checks were
absent at initial audit. No B source was changed.

## 10. Follow-up verification and current status

The follow-up work corrected the verified integration gaps without editing
Member A's protected files or any Member B files:

- Surgeon unavailability now stores and enforces a half-open time window,
  moves only future overlapping bookings, and logs the fallback interval
  when the provisional event schema supplies no window.
- Urgent cases are reachable through `EMERGENCY_ADD` using the `priority`
  payload key or existing `LiveCaseInfo.priority`.
- `LiveCaseInfo` now supports optional infectious status and an explicit
  premedication timestamp. The shared `Case` remains unchanged.
- C's slot search now has a B adapter seam. Theatre conflict, turnover,
  overtime, and candidate-boundary checks remain temporary C fallbacks until
  B's canonical functions are available.
- A provisional root `main.py` reads a `command,value` CSV, loads resources,
  calls B through an optional module interface, dispatches events, and writes
  combined output, event log, and bump report. Missing B functions produce a
  clear error instead of a false successful schedule.
- Synthetic Day-3-style pipeline tests, a static no-hardcoding scan, CLI smoke
  test, and optional official expected-output test were added. Official test
  data is absent, so that single integration test skips with the stated reason.
- `docs/member_c_audit.md` now records the before/after V1–V8 verdicts, exact
  B swap points, all new assumptions, A/B requests, and a draft containing
  the ten open questions for the team's original email thread.

**Latest verification:** `python -m pytest -q` was run twice; each run
completed with **56 passed, 1 skipped, 1 third-party warning**. The skip is
for absent official sample data. `python -m compileall -q main.py ot_engine
tests scripts` passed. The full audit has the exact repeated output summary
and adapter line numbers.

The decision log now contains C-01 through C-28. New provisional assumptions
C-23 through C-28 cover unavailable-window payload/fallback, urgent priority
encoding, explicit premedication timestamps, the B `find_slot` contract,
command-file syntax, and the expected-output file pairing. None should be
treated as an official team decision until confirmed.

### Questions for the original team email thread

1. What are the official event CSV headers, payload encoding and timezone?
2. How is the emergency theatre identified by official resource/config data?
3. Does "suitable theatre" have specialty/type constraints beyond passing the
   placement gate?
4. Is exactly 60 minutes premedicated, or should the boundary be exclusive?
5. What operational fallback is expected when an emergency cannot meet its
   deadline?
6. Does "next 2 days" mean the two following calendar dates or a different
   date window?
7. What exact bump-report headers, column order, spacing and row ordering are
   expected?
8. Does a released specialty block remain usable by the original specialty?
9. What cutoff snapshot should BR-12 use when calling `is_block_released`?
10. Should equal-time events always retain file order, even when reordering
    independent events would otherwise produce identical output?
