# Decision Log: Member A

| ID | Date | Question | Decision | Reason | Decided by |
|---|---|---|---|---|---|
| D-01 | 2026-12-02 | Should a case ending at 10:00 and another starting at 10:00 count as overlapping? | No. Intervals are half-open `[start, end)`. | Back-to-back cases are normal. Turnover and reprocessing are handled separately. | Joshiny Maria |
| D-02 | 2026-12-02 | Is reprocessing applied before a later case as well as after an earlier one? | Yes, both ways. Every use is extended by 15 minutes after its end before comparing. | Equipment used by the earlier case must be free for the whole reprocessing window. Checking one direction would miss clashes. | Joshiny Maria |
| D-03 | 2026-12-02 | How is block fill calculated for BR-04? | Case minutes of that specialty in that theatre on the day, over the theatre's full opening minutes. Turnover is not counted. Only cases booked by 14:00 the previous day are included. | The problem statement does not say. This follows the utilisation definition (case time over opening hours, turnover excluded). To be confirmed on the email thread. | Joshiny Maria |
| D-04 | 2026-12-02 | Is a block exactly 75% filled released? | No. Released only if fill is below 75%. | The rule says released "if not filled >= 75%". | Joshiny Maria |
| D-05 | 2026-12-02 | How is the 75% comparison done? | Integer arithmetic: `booked * 100 < 75 * opening_minutes`. | Avoids floating-point rounding errors at the boundary. | Joshiny Maria |
| D-06 | 2026-12-02 | Can an anaesthetist cover 2 theatres if one case is local and the other general? | No. Both overlapping cases must be local or regional. | The rule allows sharing only for local or regional anaesthesia. | Joshiny Maria |
| D-07 | 2026-12-02 | What happens when a regional case switches to general while its anaesthetist covers another theatre? | `check_anaesthesia_switch` re-runs the anaesthetist check with the new type and reports a conflict. | The rule is checked on the anaesthesia actually used. | Joshiny Maria |
| D-08 | 2026-12-02 | Should failed checks return only true or false? | No. They return a result with reasons that name the rule and the clashing case. | Needed for the bump log, debugging and the viva. | Joshiny Maria |
| D-09 | 2026-12-02 | Does `check_resources` check theatre double-booking, turnover or overtime? | No. Those belong to Member B. | Keeps module ownership clear. | Team plan |
| D-10 | 2026-12-02 | What if a case needs equipment that is not in the equipment file? | Reject with "unknown equipment". | An unknown item has no count, so availability cannot be shown. | Joshiny Maria |
| D-11 | 2026-12-02 | What should loaders do with a bad record? | Skip it and report file, line and reason. Never crash. | Validation is a marked component. Other records should still load. | Joshiny Maria |
| D-12 | 2026-12-02 | What are the CSV column names? | Assumed (see `loaders.py`). To be changed once the official sample files arrive in Week 2. | Official files not yet received. | Joshiny Maria |
| D-13 | 2026-12-02 | Should the anaesthetist check use reprocessing or turnover time? | No. Only actual case windows. | Anaesthetist supervision covers the case itself. | Joshiny Maria |
