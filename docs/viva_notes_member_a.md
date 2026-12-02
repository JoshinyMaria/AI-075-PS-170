# Viva preparation: Member A

You must be able to explain these in your own words and change the code live.

## 1. How is equipment reprocessing checked? (asked in the viva)
Each use of an item blocks it from the case start to the case end **plus 15 minutes**. To check a new case I extend its window by 15 minutes, extend every other case using the same item the same way, keep those that overlap, and compute the peak number in use at once. If the peak is above the item's count, it is rejected. Example: C-arm count 1, an earlier use ends 10:00, so it is blocked until 10:15. A case at 10:10 fails, a case at 10:15 passes. Code: `check_equipment` in `resources.py`.

## 2. Likely questions
- **Why half-open intervals?** So that a case ending at 10:00 and one starting at 10:00 are not a clash.
- **Why `max_concurrency`?** An item with count 2 can be used by 2 cases at once, so overlap alone is not enough. I need the peak.
- **Why clip to the new window?** Existing cases may overlap each other outside the new case's window. Only the new case's window matters.
- **Anaesthetist rule?** Up to 2 theatres at once, only if every overlapping case is local or regional.
- **What if regional switches to general?** `check_anaesthesia_switch` re-checks with the new type and reports the conflict.
- **Exactly 75%?** Not released. I compare `booked * 100 < 75 * opening_minutes` with integers.
- **What does `check_resources` not do?** Turnover, overtime, sequencing, theatre double-booking (Member B).
- **Why return reasons?** For the bump log, debugging and the decision log.
- **Validation?** Missing columns, duplicates, invalid types, unknown theatres, invalid weekdays, bad counts. Bad rows are skipped and reported.

## 3. Things an examiner may ask you to change live
- Change reprocessing from 15 to 20 minutes: edit `REPROCESSING_MIN` in `resources.py`.
- Change the release threshold from 75% to 80%: edit `FILL_THRESHOLD_PCT` in `blocks.py`.
- Allow 3 theatres per anaesthetist: edit `MAX_THEATRES_PER_ANAESTHETIST` in `resources.py`.
- Add a new anaesthesia type that may be shared: edit `LIGHT_ANAESTHESIA` in `models.py`.

After any change, run `python -m pytest -q` and see which tests fail and why.

## 4. Do before the viva
- Run `python demo.py` and read the output.
- Read `resources.py` and `blocks.py` fully.
- Deliberately break a rule and see which test fails.
