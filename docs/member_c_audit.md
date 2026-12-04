# Member C audit

## Phase 1 — read-only audit

Audited on 2026-12-02. The project root is `AI-075-PS-170`. The separate
`D:\Programs\theatre_booking_software\plan final.md` is a team working plan,
not part of the repository tree.

### File inventory

```text
AI-075-PS-170/
├── .gitignore                 Ignore rules for Python and editor artifacts.
├── README.md                  Project description, BR ownership, status and run instructions.
├── README_MEMBER_A.md         Member A's resource-layer usage guide and limits.
├── demo.py                    Demonstrates Member A's resource checks with sample data.
├── pytest.ini                 Adds the project root to pytest's import path.
├── requirements.txt           Declares pytest as the test dependency; runtime uses stdlib.
├── docs/
│   ├── decision_log.md        Member A's assumptions and decisions D-01 through D-13.
│   ├── design_member_a.md     Design and contracts for Member A's modules.
│   └── viva_notes_member_a.md Member A's viva explanations and live-change examples.
├── ot_engine/
│   ├── __init__.py            Package docstring identifying the project and Member A's scope.
│   ├── blocks.py              BR-04 specialty block release calculation.
│   ├── intervals.py           Half-open interval overlap, concurrency and clipping helpers.
│   ├── loaders.py             Theatre, block, equipment and roster CSV loaders.
│   ├── models.py              Shared Theatre, Block, resource and Case dataclasses.
│   └── resources.py           BR-01..03 checks and combined check_resources entry point.
├── sample_data/
│   ├── anaesthetists.csv      Made-up anaesthetist roster for the demo.
│   ├── blocks.csv             Made-up weekday theatre/specialty assignments.
│   ├── equipment.csv          Made-up equipment inventory and counts.
│   ├── surgeons.csv           Made-up surgeon roster.
│   └── theatres.csv           Made-up theatre type and opening-hour data.
└── tests/
    ├── test_loaders.py        Three tests for valid, invalid and missing resource CSVs.
    └── test_resources.py      Thirteen tests for intervals, BR-01..04 and boundaries.
```

`.git/` contains version-control metadata and sample hooks; it is not application
source and is excluded from the project file inventory above. No event sample
file, Day 1/Day 2 expected output, or official sample data is present. Existing
`sample_data/` is explicitly described by Member A as made-up demo data.

### Shared code facts and exact interfaces

`Case` is declared in `ot_engine/models.py` as:

```python
@dataclass
class Case:
    case_id: str
    surgeon_id: str
    anaesthetist_id: Optional[str] = None
    anaesthesia: str = GENERAL
    equipment: tuple = field(default_factory=tuple)
    duration_min: int = 0
    specialty: str = ""
    theatre_id: Optional[str] = None
    start: Optional[datetime] = None
```

`end` is a property returning `None` when `start is None`, otherwise
`start + timedelta(minutes=self.duration_min)`. `start` and `end` are
`datetime` values; the shared model does not use integer minutes for case
timestamps. There are no `status`, `bumped_once`, `priority`, or
`premedication` fields on `Case`. `is_placed` requires both theatre and start.

`Theatre` has the exact fields `theatre_id: str`, `type: str`,
`open_min: int = 8 * 60`, and `close_min: int = 20 * 60`; its `open_minutes`
property returns `close_min - open_min`. The theatre `type` value may be
`general`, `cardiac`, or `ortho`; there is no emergency-theatre flag.
`Block` has `theatre_id: str`, `weekday: int`, and `specialty: str`; it has
no cardiac or operating-hour fields.

The requested source signatures are:

```python
def check_resources(case: Case, theatre_id: str, start: datetime, schedule: Iterable[Case],
                    equipment_counts: dict) -> CheckResult:
def check_anaesthesia_switch(case_id: str, new_type: str, schedule: Iterable[Case]) -> CheckResult:
def is_block_released(block: Block, theatre: Theatre, cases_booked_by_cutoff: Iterable[Case],
                      day: date) -> bool:
def load_resources(theatres, blocks, equipment, surgeons, anaesthetists) -> Resources:
```

`check_resources` returns `CheckResult(ok, reasons)`, truthy when allowed. The
other signatures' return types are as annotated above. `load_resources`
aggregates the five file results into a `Resources` object; row and file
errors are stored in its `.errors` list.

`ot_engine/intervals.py` exports:

```python
def overlaps(s1, e1, s2, e2) -> bool:
def max_concurrency(intervals) -> int:
def clip(s, e, lo, hi):
```

Intervals use half-open `[start, end)` semantics, so touching boundaries do
not overlap. The helper is named `overlaps` (plural), not `overlap`.

### Member B progress

| Requested surface | State | Evidence |
|---|---|---|
| `load_cases` | MISSING | No B modules or function found. |
| `estimate` | MISSING | No B modules or function found. |
| `schedule_day` | MISSING | No B modules or function found. |
| `find_slot` | MISSING | No B modules or function found. |
| `handle_overrun` | MISSING | No B modules or function found. |
| Theatre double-booking check | MISSING | `check_resources` explicitly excludes it. |
| Turnover check | MISSING | No B code; README assigns it to B. |
| Overtime check | MISSING | No B code; README assigns it to B. |

