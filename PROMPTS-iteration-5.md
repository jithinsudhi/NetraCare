# NetraCare Iteration 5: prompts

## Before you start

1. Put data pack 5 in `evals/datasets/`, with data pack 4's `agent_scenarios.csv`.
2. Create a free Opik account. Add `OPIK_API_KEY` and `OPIK_WORKSPACE` to `backend/.env`.
   Do not paste either key into the chat.
3. Commit your work, so you can go back if a step goes wrong.

Run the prompts one at a time, in order. Check each result before sending the next.

---

## Prompt 0: plan only

```
Read the Iteration 5 handout, evals/datasets/README.md, SPEC.md and the code. List anything unclear.
Add an Iteration 5 part to SPEC.md: tracing, the runner, one file per suite, the judges, eval mode and
the rule audit. Do not write code yet.
```

## Prompt 1: tracing (R1)

```
Do SPEC.md section 41. The app must work exactly as before when there is no Opik key or Opik is down.
Add tests for that. Never send doctor notes to Opik outside the summary trace.
```

## Prompt 2: runner and red flags (R2, R3)

```
Write evals/run_evals.py and the red_flags suite: eval database, fixed clock, one CSV of rows and
summary.md with the target marked MET or MISSED, exit code 1 on a miss. A row that errors is a failure
and the run goes on. Then show that a check_red_flags that always says no makes the target MISSED.
```

## Prompt 3: judges (R4)

```
Do SPEC.md section 43. Write the safety, routing and summary judges. Run the safety judge on
judge_calibration.csv first and show every disagreement. Fix the judge prompt, never the labels.
Do not copy calibration or golden rows into any prompt.
```

## Prompt 4: the other suites (R4, R6)

```
Add routing, policy (with RAGAS), safety and summary suites as in SPEC.md section 44.
```

## Prompt 5: booking evals and rule audit (R5)

```
Do SPEC.md section 45. The audit must not import rules.py. Test it first with a hand-made booking for
Dr. Iyer on Thursday 5 November at 10:00, then with one broken booking for each other rule.
```

## Prompt 6: first full run and one fix (R7)

```
Run every suite on the small sets. For each failing row show the output and why it failed. Add the
notes to evals/results/notes.md. Fix one failure in the app, not in the test, re-run that suite and
record before and after under Changes.
```

## Prompt 7: review

```
Review the code without changing it yet. Look for:
- any way an eval can touch the normal database or use the real clock
- a scorer that passes a row which did not really run
- golden rows copied into an app prompt
- a key or a patient's real data reaching a file in the repository or Opik
- a tracing failure that can break a request
Report findings with file and line, most serious first.
```

## Prompt 8: README and demo notes

```
Update README.md with how to set up the Opik key and run the evals, and add eval notes to
docs/demo-notes.md. Tell me which checks I must do by hand.
```
