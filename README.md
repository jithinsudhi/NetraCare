# NetraCare

Booking website for a fictional eye clinic. All data is synthetic. See [SPEC.md](SPEC.md) for the plan and rules.

## What it does

- **Booking** for patients and Staff; every clinic rule is checked in the backend (`backend/app/rules.py`).
- **Red-flag check** on every booking reason. An urgent symptom shows an emergency message and raises a case at the top of the Staff view.
- **Fact of the Day** on the patient screen.
- **Doctor screen**: month calendar, a required note to complete a visit, and an AI summary of a patient's recorded notes.
- **Booking agent** (patient chat): finds free times and books, cancels and reschedules after you press Confirm; answers from the clinic documents with sources, or "I don't know"; runs the red-flag check on every message.
- **Late changes**: a patient's cancel or reschedule inside 2 hours waits for Staff to approve or reject.
- **Search debug** (Staff): what keyword, vector and hybrid search each find.

The LLM never decides whether a booking is allowed. The chat agent chooses tools and explains; `rules.py` decides, and
nothing changes until the patient confirms.

## Evals and tracing (Iteration 5)

### Opik (optional, free)

1. Create a free account at comet.com/opik and copy your API key.
2. Add to `backend/.env`: `OPIK_API_KEY=<your key>` and `OPIK_WORKSPACE=<your workspace name>`.
3. Restart the backend.

The running app then sends traces to the `netracare-dev` project (chat turns, red-flag checks, doctor summaries,
Fact of the Day) and eval runs go to `netracare-evals`. Keep both projects private: traces hold patient messages.
Without a key the app and the evals work as before, with no traces and no experiments.

### Install the eval packages

```powershell
cd backend
.venv\Scripts\activate
pip install -r requirements.txt -r ..\evals\requirements.txt
pip install --no-deps ragas==0.4.4     # see the note in evals\requirements.txt
python build_index.py                  # if you have not built the search index
```

### Run

With the same virtual environment, from the `evals` folder:

```powershell
cd ..\evals
python run_evals.py                     # six suites, small sets (about 20-30 minutes on the free tier)
python run_evals.py --suite red_flags   # one suite: red_flags, routing, policy, safety, summary, booking
python run_evals.py --large             # large sets
python run_evals.py --calibrate         # only check the safety judge (12 rows)
python rule_audit.py --demo             # a hand-made broken booking, caught by the audit
```

Results: [evals/results/summary.md](evals/results/summary.md), plus one CSV per suite (not committed). The command
exits with 1 if a target is missed. It uses its own database (`evals/eval.db`) with the clock fixed at
2 November 2026 10:00. `JUDGE_MODEL` and `EVAL_REQUESTS_PER_MINUTE` in `backend/.env` are optional.

## The agent graph

```mermaid
graph TD
    start([patient message]) --> red_flag
    red_flag -- "red flag, or check failed" --> stop([end])
    red_flag --> agent
    agent -- "asks for tools" --> tools
    tools --> agent
    agent -- "reply" --> stop
    tools -. "book / cancel / reschedule: interrupt(), wait for Confirm or No" .-> card([confirmation card])
    card -. "Command(resume)" .-> tools
```

- `red_flag`: code runs the safety check on every typed message.
- `agent`: the model, given today's date, a 30-day calendar and the patient's appointments and past visits.
- `tools`: search the documents, list doctors, find slots, my appointments, book, cancel, reschedule. They call the same
  functions as the website (`backend/app/booking.py`). The patient comes from the login, never from the model.

## Set up the API key (Gemini)

```powershell
cd backend
copy .env.example .env     # only if you don't have backend\.env yet: this overwrites it
```

Edit `backend/.env`:

```
LLM_PROVIDER=google_genai
LLM_MODEL=gemini-3.5-flash-lite
GOOGLE_API_KEY=<your key from Google AI Studio>
LLM_TIMEOUT_SECONDS=15
EMBEDDING_MODEL=models/gemini-embedding-001   # optional; this is the default
```

`.env` is listed in `.gitignore`; never put a key in `.env.example`. Restart the backend after editing.
Keep the timeout at 10 seconds or more (Gemini rejects shorter deadlines).

Without a key, or when the service fails, the app still runs: the fact card shows a fixed fact, the summary says
"Summary unavailable. See the notes below.", **booking is refused** because the reason cannot be checked, and the chat
does not answer.

