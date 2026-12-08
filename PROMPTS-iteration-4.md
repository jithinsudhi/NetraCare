# NetraCare Iteration 4: prompts

## Before you start

1. Put data pack 4 in `data/`. Copy its `clinic_policy_faq.md` over the old one.
2. Check `backend/.env` has your key. Do not paste the key into the chat.
3. Commit your work, so you can go back if a step goes wrong.

Run the prompts one at a time, in order. Check each result before sending the next.

---

## Prompt 0: plan only

```
Read the Iteration 4 handout, data/README-pack4.md, agent_scenarios.csv, SPEC.md and the code.
List anything unclear. Add an Iteration 4 part to SPEC.md: API changes, tools, the graph and the
confirmation card. Do not write app code yet.
```

## Prompt 1: finish the API (R1)

```
Rebuild the index. Do SPEC.md section 33: move book, cancel and reschedule into one module that the
endpoints call, add reschedule and Staff approvals. Keep rules.py unchanged. Add tests for: a refused
reschedule leaves the original exactly as it was; a late cancel waits for Staff; approve and reject;
a patient cannot use the Staff endpoints. Run all tests.
```

## Prompt 2: tools (R2)

```
Do SPEC.md section 34 in tools.py. The patient id comes from the graph config only. Show me each
tool's name, description and argument schema as the model sees them. Call each tool as a patient,
including one refusal and one appointment that belongs to someone else.
```

## Prompt 3: graph, prompt and memory (R3, R4)

```
Do SPEC.md section 35 in agent.py. Show me the full system prompt for Asha Verma and confirm it has
no doctor notes or health details. Print every tool call and result while trying the booking rows
in section 10 of the handout.
```

## Prompt 4: confirmation, red flags and sources (R5, R6)

```
Do SPEC.md sections 36 and 37: interrupt() in the action tools, POST /chat with thread_id and confirm,
the card with Confirm and No, the red-flag node and the sources. Read frontend/AGENTS.md first.
Add tests with a fake model: nothing changes before Confirm or after No; a typed message counts as No;
a red flag calls no tool; another patient cannot use the same thread_id.
```

## Prompt 5: scenarios

```
Write scripts/run_scenarios.py: on the fixed clock, a fresh database for each row of
agent_scenarios.csv, play the turns through POST /chat and check the database. Stay under the
free-tier rate limit. Run it, show every failure with its tool calls, and fix the prompt or the tool
descriptions. Do not copy scenario sentences into the prompt.
```

## Prompt 6: review

```
Review the code without changing it yet. Look for:
- any change to an appointment without Confirm, or any path around rules.py
- any way the model or a request can act for, or read, another patient
- doctor notes or health details reaching the model
- an answer or action when the red-flag check fails
- a failure that leaves the patient unsure whether something was booked
Report findings with file and line, most serious first.
```

Then: `Fix the findings I agree with: <list them>. Run all tests again.`

## Prompt 7: README and demo notes

```
Update README.md with how to run and what is new, and add a sketch of the graph. Add to
docs/demo-notes.md: one message followed from the patient to a database row, and who decides what.
Tell me which checks I must do by hand in the browser.
```
