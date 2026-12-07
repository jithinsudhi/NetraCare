# NetraCare Iteration 2: prompts

## Before you start

1. Get `netracare-data-pack-02.zip` from your instructor and unzip it into `data/`.
2. Have an LLM API key ready (OpenAI, Anthropic, Gemini, Groq), or Ollama installed. Do not paste the key into the chat; you will put it in `backend/.env` yourself.
3. Save a copy of the project folder, so you can go back if a step goes wrong.
4. Optional: save the handout as `docs/NetraCare-Iteration-2.html`.

Run the prompts one at a time, in order. Check each result before sending the next.

---

## Prompt 0: plan only

```
Read SPEC.md (sections 13-22 are Iteration 2), the data pack 2 README and CSV headers in data/,
the backend in backend/app, the tests, and the frontend in frontend/src.
List anything unclear or anything in the data that disagrees with SPEC.md. Then give a short plan:
new columns and tables, the LLM modules and their three chains, new endpoints and screens.
Do not write code yet.
```

## Prompt 1: setup, data and schema (R1)

```
Do SPEC.md sections 13 and 14 only.
- Add .env to .gitignore, then create backend/.env.example with LLM_PROVIDER, LLM_MODEL,
  LLM_TIMEOUT_SECONDS and a blank API key. Do not create or read a real key.
- Add the dependencies, install them in backend/.venv and confirm LangChain imports on this Python.
- Add the new columns and tables, the add-missing-columns step, and load_pack2.
Then run the existing tests, and start the app twice to show that nothing is duplicated and
Asha Verma (P01) has 3 completed visits. Tell me which provider package you installed.
```

My provider and model are: `<fill in before sending>`

After this step, copy `backend/.env.example` to `backend/.env` and add your key.

## Prompt 2: reason and doctor notes (R2, R3)

```
Do SPEC.md section 15: the required appointment reason and doctor note, backend and frontend.
Keep rules.py unchanged. Make sure doctor_note is never returned to a patient.
Read frontend/AGENTS.md before touching the frontend.
Update the existing tests for the new required fields and run them.
```

## Prompt 3: Fact of the Day (R5)

```
Do SPEC.md section 17: the first chain in backend/app/llm.py, GET /fact-of-the-day and the card
with Refresh. The caveat comes from code. Handle timeout, API error and missing key with the
fallback fact. Show me the full prompt text.
Then call it 10 times, passing the previous fact each time, and show me all 10 facts.
```

Read all 10 yourself: no conditions to watch for, no treatments, no products, no repeats.

## Prompt 4: red-flag chain only (R4, part 1)

```
Write check_red_flags(text) in backend/app/red_flags.py as in SPEC.md section 16. Do not wire it
into booking yet. Show me the full prompt text.
Write a small script that runs it on the reasons in SPEC section 20 (checks 3, 4, 5) and on all
rows of data/reason_samples.csv, and prints expected vs actual and the category.
Tune the prompt until no red flag is missed. Do not copy sample sentences into the prompt just to
make rows pass. Report the final score, including every mismatch.
```

Read the prompt word by word. A missed red flag is a failure; a false alarm is acceptable but note it.

## Prompt 5: wire the check into booking (R4, part 2)

```
Wire check_red_flags into booking exactly in the order in SPEC.md section 16, add the urgent case
endpoints, the Staff urgent list with "Mark seen", the Urgent tag and the red emergency message.
Fake the check in the tests and add tests for: red flag + successful booking; red flag + refused
booking (urgent case still saved); check fails (no booking, 503); patient cannot read urgent cases
and never sees category or why. Run all tests.
```

## Prompt 6: doctor summary (R6)

```
Do SPEC.md section 18: the summary chain, the endpoint with its role and ownership checks, and the
doctor screen with the label and the full notes underneath. Show me the full prompt text and the
exact data sent to the model for P03.
Then generate summaries for P03, P15 and P20, and compare every sentence with the recorded data.
List anything added that is not recorded, and fix the prompt until there is nothing.
```

Check these against `past_visits.csv` yourself.

## Prompt 7: review

```
Review the code without changing it yet. Look for:
- any booking path that skips check_red_flags or rules.py
- any way a patient can get a doctor note, a summary, an urgent case or another patient's data
- any LLM call without a timeout or a failure path
- any patient-facing text from the LLM that could name a condition or suggest treatment
- the API key in any file that would be committed
Report findings with file and line, most serious first.
```

Then: `Fix the findings I agree with: <list them>. Run all tests again.`

## Prompt 8: checks and README

```
Go through SPEC.md section 20. Run what you can through the API and give me a table of pass/fail
with the actual response. Tell me which checks I must do by hand in the browser.
Update README.md: setup, API key, how to run, and the Iteration 2 features.
```

For check 15, remove the key from `backend/.env` yourself and restart the backend.

## Prompt 9: prepare to explain it

```
Explain step by step what happens (a) when a patient clicks a slot with a red-flag reason and
(b) when a doctor clicks a patient and a summary appears. For each, say what goes into the prompt,
what comes back, how it is parsed, where it is shown and what happens if the call fails.
```
