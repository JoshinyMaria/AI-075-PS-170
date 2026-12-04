# Viva preparation: Member C — Live events

## How bump selection works

An emergency first checks the emergency theatre, then the remaining theatres
in theatre-id order. If no unoccupied feasible placement exists by the
inclusive deadline, the scheduler considers only future elective cases that
have not already been bumped and are not protected by premedication. For each
candidate it removes the case from a copy of the schedule and asks whether the
emergency can fit in that theatre by the deadline. The feasible case with the
latest scheduled start wins; ties use the lexicographically lowest `case_id`.
The original schedule is changed only after that candidate has been selected.

## Premedication boundary

`PREMEDICATION_WINDOW_MIN` is the single live-edit constant in `bump.py`.
Premedication means the interval from now to scheduled start is from zero
through the configured number of minutes, inclusive. Therefore 59 minutes
before start and exactly 60 minutes before start are protected. A case already
begun is separately rejected.

## Rescheduling and the second emergency

A bumped case is removed from the live slot, added to `reschedule_queue`, and
then searched into the earliest feasible same-specialty block on the next
calendar day or the day after that. The queue keeps an in-progress item at its
head during the search. If another event arrives during that call, the
in-progress case is not in the live schedule and cannot be selected as another
bump. The nested event may enqueue more work; the outer queue drain then
continues. If neither date has a feasible slot, the case is recorded as
`UNSCHEDULED`.

## Five small live-change walkthroughs

1. **Change the bump criterion:** edit the sort key in `candidate_bumps` in
   `bump.py`. For earliest-start-first, sort ascending by `case.start`; retain
   the explicit `case_id` tie-break and run `test_bump_selection.py`.
2. **Change premedication window:** change `PREMEDICATION_WINDOW_MIN` in
   `bump.py`. The `<=` comparison keeps the boundary inclusive; update the
   59-minute and exact-boundary assertions in `test_bump_selection.py`.
3. **Change the reschedule range:** change `range(2)` in `_find_next_slot` in
   `reschedule.py` to the required number of following dates. Update the
   no-slot and earliest-date tests in `test_reschedule.py`.
4. **Change the emergency deadline:** change `EMERGENCY_WINDOW_MIN` in
   `emergency.py`; `compute_deadline` is the only calculation point. Update
   exact-limit and one-minute-over tests in `test_emergency.py`.
5. **Change the tie-break:** change the final `item.case_id` element of the
   sort key in `candidate_bumps`. Update the tied-start assertion in
   `test_bump_selection.py` and keep the result deterministic.

After each edit, run `python -m pytest -q`.

## How C now calls Member B

`placement.can_place` remains the only C insertion gate. For turnover it calls
`b_adapter.turnover_minutes`, which wraps B's real
`turnover_minutes(theatre, previous_infectious)`. For `CASE_OVERRUN`,
`dispatcher.py` passes both event and LiveState to `b_adapter.handle_overrun`;
the adapter builds B's Scheduler view, calls B's real overrun function and
copies mutations back. `load_cases` and `schedule_day` are also wrapped, while
`find_slot` stays C-owned because B uses a 15-minute grid and no exact
surgeon-unavailable/excluded-case contract.

**Live-change example — swapping the turnover rule:** change B's
`turnover_minutes(theatre, previous_infectious)` in `scheduler.py`, then run
the differential tests. C's adapter automatically calls the new result, so
`placement.can_place` needs no new rule copy. If B changes 30/45/60 or
cardiac precedence, record the BR-06 difference in `member_c_audit.md` rather
than silently changing C's meaning.
