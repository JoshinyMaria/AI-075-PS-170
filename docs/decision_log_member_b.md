# Decision Log: Member B

| ID | Date | Question | Decision | Reason | Decided by |
|---|---|---|---|---|---|
| B-01 | 2026-12-03 | What are the CSV columns for requests and history? | Assumed (see `surgery_requests.py`). Change `REQUEST_COLUMNS` and `HISTORY_COLUMNS` when the official files arrive in Week 2. | Official files not yet received. | Joann Binny |
| B-02 | 2026-12-03 | Does a request fit in Member A's `Case`? | No. `SurgeryRequest` holds the request fields (patient, urgency, ASA, paediatric, diabetic, infectious). `to_case()` builds the `Case` that A's checks use. | `Case` has no ASA or clinical flags, and shared classes are not changed without telling the team. | Joann Binny |
| B-03 | 2026-12-03 | How is a start time chosen? | Try every 15 minutes from opening. Pick the earliest start, then the lowest theatre id. | Fixed tie-break gives the same output every run. All durations and turnovers are multiples of 15. | Joann Binny |
| B-04 | 2026-12-03 | How does BR-04 block release work in a day plan? | Pass 1 places every case in its own specialty block. Blocks are then tested with `is_block_released` using the pass 1 cases. Pass 2 places leftover cases in released blocks. | Block fill needs the cases booked first. Treats all pass 1 cases as booked by 14:00 the previous day. To confirm. | Joann Binny |
| B-05 | 2026-12-03 | Can electives use the emergency theatre? | No. A block with specialty `EMERGENCY` is never eligible and never released. | It is reserved for BR-10. Without this it would look 0% filled and be released. | Joann Binny |
| B-06 | 2026-12-03 | A theatre has no block on that weekday? | Open to every specialty. | The problem statement is silent. To confirm. | Joann Binny |
| B-07 | 2026-12-03 | Who picks the anaesthetist? | The scheduler tries anaesthetists in id order and takes the first that passes `check_resources`. | Requests carry no anaesthetist, but the output needs staff per case. | Joann Binny |
| B-08 | 2026-12-03 | How is BR-07 ordered? | Infectious last. Then paediatric, then diabetic, then ASA ascending, then longest first, then case id. | Direct reading of the rule, case id as tie-break. | Joann Binny |
| B-09 | 2026-12-03 | Cardiac theatre after an infectious case? | The larger value applies (60). | 60 is already above 45. | Joann Binny |
| B-10 | 2026-12-03 | Case ending exactly 30 minutes after close? | Allowed. Only more than 30 minutes is rejected. | Rule says "exceeds ... by more than 30 minutes". | Joann Binny |
| B-11 | 2026-12-03 | Overrun pushes a later case past the limit? | The overrunning case is kept and logged `OVERTIME`. The later case is removed and returned for Member C to reschedule. A later case that fails `check_resources` at its shifted time is treated the same way. | Live overruns are allowed, but the 30-minute limit still protects later cases. To confirm. | Joann Binny |
| B-12 | 2026-12-03 | A case has no history for its procedure? | The case is rejected with a message. | There is nothing to estimate from. | Joann Binny |
| B-13 | 2026-12-03 | How is paediatric decided? | `paediatric` column, or `age` below 18 if an age column exists. | Column not in the brief. To confirm with the official files. | Joann Binny |
| B-14 | 2026-12-03 | How is utilisation counted? | Case minutes clipped to opening hours, over opening minutes. Turnover excluded. Under 70% and over 95% flagged using integer comparison. | BR-09. Integer comparison avoids rounding errors at the boundary. | Joann Binny |