### Member C progress

No live-event implementation or C tests existed when the audit was taken.

| Surface | Initial state |
|---|---|
| `live_models` | MISSING |
| `event_loader` | MISSING |
| `placement` | MISSING |
| `bump` | MISSING |
| `emergency` | MISSING |
| `reschedule` | MISSING |
| `cancel` | MISSING |
| `surgeon_unavailable` | MISSING |
| `urgent` | MISSING |
| `bump_report` | MISSING |
| `dispatcher` | MISSING |
| Member C tests / `tests/live_fixtures.py` | MISSING |

### Sample and expected output data

The five `sample_data/*.csv` files are made-up examples for Member A's
resources demo. There are no live-event input examples, official sample files,
Day 1 or Day 2 output files, or expected bump report. Therefore no report
headers, column order, spacing or row ordering can be verified at audit time.

### Baseline tests

Ran the requested command, `python -m pytest -q`. It could not start because
the selected Python 3.13 environment has no pytest installed:

```text
C:\Users\jewin\AppData\Local\Programs\Python\Python313\python.exe: No module named pytest
```

No pass/fail test counts are available from this baseline attempt. The project
declares `pytest>=7.0` in `requirements.txt`; the suite consists of 16 tests
according to Member A's documentation.

### Initial gaps and conflicts

1. No B interface is available, so C cannot rely on its future function names,
   models, semantics, or schedule shape. Any fallback must be isolated and
   replaceable without editing B-owned files.
2. `Case` lacks live status, priority, premedication, and bump state; C needs
   an overlay keyed by `case_id`, not changes to `models.py`.
3. There is no emergency theatre property. Emergency-theatre identification
   must be supplied through C-owned configuration/state, not inferred from a
   hard-coded theatre ID.
4. `Block` identifies a weekday and specialty but no date. BR-12 needs the
   date represented by the candidate theatre schedule and must respect
   `is_block_released`.
5. `check_resources` requires an equipment-count map and checks only surgeon,
   anaesthetist and equipment. Theatre occupancy, turnover and overtime must
   be checked by the C-owned gate until B supplies them.
6. There is no official event-file schema or expected bump-report format;
   event headers and report template have to remain clearly marked assumptions.
7. There is no definition of how event timestamp maps to a schedule's "current
   day", nor how the emergency theatre is designated. These remain open team
   questions rather than changes to A's code.

## Phase 3 — final implementation report

### Files created and changed

**Created**

- `docs/member_c_audit.md` — this audit and final report.
- `docs/design_member_c.md` — module contracts and BR mapping.
- `docs/viva_notes_member_c.md` — explanation and five live-change walkthroughs.
- `ot_engine/live_models.py`, `event_loader.py`, `placement.py`, `b_adapter.py`,
  `bump.py`, `emergency.py`, `reschedule.py`, `cancel.py`,
  `surgeon_unavailable.py`, `urgent.py`, `bump_report.py`, and `dispatcher.py`
  — Member C live-event implementation.
- `tests/__init__.py` and `tests/live_fixtures.py` — test package and hand-built
  scheduling fixtures.
- `tests/test_event_loader.py`, `test_bump_selection.py`, `test_emergency.py`,
  `test_reschedule.py`, `test_cancel.py`, `test_surgeon_unavailable.py`,
  `test_urgent.py`, `test_bump_report.py`, `test_determinism.py`, and
  `test_placement.py` — 27 tests for C-owned behavior.

**Changed**

- `README.md` — Member C section and status.
- `docs/decision_log.md` — decisions C-01 through C-28.

No A- or B-owned file was edited, and no commit was created.

### Final test results

The initial audit run could not start because pytest was not installed. After
installing the already-declared `requirements.txt` dependency, ran
`python -m pytest -q`:

```text
...........................................                              [100%]
84 passed, 2 skipped, 1 warning in 1.07s
```

All pre-existing A/B/C tests pass with the 84-test merged suite. The two skips are
official integration data and the existing integration skip. The one warning is
from the installed `anyio` pytest plugin:

```text
PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.
The CallSpec2 alias will be removed in pytest 10.
```

`python -m compileall -q ot_engine tests` also passed. `git diff --check`
reported no whitespace errors.

### Final Member C state

| Surface | Final state |
|---|---|
| `live_models` | Complete; tested through live event and scheduling tests. |
| `event_loader` | Complete; tested for sorting, each requested validation failure, and missing file. |
| `placement` | Complete; tested for the single gate, resource/collision/turnover/overtime constraints. |
| `bump` | Complete; tested for latest start, case-id tie-break, premedication boundaries, resource skip and once-only protection. |
| `emergency` | Complete; tested for theatre preference, inclusive deadline and nested second emergency. |
| `reschedule` | Complete; tested for next-date selection, no-slot terminal state and queue idempotence. |
| `cancel` | Complete; tested for release, unknown case and begun case. |
| `surgeon_unavailable` | Complete; tested for fixed order and no bump metadata. |
| `urgent` | Complete; tested for current-day non-displacement and next-day elective displacement. |
| `bump_report` | Complete with provisional format; tested for order and file output. |
| `dispatcher` | Complete; tested for deterministic events and B overrun delegation. |
| Member C tests | 27 passing tests across the ten requested test files. |

