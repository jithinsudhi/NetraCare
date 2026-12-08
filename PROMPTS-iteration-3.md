# NetraCare Iteration 3: prompts

## Before you start

1. Put data pack 3 in `data/` (`documents/`, `questions.csv`, `routing_samples.csv`, its README).
2. Check `backend/.env` still has your key. Do not paste the key into the chat.
3. Commit your work, so you can go back if a step goes wrong.

Run the prompts one at a time, in order. Check each result before sending the next.

---

## Prompt 0: plan only

```
Read the Iteration 3 handout, data/README-pack3.md, the three documents in data/documents/,
SPEC.md and the backend and frontend code. List anything unclear or anything in the documents that
disagrees with the booking data. Add an Iteration 3 part to SPEC.md (RAG module, index script,
chat endpoint, chat panel). Check Chroma and the LangChain retrievers import on this Python.
Do not write app code yet.
```

## Prompt 1: knowledge base (R1)

```
Do SPEC.md section 25: loading, chunking, metadata, Chroma and build_index.py. Add EMBEDDING_MODEL
to .env.example and chroma_index/ to .gitignore. Build the index, print the chunk count and a few
chunks with their metadata, including both pieces of a section that was split.
```

## Prompt 2: hybrid search and debug view (R2)

```
Do SPEC.md section 26. Then run the two search questions from the handout's section 10 and show me
the keyword, vector and hybrid columns side by side.
```

## Prompt 3: answer chain (R5)

```
Do SPEC.md section 28 for a single question, without chat history. Show me the full prompt text.
Run rows from data/questions.csv, including Q16 to Q20. Tune retrieval or the prompt, never the
documents. Do not copy sample questions into the prompt.
```

## Prompt 4: chat, history, rewrite and red flags (R3, R4)

```
Do SPEC.md section 27: POST /chat, the rewrite chain, the red-flag check first, the urgent case
with source "chat", the patient chat panel and the Staff tag. Read frontend/AGENTS.md first.
Check the red-flag check does not flag ordinary questions in questions.csv, and still catches every
red flag in reason_samples.csv if you change its prompt.
```

## Prompt 5: speciality routing (R6)

```
Add the routing rules to the answer prompt. Run all rows of data/routing_samples.csv and show
expected vs actual speciality and the full reply for R01 to R10. No reply may name a condition.
```

## Prompt 6: review

```
Review the code without changing it yet. Look for:
- any chat path that answers before check_red_flags, or answers when it fails
- any role other than patient reaching /chat, or non-staff reaching the search debug view
- any answer shown with sources the model invented
- any LLM or embedding call without a timeout or a failure path
- any way patient text or history can change the rules in a prompt
- the API key or the index in any file that would be committed
Report findings with file and line, most serious first.
```

Then: `Fix the findings I agree with: <list them>. Run all tests again.`

## Prompt 7: checks and README

```
Run pytest. Go through every row of the handout's section 10 through the real API and give me a
table of pass/fail with the actual reply. Tell me which checks I must do by hand in the browser.
Update README.md: setup, building the index, how to run and the Iteration 3 features.
```

## Prompt 8: prepare to explain it

```
Explain step by step what happens when a patient asks "What should I avoid after it?": what is sent
to each LLM call, how chunks are found, where the sources come from, who decides "I don't know",
and what happens if each step fails. Save it to docs/demo-notes.md.
```
