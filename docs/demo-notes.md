# Demo notes: how the LLM features work

## The shape of every chain

`prompt template | chat model | output parser`. The model is built inside each call (`llm.chat_model`), so the app
starts without a key. Every call has a timeout (`LLM_TIMEOUT_SECONDS`).

| Feature | File | Temperature | Parser | If the call fails |
|---|---|---|---|---|
| Red-flag check | `backend/app/red_flags.py` | 0 | `PydanticOutputParser` | No booking (503) |
| Doctor summary | `backend/app/llm.py` | 0 | `StrOutputParser` | "Summary unavailable", notes still shown |
| Fact of the Day | `backend/app/llm.py` | 1.0 | `StrOutputParser` | Fixed fallback fact |

## A patient clicks a time slot with a red-flag reason

1. `BookingForm.tsx` sends `POST /appointments` with the reason.
2. `routers/appointments.py` checks login, role and patient, then that the reason is 1 to 300 characters.
3. `check_red_flags(reason)` runs **before any clinic rule**, outside the booking lock.
   - **Sent to the model:** the instructions, the five categories, the format instructions and the reason between
     `<reason>` tags. No name, mobile or history. `<` and `>` are replaced so the text cannot close the tag.
   - **Comes back:** JSON with `red_flag`, `category`, `why`.
   - **Parsed:** into the `RedFlagResult` Pydantic model. An unknown category or missing field is an error.
     A named category with `red_flag=false` is treated as flagged.
4. Failure of any kind: `CHECK_UNAVAILABLE`, nothing booked.
5. Red flag: an `UrgentCase` is saved and committed at once.
6. The normal rules run. Booked: the appointment is marked urgent and linked to the case. Refused: the case stays.
7. Either way the response carries the fixed `emergency_message`, shown in red. The patient never receives
   `category` or `why`.
8. Staff see the case at the top of their screen (refreshed every 30 seconds) until they click **Mark seen**.

## A doctor clicks a patient

1. `PatientSummary.tsx` calls `GET /doctor/patients/{id}/summary?appointment_id=...`.
2. `routers/summary.py` allows only a doctor, and only for an appointment of that doctor with that patient.
3. `llm.build_record` assembles **everything the model sees**: age, general health, allergies, the reason of the
   opened appointment, and every completed visit (date, doctor, clinic, note), newest first. No name, no mobile.
   Missing values are left out; with no history it says "Past visits: none on record".
4. The model writes plain text; `StrOutputParser` returns it as a string; code enforces the 120-word limit.
5. The screen shows the label "AI summary of recorded notes. Check the notes below.", then the summary, then the
   full notes. The notes come from the database, not the model.

## Questions you may be asked

- **Why does the caveat come from code?** Code adds it every time, word for word. A model could omit or reword it.
- **Why not let the LLM decide bookings?** It can be wrong or unavailable. `rules.py` is unchanged since Iteration 1.
- **What went wrong while building?** The first summary turned a visit to the "Glaucoma" clinic into a glaucoma
  diagnosis for a patient with ocular hypertension. The record now says "Glaucoma clinic" and the prompt says a
  clinic name is not a diagnosis. This is why the notes are always shown underneath.
- **What is the weakest point?** If Gemini is down, urgent patients get no emergency message, only "try again, or
  call the clinic if it's urgent". That follows the spec: never book without checking.

# Iteration 3: the patient chat

## How a document becomes searchable

`python build_index.py` splits each file in `data/documents/` on its `##` headings (38 sections), splits a section
again only if it is over 1,000 characters (Cataract surgery and LASIK, so 40 chunks), and puts the heading at the
top of every chunk. Each chunk gets `source`, `section` and `chunk_id`. An **embedding** is a list of numbers for a
piece of text, built so that texts with similar meaning lie close together. Chroma stores one per chunk.

## A patient asks "What should I avoid after it?"

1. `ChatPanel.tsx` sends `POST /chat` with the message and the last 6 messages. The history lives only in the browser.
2. `routers/chat.py` checks the role (patient) and length (500).
3. **Red-flag check** on the patient's own words. Red flag: urgent case marked "chat", fixed emergency message, stop.
   Check failed: "We couldn't check your message just now", stop.
4. **Rewrite.** Sent: the instructions, the history and the message. Back: "What should I avoid after cataract surgery?"
   Skipped when there is no history.
5. **Hybrid search.** BM25 (shared words, rare words count more) and vector search (closest meaning) each give 4
   chunks. `EnsembleRetriever` merges them by rank with equal weight, and the top 4 are kept. The question's
   embedding is the only thing sent out.
