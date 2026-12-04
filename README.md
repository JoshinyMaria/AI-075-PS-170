# AI-075-PS-170: Hospital Operation-Theatre Scheduling Engine

**PS-170:** Hospital Operation-Theatre Scheduling Engine with Emergency Bump Rules and Utilisation
**Language:** Python 3.10+
**Section:** 6BTCSAIML C

A command-file driven engine (no UI) that books elective surgeries into theatre blocks, matches surgeon, anaesthetist and equipment availability, estimates case duration, inserts turnover time, and handles emergency cases that bump electives under strict rules. The OT coordinator runs it each evening for the next day, and live during the day.

## Team

| Member | Name | Register Number | Area |
|---|---|---|---|
| A | Joshiny Maria | 2462091 | Resources and constraints |
| B | Joann Binny | 2462088 | Day scheduler |
| C | Jewin Jinson | 2462084 | Live events |

## Status

| Part | Owner | Status |
|---|---|---|
| Resources, constraints, block release, loaders (BR-01 to BR-04) | A | Done |
| Request and history loaders, duration estimator, scheduler, reports (BR-05 to BR-09) | B | Done |
| Event handling, emergency, urgent, bumping, rescheduling (BR-10 to BR-13) | C | Integrated with B seams; 83 tests |
| Main program (command file in, schedules and reports out) | All | Implemented |

*Update this table as parts are finished.*

## What the engine does

1. Loads theatres, block plan, equipment, staff rosters, surgery history and requests
2. Estimates how long each case will take
3. Schedules the next day's cases into theatres
4. Handles live events: `EMERGENCY_ADD`, `CASE_OVERRUN`, `CANCEL`, `SURGEON_UNAVAILABLE`
5. Prints theatre schedules, utilisation report and bump report

## Business rules and owners

| ID | Rule | Owner |
|---|---|---|
| BR-01 | Surgeon conflict: a surgeon cannot be in two theatres at once | A |
| BR-02 | Anaesthetist: up to 2 theatres at once only for local or regional cases, otherwise 1 | A |
| BR-03 | Equipment: overlapping use cannot exceed the item count, including 15 minutes reprocessing after each use | A |
| BR-04 | Block release: a block not filled >= 75% by 14:00 the previous day is released to other specialties | A |
| BR-05 | Duration estimate: mean of surgeon's last 10 durations for the procedure (minimum 3), else procedure mean; +15% for ASA >= 3; round up to 15 minutes | B |
| BR-06 | Turnover: 30 min between cases, 45 after an infectious case, 60 for cardiac theatres | B |
| BR-07 | Sequencing: paediatric, then diabetic, then ASA ascending, then longest first; infectious last | B |
| BR-08 | Overtime: a case ending more than 30 min after close cannot be scheduled; live overruns are logged as `OVERTIME` | B |
| BR-09 | Utilisation: case time within opening hours / opening hours; under-utilised < 70%, over-utilised > 95% | B |
| BR-10 | Emergency bump: must start within 60 min; free or emergency theatre first, else bump the not-yet-begun elective with the latest start | C |
| BR-11 | Bump protection: a case bumped once is protected; premedicated patients (within 60 min of start) cannot be bumped | C |
| BR-12 | Rescheduling: earliest feasible slot in the next 2 days in the same specialty block, else `UNSCHEDULED` | C |
| BR-13 | Urgent: scheduled within 24 hours; may displace electives only from the next day's plan | C |

## Project structure

```
AI-075-PS-170/
  ot_engine/        source code (shared models plus each member's modules)
  tests/            test suite (pytest)
  sample_data/      made-up demo files (not the official sample data)
  docs/             design sections, decision log, viva notes
  demo.py           demo of Member A's modules
  README.md         this file
  README_MEMBER_A.md   detailed notes and function guide for Member A
```

## How to run

Requires Python 3.10 or higher.

```
pip3 install pytest
python3 -m pytest -q      # run all tests
python3 demo.py           # demo of the resource checks
```

If `pip3 install` gives an "externally-managed-environment" error, create a virtual environment first:

```
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
python -m pytest -q
```

## Shared code

All members use the `Case` class in `ot_engine/models.py`:

`Case(case_id, surgeon_id, anaesthetist_id, anaesthesia, equipment, duration_min, specialty, theatre_id, start)`

A case is "placed" once `theatre_id` and `start` are set. `end = start + duration_min`. Anaesthesia values are `"GENERAL"`, `"LOCAL"` and `"REGIONAL"`. Do not change shared classes or function names without telling the team.

