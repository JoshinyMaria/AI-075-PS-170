# Decision Log

## A-owned constraints

| ID | Date | Question | Decision | Implementation |
|---|---|---|---|---|
| D-01 | 2026-12-02 | Should touching case intervals overlap? | No. Use half-open `[start, end)` intervals. | `ot_engine/intervals.py: overlaps()` |
| D-02 | 2026-12-02 | Is reprocessing applied in both equipment directions? | Yes. Extend every equipment use by 15 minutes after its end. | `ot_engine/resources.py: check_equipment()` |
| D-03 | 2026-12-02 | How is block fill calculated for BR-04? | Sum case minutes for the specialty in the theatre, divided by full opening minutes; turnover is excluded. | `ot_engine/blocks.py: booked_minutes()` and `fill_percent()` |
| D-04 | 2026-12-02 | Is a block exactly 75% filled released? | No. Release only when fill is below 75%. | `ot_engine/blocks.py: is_block_released()` |
| D-05 | 2026-12-02 | How is the 75% comparison made? | Use integer arithmetic: `booked * 100 < 75 * opening_minutes`. | `ot_engine/blocks.py: is_block_released()` |
| D-06 | 2026-12-02 | Can one anaesthetist cover local, regional or general overlapping cases? | Sharing is allowed only when both overlapping cases are local or regional. | `ot_engine/resources.py: check_anaesthetist()` |
| D-07 | 2026-12-02 | How does an anaesthesia switch affect overlap checks? | Re-run anaesthetist checks with the new anaesthesia type. | `ot_engine/resources.py: check_anaesthesia_switch()` |
| D-08 | 2026-12-02 | Should failed constraint checks return only booleans? | No. Return `CheckResult` with rule-specific reasons. | `ot_engine/resources.py: CheckResult` and `check_resources()` |
| D-09 | 2026-12-02 | Should `check_resources` check theatre conflicts or overtime? | No. Theatre conflicts, turnover and overtime are separate placement concerns. | `ot_engine/resources.py: check_resources()` |
| D-10 | 2026-12-02 | What happens when a case names unknown equipment? | Reject it with an unknown-equipment reason. | `ot_engine/resources.py: check_equipment()` |
| D-11 | 2026-12-02 | How should bad resource rows be handled? | Skip bad rows and report file, line and reason; continue with valid rows. | `ot_engine/loaders.py: load_*()` |
| D-12 | 2026-12-02 | What resource CSV column names are used provisionally? | Use the assumed headers in `loaders.py` until official files arrive. | `ot_engine/loaders.py: COLUMNS` |
| D-13 | 2026-12-02 | Should anaesthetist checks include reprocessing or turnover? | No. Anaesthetist overlap checks use actual case windows only. | `ot_engine/resources.py: check_anaesthetist()` |

## Live-event and placement decisions