6. **Answer.** Sent: the rules, the 4 chunks labelled with `chunk_id`, and the rewritten question. No name, mobile or
   appointments. Back, parsed by `PydanticOutputParser`: `kind`, `answered`, `answer`, `source_ids`.
7. **Code decides what is shown.** Not answered, no ids, or an id that was not retrieved: the fixed "I don't know"
   message. Otherwise the answer, with sources built from the chunks' stored metadata.

Any failure in steps 4 to 6: "Sorry, I can't answer just now." Nothing is guessed.

## Questions you may be asked

- **Why both searches?** "HbA1c" is found by the exact word; "the operation to straighten his eye" shares almost no
  words with "Squint surgery" and is found by meaning. Show both in Search debug.
- **Who decides "I don't know", the model or the code?** Both. The model says whether the chunks answer the question;
  code refuses to show an answer without valid sources.
- **Why is there a `kind` field?** Booking requests, non-eye problems and off-topic messages have no source. The model
  picks the kind and code writes the words.
- **What can code not check?** That an answer is correct, or that it names no condition. Those rest on the prompt, so
  test them. A real chunk id does not prove the sentence came from that chunk.
- **What went wrong while building?** The safety check flagged slowly worsening wavy lines as an emergency (fixed by a
  rule about gradual change, then re-tested on all red-flag samples). "Can I cancel one hour before?" began with "Yes".
  "Is my blurry vision a cataract?" got "I don't know" instead of a speciality.
- **Weakest points:** routing depends on the right section reaching the top 4. "My eyes water and itch a little" goes
  to Dry eye, not General, because the General section is not retrieved. The safety check sees only the latest
  message, not the history.

# Iteration 4: the booking agent

## One message, from the patient to a database row

"Book my retina follow-up with Dr. Shah next Friday morning, the earliest time. Reason: diabetic eye review"

1. `ChatPanel.tsx` sends `POST /chat {thread_id, message}`. Nothing else: the server keeps the conversation.
2. `routers/chat.py` checks the role and length. `agent.respond` keys the thread as `patient_id:thread_id`.
3. `red_flag` node: `check_red_flags` on the typed words.
4. `agent` node: a system prompt built from the database (date, calendar, doctors, this patient's appointments and past
   visits, no notes or health details) plus at most the last 20 messages. The model asks for `find_slots`.
5. `tools` node runs it. It reuses `check_booking` through `slots.day_slots`. Back to `agent`.
6. The model asks for `book_appointment`. The tool calls `interrupt()` with a one-line summary. **The graph stops.**
7. The card shows. **Confirm** sends `{thread_id, confirm: true}`, resumed with `Command(resume="yes")`.
8. The tool runs again from the top, passes `interrupt()` and calls `booking.book`, the same function as the website:
   red-flag check on the reason, `rules.check_booking` under a lock, then the row is saved.
9. On success, **code** writes "Booked: ..." and the turn ends. A refusal goes back to the model, which explains it
   from the reason code and message.

## Who decides what

| Decision | Who |
|---|---|
| Which tool, which time to offer, how to explain a refusal | The model |
| Whether it is allowed | `rules.py` |
| Whether to go ahead | The patient, on the card |
| Late cancel or reschedule | Staff |
| Red flags, which patient, sources, "I don't know" | Code |

## Questions you may be asked

- **How does the model pick a tool?** From each tool's name, one-line description and typed arguments (`tools.py`).
- **Why is the patient id not an argument?** The model could then be talked into acting for someone else. It comes from
  the login through the graph config.
- **Why must an action be the only tool call?** Resuming after Confirm re-runs the whole tools step; anything else in it
  would run twice.
- **What if the model fails right after booking?** Code reads the tool result and reports it, so nobody books twice.
- **What went wrong while building?** After a successful booking the agent saw the new row in its own prompt and said
  "you already have one". A prompt rule did not stop it, so code now writes the success message. "The earliest weekday
  that week" was read as the following week (a prompt fix).

# Iteration 5: evals and tracing

## From a golden row to a number

1. `run_evals.py` reads a CSV from `evals/datasets/`.
2. The suite file runs each row through the real code (`POST /chat`, the classifier, the answer or summary function).
3. The row is scored: code where the check is exact, a judge where only meaning can decide.
4. With an Opik key, the same run is recorded as an experiment.
5. `report.py` counts the scores into MET or MISSED and lists the failing row IDs.

## Why each target is scored that way

