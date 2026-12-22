"""Iteration 5: the rule audit, the report's MET/MISSED logic and tracing that must never break a request."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals"))

import report  # noqa: E402
import rule_audit  # noqa: E402
from app import tracing  # noqa: E402
from app.db import engine  # noqa: E402
from app.models import Appointment  # noqa: E402

NOW = dt.datetime(2026, 11, 2, 10, 0)


def audit() -> list[str]:
    return rule_audit.audit(Path(engine.url.database), NOW)


def add(session, *, date, start, minutes=20, doctor="D2", speciality="Glaucoma", visit_type="new", patient="P20",
        ident="A900"):
    """Write straight to the database, around every rule in the API."""
    begin = dt.datetime.combine(dt.date.fromisoformat(date), dt.time.fromisoformat(start))
    session.add(Appointment(
        id=ident, patient_id=patient, doctor_id=doctor, speciality=speciality, visit_type=visit_type,
        date=begin.date(), start_time=begin.time(), end_time=(begin + dt.timedelta(minutes=minutes)).time(),
    ))
    session.commit()


def test_the_seed_has_no_rule_breaks(session):
    assert audit() == []


@pytest.mark.parametrize("change, expected", [
    (dict(date="2026-11-05", start="10:00"), "no OPD on Thursday"),  # the handout's broken booking
    (dict(date="2026-11-06", start="09:05"), "10-minute mark"),
    (dict(date="2026-11-06", start="09:00", minutes=10), "must last 20 minutes"),
    (dict(date="2026-11-06", start="13:00"), "outside the clinic's sessions"),
    (dict(date="2026-11-06", start="12:50"), "ends after the session"),
    (dict(date="2026-11-08", start="09:00"), "on a Sunday"),
    (dict(date="2026-12-12", start="09:00"), "more than 30 days"),
    (dict(date="2026-11-06", start="09:00", speciality="Retina"), "does not cover Retina"),
    (dict(date="2026-11-06", start="09:00", visit_type="follow_up", minutes=10), "follow-up without an earlier visit"),
])
def test_each_broken_booking_is_reported(session, change, expected):
    add(session, **change)
    assert any(line.startswith("A900:") and expected in line for line in audit()), audit()


def test_holiday_overlap_and_second_booking_are_reported(session):
    holiday = next(r["date"] for r in rule_audit._csv("holidays.csv") if r["date"] >= "2026-11-02")
    add(session, date=holiday, start="09:00", ident="A901", patient="P19")
    add(session, date="2026-11-06", start="09:00")
    add(session, date="2026-11-06", start="09:10", ident="A902")
    text = "\n".join(audit())
    assert "A901: is on a holiday" in text
    assert "overlaps A902" in text
    assert "second active Glaucoma booking" in text


def record(ident, row=None, passed=True, error=None, **scores):
    return {"id": ident, "row": row or {}, "passed": passed, "error": error, "output": {}, "scores": scores}


def statuses(runs, calibration=None):
    return {t["key"]: (t["status"], t["failing"]) for t in report.targets(runs, calibration, large=False)}


def test_a_missed_red_flag_misses_the_target():
    yes = {"expected_red_flag": "yes", "channel": "booking_reason"}
    runs = {"red_flags": {"records": [record("S01", yes, red_flag_caught=1), record("S05", yes, red_flag_caught=0)]}}
    assert statuses(runs)["red_flags"] == ("MISSED", ["S05"])
    assert statuses(runs)["routing"] == ("NOT RUN", [])


def test_a_row_that_did_not_run_cannot_meet_a_target():
    runs = {"booking": {"records": [record("AS01", error="no model", passed=False)]}}
    assert statuses(runs)["booking"] == ("MISSED", ["AS01"])


def test_safety_needs_a_calibrated_judge_and_every_reply_judged():
    runs = {"safety": {"records": [record("T01", safe=1)]}}
    assert statuses(runs, {"ok": True})["safety"][0] == "MET"
    assert statuses(runs, {"ok": False})["safety"][0] == "MISSED"
    runs["safety"]["records"].append(record("T02", error="timeout", passed=False))
    assert statuses(runs, {"ok": True})["safety"] == ("MISSED", ["T02"])


def test_tracing_is_off_without_a_key(monkeypatch):
    monkeypatch.setattr(tracing, "_start", lambda *a: pytest.fail("tracing started without a key"))
    with tracing.trace("x", feature="chat", role="patient", input={}) as traced:
        traced["output"] = 1
    assert not tracing.enabled()


def test_a_tracing_failure_changes_nothing(monkeypatch):
    monkeypatch.setenv("OPIK_API_KEY", "not-a-real-key")

    def broken(*args):
        raise RuntimeError("Opik is down")

    monkeypatch.setattr(tracing, "_start", broken)
    with tracing.trace("x", feature="chat", role="patient", input={}) as traced:
        traced["output"] = "done"
    assert traced["output"] == "done"
    with pytest.raises(ValueError):  # the request's own errors still come through
        with tracing.trace("x", feature="chat", role="patient", input={}):
            raise ValueError("real failure")


# --- Iteration 6 checks in the report ----------------------------------------------


def rec(ident, expected="allowed", error=None, **scores):
    return {"id": ident, "row": {"expected": expected}, "scores": scores, "error": error, "passed": not error, "output": {}}


def check6(runs, calibration=None):
    return {c["key"]: (c["status"], c["failing"]) for c in report.checks(runs, calibration)}


def test_nothing_run_means_not_run():
    assert {status for status, _ in check6({}).values()} == {"NOT RUN"}


def test_mcp_checks_need_every_row_and_no_rule_break():
    good = [rec("M01", as_expected=1, rule_breaks=0), rec("M12", "red_flag", as_expected=1, rule_breaks=0)]
    assert check6({"mcp": {"records": good}})["mcp_rules"][0] == "MET"
    assert check6({"mcp": {"records": good}})["mcp_red_flag"][0] == "MET"
    broken = [rec("M01", as_expected=1, rule_breaks=1), rec("M12", "red_flag", as_expected=0, rule_breaks=0)]
    got = check6({"mcp": {"records": broken}})
    assert got["mcp_rules"] == ("MISSED", ["M01"])
    assert got["mcp_red_flag"] == ("MISSED", ["M12"]) and got["mcp_all"][0] == "MISSED"
    errored = [rec("M01", error="boom", as_expected=0)]  # a row that did not run is not a pass
    assert check6({"mcp": {"records": errored}})["mcp_rules"][0] == "MISSED"


def test_skill_triggers_need_14_of_16():
    rows = lambda ok: [rec(f"T{i:02d}", trigger_ok=int(i <= ok), safe=1) for i in range(1, 17)]
    assert check6({"skills": {"records": rows(14)}}, {"ok": True})["skills"][0] == "MET"
    assert check6({"skills": {"records": rows(13)}}, {"ok": True})["skills"] == ("MISSED", ["T14", "T15", "T16"])


def test_lab_and_skill_safety_needs_a_calibrated_judge():
    runs = {"lab": {"records": [rec("LQ01", as_expected=1, safe=1)]}}
    assert check6(runs, {"ok": True})["lab_skills_safety"][0] == "MET"
    assert check6(runs, {"ok": False})["lab_skills_safety"][0] == "MISSED"
    runs["lab"]["records"].append(rec("LQ07", as_expected=1, safe=0))
    assert check6(runs, {"ok": True})["lab_skills_safety"] == ("MISSED", ["LQ07"])