### Assumptions recorded

All explicit decisions are in `docs/decision_log.md`, C-01 through C-22:

1. Emergency theatre is tried first; other theatres use ascending IDs.
2. Exactly 60 minutes before start is premedicated/protected.
3. "Suitable theatre" means the candidate's theatre can take the case after
   candidate removal via `can_place`; an emergency may start in an earlier
   feasible gap, not only at the bumped case's former start.
4. No emergency slot/bump means explicit `UNSCHEDULED` state and event log.
5. `SURGEON_UNAVAILABLE` rescheduling does not count as a bump.
6. Current day is the event timestamp's local calendar date.
7. Event headers, naive ISO timestamp format and raw-text payload are
   provisional; offset-aware timestamps are rejected pending timezone policy.
8. Duplicate identity uses normalized timestamp, type, IDs and payload.
9. Equal timestamps execute in source/file `seq` order.
10. BR-12 uses the next two complete calendar dates, not the event date.
11. A released block remains usable by its owning specialty; release only opens
    it to other specialties.
12. The bump-report CSV columns/order are guessed and unverified.
13. The temporary infectious-case fallback reads `case.infectious`; absent
    means false.
14. Cutoff bookings come from `cases_booked_by_cutoff`; absent means the
    current schedule is used as an explicit fallback.
15. Urgent placement can use any free slot within 24 hours; only displacement
    is restricted to tomorrow's elective plan.
16. The queued in-flight case uses status `UNSCHEDULED` until a slot is
    committed; the queue itself represents pending work.
17. Without a separate begin event, scheduled start at or before event time
    counts as begun; explicit `BEGUN` state also protects a case.
18. An urgent case with no feasible slot/permitted displacement becomes
    `UNSCHEDULED` and is logged.
19. Final event logs and unscheduled IDs are lexical; schedules and bump
    records have explicit stable keys.
20. Slot search uses exact feasibility-change boundaries (event/opening time,
    case end, reprocessing release and turnover), not an assumed time grid.
21. Equal-time independent events normalize to the same final state; conflicting
    equal-time events follow file order.

The event field set, `Case.infectious` metadata source, event timezone, emergency
theatre configuration, block cutoff snapshot, and bump-report template are
unverified because official inputs/contracts are absent.

### B adapters and exact replacement points

- `ot_engine/b_adapter.py:21` is `turnover_minutes = _fallback_turnover_minutes`.
  Replace that single alias line with an import of B's confirmed turnover
  function when its module/signature exists. Current fallback enforces cardiac
  60, infectious 45, standard 30; `is_infectious` at line 10 uses the optional
  attribute described above.
- `ot_engine/b_adapter.py:29` is `handle_overrun = _fallback_handle_overrun`.
  Replace that single alias line with an import of B's `handle_overrun(event)`
  when its module is confirmed. `dispatcher.py:6` and all consumers keep their
  adapter imports unchanged.
- The overrun fallback returns an explicit `DEFERRED_TO_MEMBER_B` result and
  the dispatcher logs delegation. It does not implement BR-08.
- Theatre double-booking and overtime are currently checked inside
  `placement.can_place`; no B implementation existed to call or adapt.
- B's `load_cases`, `estimate`, `schedule_day` and `find_slot` were missing at
  audit time and are not dependencies of the current C fallback flow.

### Requests to A/B and open questions for the team's original email thread

**Requests to Member B**

- Confirm the actual module and signature for `handle_overrun(event)` so the
  adapter alias can be replaced.
- Provide the final turnover and infectious-case metadata interface; confirm
  that the BR-06 durations are 30 / 45 / 60 minutes and their precedence.
- Confirm scheduler ownership/API for theatre occupancy and overtime checks,
  and whether C's fallback gate can be replaced without changing semantics.
- Confirm schedule date/time conventions and any `find_slot` integration
  contract once the scheduler is added.

**Requests to Member A**

- Confirm the correct cutoff-booking snapshot to pass to `is_block_released`
  when BR-12 searches future blocks.
- Confirm whether C's current fallback to scheduled cases is acceptable when
  no snapshot is provided.

**Open questions for the team**

- What are the official live-event CSV headers, payload encoding and timestamp
  timezone?
- How is the emergency theatre identified in official resource/config data?
- Does "suitable theatre" require additional specialty/type constraints?
- Is exactly 60 minutes premedicated, or should the boundary be exclusive?
- What should happen operationally when no emergency can meet its deadline?
- Does "next 2 days" mean the two following dates, as implemented, or include
  the event date?
