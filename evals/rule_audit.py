"""Check every upcoming appointment in a database against brief section 04.

Written apart from the app on purpose: it imports nothing from it, reads the database with sqlite3 and
the clinic's timetable from the data files, so a bug in the API cannot hide itself.

    python rule_audit.py           # audit the eval database
    python rule_audit.py --demo    # rebuild it, add a broken booking by hand, then audit
"""
import csv
import datetime as dt
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MINUTES = {"new": 20, "follow_up": 10}
SESSIONS = {"AM": (9 * 60, 13 * 60), "PM": (14 * 60, 18 * 60)}
WINDOW_DAYS = 30
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _csv(name: str) -> list[dict]:
    with open(ROOT / "data" / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _minutes(text: str) -> int:
    t = dt.time.fromisoformat(text)
    return t.hour * 60 + t.minute


def audit(db_path: Path, now: dt.datetime) -> list[str]:
    """One line for every rule an appointment breaks. Cancelled and earlier-dated visits are history."""
    opd = {(r["doctor_id"], r["day"], r["session"]) for r in _csv("weekly_schedule.csv") if r["status"] == "OPD"}
    covers = {r["doctor_id"]: {s.strip() for s in r["specialities"].split(";")} for r in _csv("doctors.csv")}
    holidays = {r["date"] for r in _csv("holidays.csv")}

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    rows = [dict(r) for r in connection.execute("SELECT * FROM appointment")]
    connection.close()

    today = now.date()
    current = [a for a in rows if a["status"] != "cancelled" and dt.date.fromisoformat(a["date"]) >= today]
    breaks = []
    for a in current:
        date = dt.date.fromisoformat(a["date"])
        start, end = _minutes(a["start_time"]), _minutes(a["end_time"])
        found = []
        if start % 10:
            found.append("does not start on a 10-minute mark")
        if end - start != MINUTES.get(a["visit_type"]):
            found.append(f"a {a['visit_type']} visit must last {MINUTES.get(a['visit_type'])} minutes")
        session = next((n for n, (s, e) in SESSIONS.items() if s <= start < e), None)
        if session is None:
            found.append("starts outside the clinic's sessions")
        elif end > SESSIONS[session][1]:
            found.append("ends after the session closes")
        if date.weekday() == 6:
            found.append("is on a Sunday")
        if a["date"] in holidays:
            found.append("is on a holiday")
        if date > today + dt.timedelta(days=WINDOW_DAYS):
            found.append(f"is more than {WINDOW_DAYS} days ahead")
        if session and date.weekday() < 6 and (a["doctor_id"], DAYS[date.weekday()], session) not in opd:
            found.append(f"doctor {a['doctor_id']} has no OPD on {date:%A} {session}")
        if a["speciality"] not in covers.get(a["doctor_id"], set()):
            found.append(f"doctor {a['doctor_id']} does not cover {a['speciality']}")
        for other in current:
            if (other["id"] > a["id"] and other["doctor_id"] == a["doctor_id"] and other["date"] == a["date"]
                    and _minutes(other["start_time"]) < end and _minutes(other["end_time"]) > start):
                found.append(f"overlaps {other['id']}")
            if (other["id"] > a["id"] and a["status"] == other["status"] == "booked"
                    and other["patient_id"] == a["patient_id"] and other["speciality"] == a["speciality"]):
                found.append(f"second active {a['speciality']} booking, with {other['id']}")
        if a["visit_type"] == "follow_up":
            seen = [v for v in rows if v["status"] == "completed" and v["id"] != a["id"]
                    and v["patient_id"] == a["patient_id"] and v["speciality"] == a["speciality"]
                    and (v["date"], v["start_time"]) < (a["date"], a["start_time"])]
            last = max(seen, key=lambda v: (v["date"], v["start_time"]), default=None)
            if last is None:
                found.append("follow-up without an earlier visit")
            elif last["doctor_id"] != a["doctor_id"]:
                found.append(f"follow-up must be with {last['doctor_id']}, who saw the patient last")
        breaks += [f"{a['id']}: {reason}" for reason in found]
    return breaks


if __name__ == "__main__":
    import env  # the eval database and clock

    if "--demo" in sys.argv:
        env.fresh_database()
        # By hand, around the API: Dr. Iyer (D2) is not at the clinic on Thursdays.
        with sqlite3.connect(env.DB_PATH) as db:
            db.execute(
                "INSERT INTO appointment (id, patient_id, doctor_id, speciality, visit_type, date, start_time,"
                " end_time, status, created_at, urgent) VALUES ('A999', 'P20', 'D2', 'Glaucoma', 'new',"
                " '2026-11-05', '10:00:00', '10:20:00', 'booked', '2026-11-02 10:00:00', 0)")
        db.close()
        print("Added A999: Dr. Iyer, Thursday 5 November 10:00")
    if not env.DB_PATH.exists():
        env.fresh_database()
    problems = audit(env.DB_PATH, dt.datetime.fromisoformat(env.NOW))
    print("\n".join(f"RULE BREAK {p}" for p in problems) or "No rule breaks.")
    sys.exit(1 if problems else 0)
