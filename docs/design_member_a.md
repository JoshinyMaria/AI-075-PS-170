# Design Document: Member A section

**Project:** PS-170 Hospital Operation-Theatre Scheduling Engine
**Member A:** Joshiny Maria (2462091), 6BTCSAIML C
**Language:** Python 3.10+

## 1. Responsibility

Member A owns the resource layer that Member B (day scheduler) and Member C (live events) both depend on:

| Module | File | Purpose |
|---|---|---|
| Data models | `ot_engine/models.py` | Shared classes: `Theatre`, `Block`, `EquipmentItem`, `Surgeon`, `Anaesthetist`, `Case` |
| Interval helper | `ot_engine/intervals.py` | `overlaps`, `max_concurrency`, `clip` |
| Resource checks | `ot_engine/resources.py` | BR-01, BR-02, BR-03 and `check_resources` |
| Block release | `ot_engine/blocks.py` | BR-04 `is_block_released` |
| Loaders and validation | `ot_engine/loaders.py` | Theatre, block, equipment and roster files |

## 2. Business rules owned

| ID | Rule |
|---|---|
| BR-01 | A surgeon may not be in two theatres at once. |
| BR-02 | One anaesthetist may supervise up to 2 theatres at once, only when every overlapping case is under local or regional anaesthesia. Otherwise 1. |
| BR-03 | Each equipment item has a count. Overlapping cases may not exceed it, including 15 minutes of reprocessing after each use. |
| BR-04 | A specialty's block is released to other specialties if it is not filled at least 75% by 14:00 on the previous day. |

## 3. Design decisions

### 3.1 Time intervals
All times are `datetime` values. Intervals are **half-open** `[start, end)`: a case ending at 10:00 and another starting at 10:00 do not overlap. The single function `overlaps(s1, e1, s2, e2)` is `s1 < e2 and s2 < e1`, and every check uses it.

### 3.2 Shared `Case` object
One class represents both a request and a scheduled case. It becomes "placed" once `theatre_id` and `start` are set. `end = start + duration_min`, where `duration_min` is provided by Member B's estimator. `check_resources` works on a copy, so the caller's case is never changed.

### 3.3 Results explain themselves
Every check returns `CheckResult(ok, reasons)`. It is truthy when OK. On failure `reasons` lists the rule and the clashing case, for example `BR-03 C-arm count 1 exceeded; in use by C1 (OT4 09:00-10:00+15m)`. These messages feed the bump log, the decision log and debugging.

### 3.4 BR-01 surgeon check
Find placed cases of the same surgeon, excluding the case itself, whose window overlaps. Any hit fails.

### 3.5 BR-02 anaesthetist check
1. Find other placed cases with the same anaesthetist whose window overlaps the new case.
2. None: pass.
3. For each one, fail if either the new case or that case is not LOCAL or REGIONAL.
4. Clip all overlapping windows to the new case's window. If the peak number of simultaneous cases, including the new one, exceeds 2, fail.

`check_anaesthesia_switch(case_id, new_type, schedule)` handles the edge case where a regional case becomes general: it re-runs the check with the new type.

### 3.6 BR-03 equipment check (reprocessing)
For each item the case needs:
1. Extend the new case's window by 15 minutes after its end.
2. Extend every other case that uses the same item the same way.
3. Keep those whose extended windows overlap the new one.
4. Clip them to the new window and take the peak concurrency including the new case.
5. If the peak is above the item's count, fail.

Because both sides are extended, reprocessing is enforced in both directions: after an earlier case, and before a later one. A use ending at 10:00 blocks the item until 10:15, so a case starting at 10:10 fails and one starting at 10:15 passes.

### 3.7 `check_resources`
`check_resources(case, theatre_id, start, schedule, equipment_counts)` places a copy of the case and merges the surgeon, anaesthetist and equipment results. It does **not** check theatre double-booking, turnover, overtime or sequencing, which belong to Member B.

### 3.8 BR-04 block release
`fill = booked case minutes of that specialty in that theatre on that day / theatre opening minutes`. The block is released if `booked * 100 < 75 * opening_minutes`. Integer arithmetic avoids floating-point error at the boundary, so exactly 75% is **not** released. Only cases booked by the cutoff (14:00 the previous day) are passed in by the caller.

### 3.9 Loading and validation
Each loader returns `(records, errors)`. Bad rows are skipped and reported with the file name, line number and reason, so a bad record never crashes a run. Checks include missing columns, empty ids, duplicates, unknown theatre types, invalid or inverted opening hours, unknown theatres in the block plan, invalid weekdays, two blocks for one theatre and weekday, and counts below 1. `load_resources` combines all five files and collects every error.

## 4. Edge cases and tests

| Edge case | Test |
|---|---|
| Anaesthetist covering 2 theatres where one case switches from regional to general | `test_edge_regional_case_switches_to_general_while_covering_two_theatres` |
| Equipment reprocessing window overlapping the next case by 5 minutes | `test_edge_reprocessing_window_overlaps_next_case_by_5_minutes` |
| Block at exactly 75% filled at 14:00 | `test_edge_block_exactly_75_percent_is_not_released` |

Other tests: touching intervals, concurrency peak, surgeon clash and boundary, local or regional sharing, a third theatre rejected, equipment counts, reprocessing before a later case, unknown equipment, combined reasons, specialty and day filtering, valid files, bad rows and a missing file. Run all 16 with `python -m pytest -q`.

## 5. Interfaces provided to other members

| Function | Used by |
|---|---|
| `load_resources(theatres, blocks, equipment, surgeons, anaesthetists)` | B, C |
| `check_resources(case, theatre_id, start, schedule, equipment_counts)` | B, C |
| `check_anaesthesia_switch(case_id, new_type, schedule)` | B, C |
| `is_block_released(block, theatre, cases_booked_by_cutoff, day)` | B, C |

## 6. Known limits
- CSV column names are assumptions until the official sample files are available.
- Fill percentage uses case time only and the full theatre opening hours (see decision log, D-03).