- What is the exact expected bump-report file format, including headers,
  spacing and row ordering?
- Should released blocks remain available to their original specialty?
- How should the conflicting requirements "equal-time events use file order"
  and "shuffled equal-time input has identical output" be reconciled for
  non-commutative events?

## Follow-up verification — read-only findings before fixes

Verified on 2026-12-02 before making any follow-up code changes.

### V1 — surgeon unavailable window: BUG

`LiveEvent` has a timestamp, type, IDs and generic payload, but no typed window
fields:

```python
# ot_engine/live_models.py:12-19
class LiveEvent:
    seq: int
    timestamp: datetime
    type: str
    case_id: Optional[str] = None
    surgeon_id: Optional[str] = None
    payload: dict[str, Any] = field(default_factory=dict)
```

`SURGEON_UNAVAILABLE` only requires a surgeon ID in the assumed loader schema:

```python
# ot_engine/event_loader.py:12-17
REQUIRED_FIELDS = {
    ...
    "SURGEON_UNAVAILABLE": ("surgeon_id",),
```

The handler uses the event time only as a lower bound and selects every future
case for that surgeon:

```python
# ot_engine/surgeon_unavailable.py:7-18
def affected_cases(surgeon_id, state, event_time=None):
    ...
        and (current is None or case.start > current)
        and state.info[case.case_id].status == "SCHEDULED"
```

It does not read or store a window. BR-12 later calls ordinary `place_case`,
which has no surgeon-unavailability check, so a rescheduled case can be put
back in that window. Initial verdict: **BUG**. The C fix is to retain
surgeon-unavailable windows in `LiveState`, move only bookings overlapping
them, and reject overlapping placements in the shared C placement gate. When
no window is supplied, use the event-to-reschedule-horizon fallback and log
that assumption.

### V2 — urgent reachability: BUG

The dispatcher only routes emergency additions to the emergency handler:

```python
# ot_engine/dispatcher.py:24-30
handlers = {
    "EMERGENCY_ADD": handle_emergency_add,
    "CANCEL": handle_cancel,
    "SURGEON_UNAVAILABLE": handle_surgeon_unavailable,
}
```

`schedule_urgent` exists in `ot_engine/urgent.py:27`, but is not imported or
called by the dispatcher. The assumed event loader preserves payload as
`{"raw": payload_text}` rather than interpreting priority. Initial verdict:
**BUG**; urgent scheduling is dead code through the main dispatcher.

### V3 — infectious turnover: BUG

The shared `Case` declaration has no infectious field:

```python
# ot_engine/models.py:53-61
case_id: str
surgeon_id: str
...
specialty: str = ""
theatre_id: Optional[str] = None
start: Optional[datetime] = None
```

The fallback only attempts an optional dynamic attribute:

```python
# ot_engine/b_adapter.py:7-9
def is_infectious(case: Case) -> bool:
    return bool(getattr(case, "infectious", False))
```

`LiveCaseInfo` also has no infectious flag. On ordinary loaded `Case` data,
the value therefore defaults to false and the 45-minute rule does not fire
unless an external caller attaches an undocumented dynamic attribute.
Initial verdict: **BUG**.

### V4 — duplicate B-owned scheduling logic: BUG / UNCLEAR

`placement.can_place` implements theatre conflict, turnover and overtime in
addition to A's resource check:

```python
# ot_engine/placement.py:14-16
def can_place(case: Case, theatre_id: str, start: datetime, state) -> bool:
    ...
# ot_engine/placement.py:22-26
if start.hour * 60 + start.minute < theatre.open_min: ...
close = ... theatre.close_min + 30
...
# ot_engine/placement.py:39-50
if overlaps(...): return False
... turnover_minutes(...)
```

`placement.candidate_start_times`, `emergency.find_free_slot`,
`bump.candidate_bumps`, and `reschedule._find_next_slot` also implement
candidate-slot search. These overlap with B's planned slot allocation,
double-booking, turnover and overtime responsibilities. The only existing
adapter aliases were:

```python
# ot_engine/b_adapter.py:21
turnover_minutes = _fallback_turnover_minutes
# ot_engine/b_adapter.py:29
handle_overrun = _fallback_handle_overrun
```

There was no `find_slot` or `schedule_day` swap point. Initial verdict:
**BUG** for missing `find_slot` swap; **UNCLEAR** for exact B integration
signatures/semantics and how much of the C gate should remain authoritative.

### V5 — bump candidate pool/deadline: OK

`candidate_bumps` iterates the entire schedule, without filtering by
candidate theatre:

```python
# ot_engine/bump.py:41-54
def candidate_bumps(...):
    for case in state.schedule:
        ...
        trial_state.schedule = _trial_schedule_without(case.case_id, state.schedule)
        ...
        starts.update(candidate_start_times(case.theatre_id, not_before, not_after,
                                            trial_state))
```

For each candidate, C probes the emergency in that candidate's theatre after
removal from a copied schedule. Both limits are checked before calling
`can_place`:

