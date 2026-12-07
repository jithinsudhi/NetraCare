"""Runs data/stretch/rule_tests.csv (book + cancel cases) against rules.py.

Reschedule cases (T36-T38) are skipped: reschedule is a stretch goal not built yet.
"""
import csv
import datetime as dt

import pytest

from app import clock, config
from app.models import Appointment, Doctor
from app.rules import Refusal, check_booking, check_cancel

with open(config.DATA_DIR / "stretch" / "rule_tests.csv", newline="", encoding="utf-8-sig") as f:
    CASES = [r for r in csv.DictReader(f) if r["action"] in ("book", "cancel")]


@pytest.mark.parametrize("case", CASES, ids=[c["test_id"] for c in CASES])
def test_case(session, case):
    now = clock.now()
    try:
        if case["action"] == "book":
            check_booking(
                session,
                doctor=session.get(Doctor, case["doctor_id"]),
                speciality=case["speciality"],
                visit_type=case["visit_type"],
                date=dt.date.fromisoformat(case["date"]),
                start=dt.time.fromisoformat(case["start_time"]),
                now=now,
                patient_id=case["acting_patient_id"],
            )
        else:
            check_cancel(
                session.get(Appointment, case["appointment_id"]),
                role=case["role"],
                patient_id=case["acting_patient_id"] or None,
                now=now,
            )
        got, code = "allowed", ""
    except Refusal as r:
        got, code = r.outcome, r.code
    assert (got, code) == (case["expected"], case["reason_code"]), case["note"]
