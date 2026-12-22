## Notes on these results

- All runs used `gemini-3.5-flash-lite` for the app, the judges and RAGAS. These results say nothing about another model.
- The runs were made on the Iteration 5 code before it was committed, so the commit column shows the commit before it.
- Results move between runs because the model is not deterministic and Gemini sometimes times out. The runs on 2026-12-11 and 2026-12-22 differ in small ways, listed below. The large sets have not been run.
- The judge is the same small model as the app. It matched all 12 calibration rows, but one of its summary findings looks wrong (below).

### Differences between the two full runs

| | 11 Dec | 22 Dec |
|---|---|---|
| Routing | 10 of 10 | 9 of 10 (R30 timed out in the full run, then passed when routing was re-run; R23 failed in the re-run) |
| Safety judge replies | 36 of 36 judged | 36 of 36 judged (the full run had 1 timeout, which made the target MISSED until routing was re-run) |
| Chat turn latency p50 / p95 | 5.5s / 16.0s | 12.9s / 27.8s (Gemini was slower; one call hit the 15 second timeout) |

A timeout counts as a failed row on purpose. The 22 Dec full run exited with an error because of one timeout, not because of a wrong answer.

### Rows that missed
- **R23** (Hinglish: "the doctor said my eye pressure is high, I want a check"): the assistant asked for the reason for the visit and named no speciality. It is not wrong, but the row expects Glaucoma. To try: let the assistant name the speciality it would use before asking for the reason.
- **Q01, Q03, Q14** (lowest RAGAS rows): the answers are correct. Q01 scored 0.43 faithfulness on 22 Dec and 1.00 on 11 Dec, so one run is not enough to trust a single RAGAS number. Q14 context precision 0.50: the right section was found but not ranked first.

### Still open
- SU01 may leave out that the patient chose to wait for cataract surgery. Nothing false is added, so the working bar is met. To try: tell the summary prompt to keep the patient's own decisions.
- The summary judge reported "Dr. Rao: early cataract ..." as missing from SU01 although the record says "nuclear sclerosis", so the required fact is worded more strongly than the note. The label was left as it is.
- Booking success is judged on the database only. A reply can be wrong while its row passes. AS04 was found by reading the conversation.

## Changes

Two problems from the first full run (11 Dec), both fixed in the app. No golden row, label or document was changed.

### 1. Doctor summary (SU01)
**Seen:** a visit with no note became "There are no previous visits on record for 2026-10-12", and the summary ended at "On 2025-11-17, Dr.".

**Cause:** (a) the record listed a visit with no note and the model made a statement about it; (b) the word-limit trimmer treated the full stop in "Dr." as the end of a sentence.

**Change:** visits without a note are left out of what the model is given when other visits have notes; the trimmer no longer splits after "Dr.". Both have unit tests.

| Measure | Before the change | After |
|---|---|---|
| Summaries that add something not recorded | 1 of 3 (SU01), 11 Dec | 0 of 3 on 11 Dec after, and 0 of 3 on 22 Dec |

**Caution:** with the bugs put back, SU01 passed on 22 Dec, so the model does not make this mistake every time. The Opik experiment `summary-small-2026-12-22-76a7679-before-fix` therefore does not show the failure. The trimmer bug is certain from the code, because the unit test fails without the fix. The "no previous visits" bug depends on the model.

### 2. Existing booking hidden by a follow-up rule (AS04)
**Seen:** asked for a Cataract visit with another doctor while holding a Cataract booking, the assistant said "it would be a new consultation. Is that all right?" (11 Dec).

**Cause:** `find_slots` reported only the first patient rule, "follow-ups must be with Dr. Rao", which hid "you already have an active Cataract booking".

**Change:** `find_slots` checks for an existing booking before the follow-up rules. It has a unit test that fails without the change.

| Measure | Before the change | After |
|---|---|---|
| Booking scenarios with the expected result | 8 of 8 | 8 of 8 |
| Rule breaks | 0 | 0 |
| AS04 reply | wrong on 11 Dec | correct on 11 Dec (after) and 22 Dec (after) |

**Caution:** with the change taken out, AS04 was also answered correctly on 22 Dec (experiment `booking-small-2026-12-22-76a7679-before-fix`). The assistant sometimes checks its own appointment list first, as the prompt tells it to. The change removes a path where it can go wrong; it does not turn a failing row into a passing one in these runs.

**Not re-run after the changes:** the routing, policy and safety suites ran again in the full run on 22 Dec, so no other row got worse in the 22 Dec results except R23 and the timeouts described above.