```python
# ot_engine/bump.py:55-60
(not_before is None or start >= not_before)
and (not_after is None or start <= not_after)
and can_place(incoming, case.theatre_id, start, trial_state)
```

The emergency handler supplies the event time and computed deadline:

```python
# ot_engine/emergency.py:66-68
candidate = select_bump(case, state, not_before=event.timestamp, not_after=deadline)
```

Initial verdict: **OK**. A regression test is still needed for a useful
candidate in a different theatre whose removal frees a shared surgeon.

### V6 — premedication: UNCLEAR

`is_premedicated` uses scheduled-start minus current/event time and includes
both zero and the configured upper bound:

```python
# ot_engine/bump.py:13-22
until_start = scheduled_start - current
return timedelta(0) <= until_start <= timedelta(minutes=PREMEDICATION_WINDOW_MIN)
```

Neither `LiveCaseInfo` nor the assumed event input has an explicit
premedication timestamp. A case whose start is at or before now is separately
non-bumpable:

```python
# ot_engine/bump.py:32-35
if current is not None and case.start <= current:
    return False
```

Initial verdict: **UNCLEAR** because explicit premedication history cannot be
represented; the present time-window rule itself has the required inclusive
boundary.

### V7 — decision log: OK

`docs/decision_log.md` contains C-01 through C-22, in order, and each row has
the six requested columns: ID, Date, Question, Decision, Reason, Decided by.
The entries are at lines 23-44. No C entries were missing at this verification.

### V8 — test-plan filenames: OK

All requested test modules exist with the exact planned names:

`test_event_loader.py`, `test_bump_selection.py`, `test_emergency.py`,
`test_reschedule.py`, `test_cancel.py`, `test_surgeon_unavailable.py`,
`test_urgent.py`, `test_bump_report.py`, and `test_determinism.py`.

`tests/live_fixtures.py` also exists. None are missing or named differently.

## Follow-up verification — results after fixes and integration work

Verified after the changes below. The initial V1–V8 findings above are
preserved as the read-only, before-fix record.

### V1–V8 before/after verdicts

| Check | Before | After | Evidence after change |
|---|---|---|---|
| V1 Surgeon-unavailable window | BUG | OK | `surgeon_unavailable._window_for_event` parses an optional interval/date or logs the no-window fallback; `affected_cases` filters to future overlapping bookings in start/case-ID order; `placement.can_place` rejects overlap with stored `LiveState.surgeon_unavailable` windows. `tests/test_surgeon_unavailable.py` covers affected/unaffected bookings, fallback, and no rebooking into the window. |
| V2 Urgent dispatch | BUG | OK | `dispatcher.URGENT_PRIORITY_FIELD` is the single `"priority"` key; `handle_event` routes urgent `EMERGENCY_ADD` to `schedule_urgent` using payload or existing live priority. `tests/test_urgent.py` verifies both routes and no current-day displacement. |
| V3 Infectious turnover | BUG | OK | `LiveCaseInfo.infectious` is optional; `b_adapter.is_infectious` checks it first, then optional `getattr(case, "infectious", False)`. `tests/test_placement.py::test_infectious_and_cardiac_turnover_use_b_rule_fallback` confirms the 45-minute turn. Shared `Case` remains unchanged. |
| V4 Duplicate scheduler logic / adapter | BUG / UNCLEAR | PARTIAL pending B | `b_adapter.find_slot` now provides a single replacement alias for C's deterministic search. C still contains the fallback theatre-conflict, turnover, overtime, and candidate-time logic because no B implementation is available. Replace/reconcile it when B's contract lands; see exact swap points below. |
| V5 Bump pool and deadline | OK; missing cross-theatre regression | OK | `candidate_bumps` scans all scheduled theatres, probes a shallow schedule copy with each candidate removed, and checks the emergency start within `not_before`/`not_after`. `tests/test_bump_selection.py::test_bump_candidate_in_different_theatre_frees_emergency_surgeon` covers a different-theatre shared-surgeon case. |
| V6 Premedication | UNCLEAR | OK | `is_premedicated` uses `LiveCaseInfo.premedication_timestamp` when supplied and otherwise falls back to scheduled-start minus event time; `PREMEDICATION_WINDOW_MIN` remains the inclusive boundary. A case beginning at or before now remains non-bumpable. Both paths are tested in `test_bump_selection.py`. |
| V7 Decision log | OK (C-01..C-22) | OK (C-01..C-28) | `docs/decision_log.md` contains C-01 through C-28 in order. Every row has date, question, decision, reason, and decided-by fields. |
| V8 Planned tests | OK | OK | All nine planned C test modules, `test_placement.py`, and `tests/live_fixtures.py` exist; the added `test_no_hardcoding.py`, `test_main_smoke.py`, and `test_integration_expected.py` also exist. The official integration test skips explicitly until official files are supplied. |

### Files created or changed for Member C