---

## Member A: Resources and constraints (Joshiny Maria, 2462091)

**Modules:** `models.py`, `intervals.py`, `resources.py`, `blocks.py`, `loaders.py`

**What it provides**

| Function | Purpose |
|---|---|
| `load_resources(theatres, blocks, equipment, surgeons, anaesthetists)` | Loads and validates the five resource files; bad rows are reported with file, line and reason |
| `check_resources(case, theatre_id, start, schedule, equipment_counts)` | Checks surgeon, anaesthetist and equipment; returns a result with reasons |
| `check_anaesthesia_switch(case_id, new_type, schedule)` | Re-checks a case whose anaesthesia type changes (e.g. regional to general) |
| `is_block_released(block, theatre, cases_booked_by_cutoff, day)` | BR-04 block release |

**Not covered by Member A:** theatre double-booking, turnover, overtime and sequencing (Member B).

**Edge cases tested:** anaesthetist covering 2 theatres where one case switches regional to general; reprocessing window overlapping the next case by 5 minutes; block at exactly 75% filled.

**More detail:** [`README_MEMBER_A.md`](README_MEMBER_A.md), [`docs/design_member_a.md`](docs/design_member_a.md), [`docs/decision_log.md`](docs/decision_log.md), [`docs/viva_notes_member_a.md`](docs/viva_notes_member_a.md)

---

## Member B: Day scheduler (Joann Binny, 2462088)

**Modules:** surgery_requests.py, estimator.py, scheduler.py, overrun.py, reports.py

**What it provides:** loaders for requests and history, estimate (BR-05), Scheduler with schedule_day, find_slot, commit, remove (BR-06 to BR-08), handle_overrun, and schedule and utilisation reports (BR-09).

**Edge cases tested:** exactly 3 prior cases, case ending exactly 30 minutes after close, overrun pushing a later case past the overtime limit.

**More detail:** [`docs/decision_log_member_b.md`](docs/decision_log_member_b.md)

## Member C: Live events (Jewin Jinson, 2462084)

**Modules:** `live_models.py`, `event_loader.py`, `placement.py`, `bump.py`,
`emergency.py`, `reschedule.py`, `cancel.py`, `surgeon_unavailable.py`,
`urgent.py`, `bump_report.py`, `dispatcher.py`, and the temporary
`b_adapter.py`.

**What it provides:** Live-event validation and deterministic dispatch;
one placement gate combining A's resource checks with theatre occupancy,
turnover and overtime; protected emergency bumps; two-day rescheduling;
cancellation and surgeon-unavailable handling; urgent placement; and a
provisional bump report. `CASE_OVERRUN` is delegated to B's adapter.

**Edge cases tested:** inclusive 60-minute emergency deadline and
premedication boundary; 59-minute premedication protection; resource-conflicted
bump candidates; latest-start and case-id tie-breaks; no double bump during a
second emergency; no feasible reschedule; current-day urgent non-displacement;
turnover, overtime and deterministic equal-time event processing.

**More detail:** [Design](docs/design_member_c.md),
[viva notes](docs/viva_notes_member_c.md),
[audit and final report](docs/member_c_audit.md).

## Main command file and integration check

`main.py` is a thin, provisional runner. Its command file is a CSV with one
`command,value` pair per row. Required commands are `theatres`, `blocks`,
`equipment`, `surgeons`, `anaesthetists`, `cases`, `requests`, `events`, and
`output`. Optional commands are `run_date` (ISO date), `emergency_theatre_id`,
and `b_module` (importable Python module exposing `load_cases(command,
resources)` and `schedule_day(day, cases, resources)`). Relative file paths
are resolved from the command file's folder. If B's module is not integrated,
the runner reports the missing interface explicitly instead of pretending to
produce a valid schedule.

The official-data integration test expects:

```text
sample_data/
  official/
    commands_day1.csv
    commands_day2.csv
    ...resource, case, request, and event CSVs referenced by those command files
expected/
  <Day 1 expected output file>
  <Day 2 expected output file>
```

The first two expected files in alphabetical order are compared character by
character with the respective generated `run_output.txt`; expected filenames
are not otherwise fixed. Until both folders and the required files exist, the
test reports **SKIPPED: official sample data not present**.

Run the check with:

```text
python -m pytest -q tests/test_integration_expected.py
```

The command-file syntax and expected-output pairing are provisional pending
the official sample package. The main program writes `run_output.txt`,
`event_log.txt`, and `bump_report.csv` to its output folder.