Only the data packs are used. Never send real patient information to an LLM API.

## Build the chat index

Needed once before the chat can answer, and again when a document or `EMBEDDING_MODEL` changes. Restart the backend
afterwards.

```powershell
cd backend
python -m venv .venv                                    # first time only
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build_index.py
```

The index is saved in `backend/chroma_index/` (not committed).

## Run the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. On startup the app creates or upgrades `backend/netracare.db` and loads the CSVs in `data/`, including the past visits and patient profiles from data pack 2 (safe to repeat; existing appointments are never changed).

Log in via `POST /login`, copy the `token`, click **Authorize** in `/docs` and paste it.
Try: `{"role":"patient","mobile":"9000000001","name":"Asha Verma"}`.

## Run the tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use a fixed clock (2 Nov 2026, 10:00) and the 35 book/cancel cases from `data/stretch/rule_tests.csv`. The LLM is faked, so they need no key.

To measure the real red-flag check on the sample reasons (calls Gemini and uses quota):

```powershell
.\.venv\Scripts\python.exe scripts\check_samples.py
```

To run `questions.csv` and `routing_samples.csv` through the real chat (about 10 minutes, uses quota):

```powershell
.\.venv\Scripts\python.exe scripts\check_chat.py
```

To play the 24 booking scenarios, use the booking eval on the large set (see "Evals and tracing" above):
`python run_evals.py --suite booking --large` from the `evals` folder.

## Check Iteration 4 by hand

Rebuild the index first (the policy document changed). Use the table in section 10 of the Iteration 4 handout (plan:
[SPEC.md sections 31-38](SPEC.md); prompts: [PROMPTS-iteration-4.md](PROMPTS-iteration-4.md)). For the late-cancel
check outside clinic hours, set `NOW_OVERRIDE`. Chats are held in memory, so restarting the backend forgets them.
Doctor leave (R7, optional) is not built.

## Check Iteration 3 by hand

Use the table in section 10 of the Iteration 3 handout (plan: [SPEC.md sections 23-30](SPEC.md)). Log in as a patient
for the chat and as Staff for **Search debug** (bottom of the Staff screen). The prompts used to build it are in
[PROMPTS-iteration-3.md](PROMPTS-iteration-3.md).

## Check Iteration 2 by hand

Follow the table in [SPEC.md section 20](SPEC.md). A patient can have only one active booking per speciality, so use a
different patient for each red-flag reason. Notes for explaining the design are in [docs/demo-notes.md](docs/demo-notes.md).

## Known limits

- Login is deliberately simple (not secure): anyone can sign in as Staff or any doctor.
- The Gemini model sometimes times out; the user is asked to try again.
- The Gemini free tier allows 15 requests a minute and one chat message can use 3 to 8. Pause between messages in a demo.
- The agent can misread a request; always read the confirmation card. A card can still be refused by the rules.
- The Gemini free tier also has a daily limit (500 requests for this model). When it is used up, the chat does not
  answer and booking is refused until it resets.
- One message carries out at most one action.
- Chat sources prove which chunks the model named, not that every sentence is right. Naming no condition rests on the prompt.
- Routing can miss when the right section is not in the top 4 (for example mild watering and itching goes to Dry eye).
- Fact of the Day can state things inaccurately. A word check blocks conditions and treatments, not wrong facts.
- The doctor summary is AI-written; the recorded notes below it are the source of truth.

To set your own "now" for manual testing (for example the 2-hour cancel rule):
`$env:NOW_OVERRIDE="2026-11-02T10:00"` before starting uvicorn. Leave it unset for real time.

## Run the frontend

Next.js (App Router) + TypeScript + Tailwind CSS. Needs Node.js 20+. In a second terminal, with the backend running:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The public site has **Home**, **About us** and **Contact us** pages.
Click **Book / Log in** and sign in as a Patient (9000000001 / Asha Verma), Staff (any name) or Doctor (pick a name);
you land on `/portal`, which shows the booking tools for your role.
The site expects the API at http://127.0.0.1:8000; copy `.env.example` to `.env.local` and set `NEXT_PUBLIC_API_URL` to change it.

Frontend layout (`frontend/src`):

```
app/            routes: / (home), /about, /contact, /login, /portal
components/     header, footer, booking form, appointment table, portal/ (patient, staff, doctor panels)
lib/            api.ts (backend client), clinic.ts (clinic details), utils.ts
```