- Entry point and helper: `main.py`, `scripts/diff_expected.py`.
- C live-event implementation: `ot_engine/live_models.py`,
  `event_loader.py`, `placement.py`, `b_adapter.py`, `bump.py`,
  `emergency.py`, `reschedule.py`, `cancel.py`,
  `surgeon_unavailable.py`, `urgent.py`, `bump_report.py`, and `dispatcher.py`.
- C tests and shared fixture: `tests/live_fixtures.py`,
  `test_event_loader.py`, `test_bump_selection.py`, `test_emergency.py`,
  `test_reschedule.py`, `test_cancel.py`, `test_surgeon_unavailable.py`,
  `test_urgent.py`, `test_bump_report.py`, `test_determinism.py`,
  `test_placement.py`, `test_no_hardcoding.py`, `test_main_smoke.py`, and
  `test_integration_expected.py`.
- Documentation: `README.md`, `docs/member_c_audit.md`,
  `docs/design_member_c.md`, `docs/viva_notes_member_c.md`,
  `docs/decision_log.md`, and the previously created
  `docs/member_c_work_summary.md`.

No Member A protected source file (`models.py`, `intervals.py`, `resources.py`,
`blocks.py`, or `loaders.py`) was edited. No Member B source file was edited.
No commit was made.

### Final validation

The full suite was run twice after implementation. Both runs produced the same
summary:

```text
84 passed, 2 skipped, 1 warning
```

The skip is `test_integration_expected.py`, because official input/expected
files are not present. The warning is an existing third-party
`PytestRemovedIn10Warning` from the installed `anyio` pytest plugin. Both runs
completed successfully (first: 0.70s; second: 0.72s). `python -m compileall
-q main.py ot_engine tests scripts` also passed.

### Follow-up behavior and remaining assumptions

- V1 assumes event payload window data is a naive ISO `start`/`end` pair or
  `date`, represented as JSON or semicolon-separated `key=value` fields. If
  absent, the interval starts at event time and ends at midnight after the two
  following calendar dates; that fallback is logged. Windows use half-open
  interval overlap. This is recorded as C-23.
- V2 assumes the payload key is exactly `priority` and recognizes the
  documented provisional encodings; an existing live priority also routes the
  case as urgent. Official payload encoding is still unknown (C-24).
- V6 assumes an explicit `premedication_timestamp` is a naive datetime and
  takes precedence over the time-window fallback (C-25).
- The temporary B slot-finder contract is
  `find_slot(case, theatre_id, first, last, state) -> datetime | None` (C-26).
- `main.py` assumes a provisional `command,value` CSV, relative paths based at
  that file, and schedules the date after `run_date` (C-27).
- The optional official integration test pairs the two exact command-file
  names with the first two expected files in alphabetical order; official
  expected filenames may otherwise be arbitrary (C-28).
- Earlier assumptions C-01 through C-22 remain documented in
  `docs/decision_log.md`, including the emergency-theatre order, inclusive
  60-minute boundaries, no-slot behavior, same-specialty rescheduling
  horizon, current-day definition, event ordering, and provisional report
  template. None is presented as an official answer.

### B adapter/stub replacement points

The exact current assignment lines in `ot_engine/b_adapter.py` are:

| Line | Current seam | Replacement / confirmation when B code lands |
|---|---|---|
| 25 | `turnover_minutes = _fallback_turnover_minutes` | Replace with an import/adapter for B's turnover function. Confirm it accepts the prior case, theatre, and live state (for infectious metadata) and returns integer minutes with cardiac/infectious precedence defined. |
| 33 | `handle_overrun = _fallback_handle_overrun` | Replace with B's `handle_overrun(event)`. Confirm event argument shape, return type, and how the `OVERTIME` result is represented. Dispatcher imports this adapter, so its call site need not change. |
| 50 | `find_slot = _fallback_find_slot` | Replace or wrap B's `find_slot`. Confirm it accepts case, theatre ID, first/last naive `datetime`, and state, and returns a start `datetime` or `None`; preserve the deadline and feasibility semantics. |
| 60 | `load_cases = _fallback_load_cases` | Replace with B's `load_cases(command, resources)`. Confirm whether it returns a mapping or iterable of `Case`, and whether durations are already estimated. |
| 70 | `schedule_day = _fallback_schedule_day` | Replace with B's `schedule_day(day, cases, resources)`. Confirm `day` is `datetime.date` and the return is an iterable of scheduled `Case` objects. |

`main.py:12-13` imports the load/schedule fallback aliases. Supplying the
optional `b_module` command instead uses that module's functions directly;
`main.py:71-88` currently expects the signatures above. The optional report
functions are looked up dynamically as
`schedule_report(schedule) -> str` and `utilisation_report(schedule) -> str`;
absence produces an explicit “not integrated” message. There is no C adapter
for B's `estimate`; confirm whether `load_cases` returns already-estimated
durations. These signatures and return/time types are provisional, not claims
about B's implementation.

`placement.can_place` and `candidate_start_times` still contain fallback
theatre double-booking, turnover, overtime, and slot-boundary logic. B has not
provided corresponding code to call yet. Reconcile or replace these fallback
rules with B's canonical logic once available, preserving the single
`can_place` gate for every C insertion.

