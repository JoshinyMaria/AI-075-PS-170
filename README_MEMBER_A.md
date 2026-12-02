# Member A: resources, constraints, block release (Joshiny Maria)

Run tests: `python -m pytest -q` (Python 3.10+). All 16 pass.

## What you can call (for Joann and Jewin)

```python
from ot_engine.models import Case, Theatre, Block, GENERAL, LOCAL, REGIONAL
from ot_engine.resources import check_resources, check_anaesthesia_switch
from ot_engine.blocks import is_block_released
from ot_engine.loaders import load_resources

res = load_resources(theatres_csv, blocks_csv, equipment_csv, surgeons_csv, anaesthetists_csv)
res.theatres, res.blocks, res.equipment_counts, res.surgeons, res.anaesthetists, res.errors

# Can this case run in theatre OT2 starting at `start`? `schedule` = all placed Cases so far.
result = check_resources(case, "OT2", start, schedule, res.equipment_counts)
if result:                 # truthy when OK
    ...
else:
    print(result.reasons)  # e.g. ["BR-03 C-arm count 1 exceeded; in use by C1 (OT1 09:00-10:00+15m)"]

# Regional case switches to general while anaesthetist covers a second theatre:
check_anaesthesia_switch(case_id, GENERAL, schedule)

# Block release (BR-04): pass only cases booked by 14:00 the previous day.
is_block_released(block, theatre, cases_booked_by_cutoff, day)   # True = released
```

## The `Case` object (shared by everyone)

`Case(case_id, surgeon_id, anaesthetist_id, anaesthesia, equipment, duration_min, specialty, theatre_id, start)`

- `duration_min` is set by Joann's estimator (BR-05). `end = start + duration_min`.
- A case is "placed" once `theatre_id` and `start` are set. `check_resources` copies the case, so your original is never changed.
- Anaesthesia values: `"GENERAL"`, `"LOCAL"`, `"REGIONAL"` (upper case).

## What check_resources does NOT do (Joann's job)

Theatre double-booking, turnover (BR-06), overtime (BR-08), sequencing.

## Rules as implemented (put these in the design document and decision log)

| Rule | Implementation |
|---|---|
| BR-01 | Surgeon cannot have two overlapping cases, in any theatre. |
| BR-02 | An anaesthetist can share only if every overlapping case is LOCAL or REGIONAL, and never more than 2 at once. |
| BR-03 | Each equipment use is blocked for case time + 15 min reprocessing. Overlapping uses of one item may not exceed its count. Checked in both directions, so reprocessing before a later case also counts. |
| BR-04 | Fill % = case minutes of that specialty in that theatre on the day / theatre opening minutes (720). Released if < 75%. Exactly 75% is not released. |

Intervals are half-open: a case ending at 10:00 and one starting at 10:00 do not overlap.

## Assumptions to confirm (decision log)

1. **CSV headers** in `loaders.py` are guessed. Change `COLUMNS` and the field names once the real files arrive in Week 2.
2. BR-04 fill uses **case time only** (no turnover) over the **full 12 hours**, and counts only cases booked by the cutoff.
3. Equipment reprocessing starts when the case ends, and is applied to every item the case used.

## Project layout

```
AI-075-PS-170/
  ot_engine/        models, intervals, resources (BR-01..03), blocks (BR-04), loaders
  tests/            16 tests (pytest)
  sample_data/      made-up demo files (NOT the official sample data)
  docs/             design_member_a.md, decision_log.md, viva_notes_member_a.md
  demo.py           python demo.py
  requirements.txt  .gitignore  pytest.ini
```