| ID | Date | Question | Decision | Implementation |
|---|---|---|---|---|
| C-01 | 2026-12-02 | Which theatre is tried first? | Try the configured emergency theatre first, then theatre IDs in ascending order. | `ot_engine/emergency.py: _theatre_order()` |
| C-02 | 2026-12-02 | Does exactly 60 minutes before start count as premedicated? | Yes. The premedication boundary is inclusive. | `ot_engine/bump.py: PREMEDICATION_WINDOW_MIN` |
| C-03 | 2026-12-02 | How is a bump theatre deemed suitable? | Remove the elective from a schedule copy and pass the incoming placement through `can_place` by the deadline. | `ot_engine/bump.py: select_bump()` |
| C-04 | 2026-12-02 | What happens if no slot or bump is feasible? | Set the incoming case to `UNSCHEDULED`, add it once to the unscheduled list and log the reason. | `ot_engine/emergency.py: handle_no_slot()` |
| C-05 | 2026-12-02 | Does surgeon unavailability count as a bump? | No. Queue affected cases for BR-12 without bump metadata. | `ot_engine/surgeon_unavailable.py: handle_surgeon_unavailable()` |
| C-06 | 2026-12-02 | How is the current day determined? | Use the naive event timestamp `.date()`; tomorrow is the next calendar date. | `ot_engine/reschedule.py` and `ot_engine/urgent.py` |
| C-07 | 2026-12-02 | Which event CSV fields are used provisionally? | Use `timestamp,type,case_id,surgeon_id,payload` with naive ISO date-times. | `ot_engine/event_loader.py: COLUMNS` and `validate_event()` |
| C-08 | 2026-12-02 | How are duplicate events detected? | Compare normalized timestamp, type, case ID, surgeon ID and payload. | `ot_engine/event_loader.py: load_events()` |
| C-09 | 2026-12-02 | How are equal-time events ordered? | Sort by timestamp, then file sequence, while retaining `seq` as the tie-break. | `ot_engine/event_loader.py: sort_events()` |
| C-10 | 2026-12-02 | Does “next 2 days” include the event date? | No. Search event date +1 and +2. | `ot_engine/reschedule.py: _find_next_slot()` |
| C-11 | 2026-12-02 | Does block release remove the original specialty's access? | No. Release permits other specialties to use the block; BR-12 still searches the case's specialty block. | `ot_engine/reschedule.py: _released_state()` |
| C-12 | 2026-12-02 | What bump-report format is used before official output exists? | Write a stable provisional CSV with event, emergency, bumped case, theatre, start and reschedule status columns. | `ot_engine/bump_report.py: BUMP_REPORT_COLUMNS` |
| C-13 | 2026-12-02 | How is infectious status represented without shared-class changes? | Prefer live overlay metadata, then an optional `case.infectious` attribute, otherwise false. | `ot_engine/b_adapter.py: is_infectious()` |
| C-14 | 2026-12-02 | What cutoff snapshot is passed to block-release checks? | Prefer `LiveState.cases_booked_by_cutoff`; otherwise use currently scheduled cases for that block date. | `ot_engine/reschedule.py: _released_state()` |
| C-15 | 2026-12-02 | How are offset-aware event timestamps handled? | Reject offset-aware timestamps; require naive local schedule/event date-times. | `ot_engine/dispatcher.py: handle_event()` |
| C-16 | 2026-12-02 | How should a no-bump urgent case be placed? | Search the earliest free slot within 24 hours, including tomorrow, then use ascending theatre ID for ties. | `ot_engine/urgent.py: schedule_urgent()` |
| C-17 | 2026-12-02 | How is a case determined to have begun? | Scheduled start at or before event time is begun; explicit `BEGUN` status also blocks action. | `ot_engine/bump.py` and `ot_engine/cancel.py` |
| C-18 | 2026-12-02 | What happens if an urgent case cannot be placed or displace an elective? | Set `UNSCHEDULED`, add it once to the unscheduled list and log no-slot outcome. | `ot_engine/urgent.py: schedule_urgent()` |
| C-19 | 2026-12-02 | How are final logs and collections made stable? | Sort logs, unscheduled IDs, schedules and bump records with explicit keys. | `ot_engine/dispatcher.py: run_all_events()` |
| C-20 | 2026-12-02 | What candidate start times are searched? | Probe event/opening time, case ends, reprocessing releases and turnover boundaries, without a fixed grid. | `ot_engine/placement.py: candidate_start_times()` |
| C-21 | 2026-12-02 | What status represents a case while rescheduling is in progress? | Keep `UNSCHEDULED` in public state and track pending work in `reschedule_queue`. | `ot_engine/reschedule.py: reschedule_case()` |
| C-22 | 2026-12-02 | How can shuffled equal-time input remain deterministic? | Preserve file order for execution and normalize final collections; conflicting events remain file-order-dependent. | `ot_engine/dispatcher.py: run_all_events()` |
| C-23 | 2026-12-02 | How is surgeon unavailability encoded provisionally? | Accept naive ISO start/end or date, plus JSON or `key=value` payloads. | `ot_engine/surgeon_unavailable.py: handle_surgeon_unavailable()` |
| C-24 | 2026-12-02 | How is urgent priority identified provisionally? | Read `priority=URGENT` from payload or existing live priority metadata. | `ot_engine/dispatcher.py: _is_urgent_add()` |
| C-25 | 2026-12-02 | How is explicit premedication time represented? | Store an optional datetime in live metadata; otherwise derive it from scheduled start and event time. | `ot_engine/live_models.py: LiveCaseInfo.premedication_timestamp` |
| C-26 | 2026-12-02 | What temporary B slot-search contract is used? | `find_slot(case, theatre_id, first, last, state) -> datetime | None`, wrapping C's exact-boundary search. | `ot_engine/b_adapter.py: find_slot()` |
| C-27 | 2026-12-02 | What command-file syntax is used provisionally? | Accept one CSV `command,value` pair per row and resolve relative paths from the command file. | `main.py: parse_command_file()` and `_resolve_command_paths()` |
| C-28 | 2026-12-02 | How are optional official Day-1/Day-2 outputs paired? | Use deterministic filenames in `sample_data/official/` and sort expected output files by name. | `tests/test_integration_expected.py` |