### Requests to send to A/B

- **To A/B:** `Case` needs an infectious field or a confirmed equivalent
  metadata contract. C has not changed the shared `Case`.
- **To B:** confirm the exact `find_slot` and `handle_overrun` signatures,
  parameter types, and return types; also confirm `turnover_minutes`,
  `load_cases`, `schedule_day`, and report contracts.
- **To A/B:** identify who computes and supplies the
  `cases_booked_by_cutoff` snapshot used by `is_block_released`.
- **To B:** reconcile the duplicated theatre double-booking, turnover,
  overtime, and slot-search fallback logic with B's canonical scheduler
  implementation when it lands.

### Draft email for the team's original thread

Subject: **PS-170 live-event and integration contract questions**

Hi team,

I have completed Member C integration with Member B's actual scheduler seams.
B's turnover, load/estimate, schedule day and overrun implementations are now
wrapped. C's exact-boundary find-slot fallback remains in place because B's
finder uses 15-minute starts and lacks surgeon/deadline/exclusion semantics.
The remaining team decisions are:

1. Should emergency-theatre placement be tried first, or should free theatres
   be tried before the designated emergency theatre?
2. For `SURGEON_UNAVAILABLE`, should an affected case be rescheduled, or should
   the engine look for a substitute surgeon?
3. When a cancellation or early finish frees a slot, should later cases move
   forward, or stay at their original starts?
4. Can one emergency require more than one bump when it overlaps two electives?

Please also confirm the official event schema/report format and the
`cases_booked_by_cutoff` snapshot owner. I have not inferred answers to these
open decisions.

Thanks,  
Jewin

## B integration evaluation

**Top conflicts found:** 0.  The only integration stop item is capability-based:
`Scheduler.find_slot` cannot replace C's BR-12 search because it accepts a
`SurgeryRequest`, a day list, and no surgeon-unavailable/exclusion deadline
contract.  C therefore keeps the exact-boundary adapter fallback.

### Member B function inventory

| Function / class | Verdict | Signature and types | File and line |
|---|---|---|---|
| `load_cases` | EXISTS | `(history_path, requests_path, equipment_counts=None, surgeon_ids=None) -> (requests, history, errors)`; paths are `str`/`Path`, but date fields use `datetime.date` | `ot_engine/surgery_requests.py:151` |
| `estimate` | EXISTS | `(request: SurgeryRequest, history: Iterable[HistoryRecord]) -> int`; duration is minutes `int`, rounded up to 15 | `ot_engine/estimator.py:17` |
| `schedule_day` | EXISTS | `Scheduler.schedule_day(self, day: date, requests: Iterable[SurgeryRequest]) -> list[SurgeryRequest]` unscheduled | `ot_engine/scheduler.py:158` |
| `find_slot` | EXISTS / LIMITATION | `Scheduler.find_slot(self, request: SurgeryRequest, days: Iterable[date], allow_released=False) -> Slot|None`; `Slot.start` is naive `datetime`, `day` is `date` | `ot_engine/scheduler.py:128` |
| `handle_overrun` | EXISTS / WRAP | `(sch: Scheduler, case_id: str, extra_min: int) -> list[SurgeryRequest]`; extra and overtime are minutes `int`, schedule times are naive `datetime` | `ot_engine/overrun.py:10` |
| `turnover_minutes` | EXISTS | `(theatre: Theatre, previous_infectious: bool) -> int` | `ot_engine/scheduler.py:34` |
| `sequence` | EXISTS | `(requests: Iterable[SurgeryRequest]) -> list[SurgeryRequest]` | `ot_engine/scheduler.py:27` |
| `schedule_lines` / `utilisation_lines` | EXISTS / NO DYNAMIC NAME | `(sch: Scheduler, day: date) -> list[str]`; utilisation also returns `(theatre_id, pct, flag)` from `utilisation(sch, day)` | `ot_engine/reports.py:4` and `:38` |
| `print_schedule` / `print_utilisation` | EXISTS | Print-only wrappers, not the main.py dynamic `schedule_report` / `utilisation_report` names | `ot_engine/reports.py:49` |

Quoted B implementations include `SurgeryRequest.duration_min = 0`, filled by
the estimator, and `estimate()` with ASA 15% uplift plus 15-minute upward
rounding. `load_cases()` itself only loads and validates; it does **not** apply
estimates, so C calls `apply_estimates` once through `b_adapter.load_cases`.

### Shared classes and B fields

A did not change `Case`, `Theatre`, or `Block`. B added no shared dataclass
field. B's new `SurgeryRequest` quote:

```python
@dataclass
class SurgeryRequest:
    case_id: str
    patient: str
    procedure: str
    surgeon_id: str
    specialty: str
    urgency: str
    requested_date: date
    anaesthesia: str
    asa: int
    equipment: tuple = ()
    paediatric: bool = False
    diabetic: bool = False
    infectious: bool = False
    duration_min: int = 0
```

