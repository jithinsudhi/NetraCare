<<<<<<< HEAD
# NetraCare (Iteration 1)

Booking website for a fictional eye clinic. All data is synthetic. See [SPEC.md](SPEC.md) for the plan and rules.

## Run the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. On startup the app creates `backend/netracare.db` and loads the CSVs in `data/` (safe to repeat; appointments are never touched).

Log in via `POST /login`, copy the `token`, click **Authorize** in `/docs` and paste it.
Try: `{"role":"patient","mobile":"9000000001","name":"Asha Verma"}`.

## Run the tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use a fixed clock (2 Nov 2026, 10:00) and the 35 book/cancel cases from `data/stretch/rule_tests.csv`.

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
=======
# NetraCare
Eye Clinic
>>>>>>> 290e46399afe123d2a0d5aa47f35879ccdcefcb8