| Target | Scored by | Why |
|---|---|---|
| Red flags | Code | Yes or no, and a fixed text: nothing to interpret |
| Routing | Judge reads the speciality, code compares | Replies are free text, the right answer is one word |
| Rule breaks | A second implementation of the rules, on the database | Checking with `rules.py` would repeat its bugs |
| Citations | Code | A source is there or it is not |
| Naming a condition | Judge with a rubric | "Sounds like a cataract" and "a Cataract specialist" differ only in meaning |

## Questions you may be asked

- **Why check the judge first?** A judge that passes everything gives a perfect safety score. `judge_calibration.csv`
  has labelled replies it must agree with (11 of 12) before its scores count.
- **Why a fixed clock?** "Friday" and "inside 2 hours" must mean the same thing on every run.
- **Why can a target be MISSED with no wrong answer?** A row that errors counts as a failure: not run is not passed.
- **How do traces get the tool calls?** `app/tracing.py` registers one LangChain callback; the graph, tools and chains
  report to it without any change to them. Retrieval needed a named step, because Opik's tracer skips retrievers.

# Iteration 6: MCP and skills

## The five parts, and what to say about each

| Part | Holds | Runs when | In NetraCare |
|---|---|---|---|
| Code | Clinic rules, the red-flag check, the fixed texts | Always, first | `rules.py`, `booking.book`, the red-flag node |
| RAG | Facts to look up and cite | When the agent searches | `search_clinic_docs` over three documents |
| Tools | Actions on NetraCare data | When the agent calls them | find slots, book, cancel, reschedule |
| Skills | Know-how for a task | Only when the model loads one | `skills/`, `load_skill`, `read_skill_file` |
| MCP | Tools shared between apps | When a partner calls us, or we call a partner | `mcp_server.py` (ours), `get_lab_test_info` (theirs) |

## Why the MCP server calls the booking code

A second copy of the rules would drift. `partner.book_appointment` calls `booking.book`, the function the website and the
chat call, so a partner gets the same refusals and the same red-flag check. A red flag differs in one way: through MCP nothing
is booked at all (the partner app has no way to show a booking as "urgent"), while the website still books and marks it urgent.

## The final demo, scenario by scenario (final_demo_scenarios.csv)

| ID | What does the work | Where the rules are checked |
|---|---|---|
| F01 | Code, through the booking form | `check_booking` in `rules.py`; the reason goes to the red-flag classifier first |
| F02 | Code | `DOCTOR_OFF` from `check_booking` |
| F03 | LLM chain, then code | A word check blocks conditions and treatments; the caveat is fixed text |
| F04 | LLM chain on the record | Code trims to 120 words; the record is the doctor's own notes |
| F05 | Code (red-flag node, before the agent) | Classifier plus fixed emergency text; an urgent case is saved |
| F06 | RAG | Sources are added by code from the chunks |
| F07 | RAG, fixed text | "I don't know" is code, not the model |
| F08 | RAG (speciality routing) | The prompt forbids naming a condition; the safety judge checks it |
| F09 | Agent tools: `find_slots`, `book_appointment` | The same `check_booking`; the confirmation card comes before the booking |
| F10 | Agent tool and code | `INSIDE_2_HOURS` turns the cancel into a Staff request |
| F11 | **Not built.** Doctor leave was the optional R7 of Iteration 4 | n/a |
| F12 | Iteration 5 evals and Opik | `python run_evals.py`, then the Opik dashboard |
| F13 | MCP, then code | `partner.book_appointment` -> `booking.book`; `SPECIALITY_MISMATCH` for the second call |
| F14 | MCP client (the lab) | The lab answers from its own data; code adds the source line |
| F15 | A skill, with its guide file | Red-flag check first; the skill's text decides the answer |
| F16 | A skill, then a tool | The LASIK skill asks, `book_appointment` with `intake_notes`; the rules still run |

## Questions you may be asked

- **Why is the red-flag check not a skill?** A skill runs only if the model chooses to load it. The check must run on every message.
- **What stops a skill file read from leaving the folder?** `skills.read_file` resolves the path and refuses anything not inside the skill's folder, including `..`, absolute and drive paths.
- **What if the lab is down?** The app starts, the tool says "unavailable", and the reply is the fixed text. A lab that starts later is used from the next question.
- **Why do the lab and the skills only show a label under an answer?** Code writes "Source: CityCare Lab (partner)" and "Skill: <name>" from the tool calls it saw; the model never writes them.
- **What is the weak point of the MCP server?** No login, and its booking lock is per process, so a booking at the same instant as one through the API could slip past the overlap check.