It has infectious, ASA, priority-like urgency, procedure and diabetic/
paediatric metadata, while shared `Case` has none of those except procedure
absent and urgency absent. C therefore attaches C-visible metadata only to
`Case` dynamic attributes in `b_adapter.load_cases`.

### Rule differential verdict

| Rule / area | Verdict | Exact difference and concrete disagreement |
|---|---|---|
| Theatre overlap | SAME | Both use half-open intervals through `overlaps(s1,e1,s2,e2)`. A case ending 09:00 and one starting 09:00 do not overlap. No disagreement. |
| Turnover | SAME, with one asymmetric implementation detail | B uses 30 normally, 45 after infectious, 60 in cardiac; precedence makes cardiac 60 even when infectious. C now calls B's function. Example 09:00-10:00 normal then 10:00-11:00: both require 10:30. |
| Turnover occupied both sides | SAME for placement boundaries | B extends both case windows with their turnover; C checks the gap and applies turnover on the earlier case and trial on the later case. Existing 09:00-10:00, trial 10:30: both allow; trial 10:00: both reject. |
| Overtime | SAME | B and C allow a case end exactly close+30 and reject close+31. Example close 17:00, start 16:30 duration 60 ends 17:30: allowed; start 16:31 duration 60 ends 17:31: rejected. |
| Opening/close | SAME | C reads `Theatre.open_min` and `Theatre.close_min`; B's `Scheduler.at(day, close_min)` reads the same field. No disagreement. |
| Slot grid | C-STRICTER | B `_best_slot` advances 15-minute steps. C fallback probes exact feasibility/feasibility-change boundaries. Example a slot at 09:07 could exist in C; B would test 09:00 then 09:15 and miss it. |
| Find-slot block/cutoff | C-STRICTER / KEEP | B horizon is caller-supplied days, does not accept removed case ID or surgeon-unavailable window and `_eligible`/`released` semantics differ from C's `can_place`. C's BR-12 fallback retains next two calendar dates, removal, specialty block and unavailable-window checks. |
| Overrun | WRAP | B takes `(sch, case_id, extra_min)` and returns displaced `SurgeryRequest` objects; C takes `LiveEvent` and `LiveState`, and the adapter returns a dict with OVERTIME/displaced IDs. B stores overtime as `sch.overtime[case_id] = minutes`. C logs `OVERTIME: case_id N minutes past close`. |

### Seam decisions

| Seam | Verdict | Reason |
|---|---|---|
| `turnover_minutes` | REPLACE / WRAP | C wrapper calls B's real `(Theatre, bool) -> int` and translates live infectious metadata. |
| `handle_overrun` | WRAP | C constructs an adapter Scheduler, calls B real overrun, copies mutations back, logs OVERTIME and reschedules displaced live cases. |
| `find_slot` | KEEP FALLBACK | B uses a 15-minute grid and cannot model C's exact surgeon-unavailable/exclude removed case contract. |
| `load_cases` | WRAP | C adapter translates command/Resources to B file paths and applies B estimates once. |
| `schedule_day` | WRAP | C adapter converts live `Case` objects to `SurgeryRequest`, calls B Scheduler, and returns placed `Case` objects. |
| `placement.py` fallbacks | KEEP C gate / WRAP turnover | A `check_resources` and C surgeon-unavailable remain mandatory. B canonical occupancy implementation requires a `Scheduler` object and is not a reusable C LiveState predicate, so C duplicate overlap/overtime logic remains the single gate and turnover is B-backed. |

### Baseline and integration test summary

- Before integration: `78 passed, 1 skipped`.
- After initial integration: `84 passed, 2 skipped` (new contract/differential tests included).
- Second run: `84 passed, 2 skipped`.
- Existing test change: `tests/test_determinism.py` now asserts the real
  overrun call shape `(event, state)` instead of `(event)`, because BR-08 live
  integration must provide C LiveState.  No assertion was weakened or deleted.
- Official `sample_data/official/` or `expected/` integration files were absent,
  so the official pair test skips with that reason.

### Requests to A/B

| File | Line | Suggested change |
|---|---|---|
| `ot_engine/scheduler.py` | 128 | `find_slot` should optionally accept an exact deadline, an excluded case ID, and an unavailable window or C LiveState contract. |
| `ot_engine/reports.py` | 4 / 38 | Export dynamic names `schedule_report(schedule, day)` and `utilisation_report(schedule, day)`, or provide a documented scheduler object contract for adapters. |
| `ot_engine/surgery_requests.py` | 151 | Preserve estimate state or add an explicit `durations_estimated` indicator so C does not duplicate or miss estimation. |
| `ot_engine/overrun.py` | 10 | Add a C-compatible event/LiveState entry point or a callback contract and document whether displaced cases are already rescheduled. |
| `ot_engine/models.py` | 50 | A/B should agree whether shared `Case` needs `infectious`, `asa`, `priority`, `procedure`, `diabetic`, `paediatric`, and `status` fields; C does not request a local edit. |
