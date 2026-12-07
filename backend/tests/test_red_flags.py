"""Red-flag check (R4): parsing, and its place in the booking flow. The model is faked."""
import json

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from sqlmodel import select

from app import llm, red_flags
from app.models import Appointment, UrgentCase
from app.red_flags import CheckUnavailable, RedFlagResult, check_red_flags  # the real function, bound before faking
from app.routers.appointments import CHECK_UNAVAILABLE_MESSAGE, EMERGENCY_MESSAGE
from test_api import BOOKING, client, login  # noqa: F401  (client is a fixture)

FLAGGED = RedFlagResult(red_flag=True, category="chemical_or_injury", why="Chemical in the eye")
SECRET_WORDS = ("chemical_or_injury", "Chemical in the eye")


def _model(monkeypatch, reply):
    monkeypatch.setattr(llm, "chat_model", lambda temperature: FakeListChatModel(responses=[reply]))


def _flag_everything(monkeypatch):
    monkeypatch.setattr(red_flags, "check_red_flags", lambda text: FLAGGED)


def _patient(client):
    return login(client, role="patient", mobile="9000000017", name="Divya Pillai")


def test_parses_reply_and_flags_contradictions(monkeypatch):
    reply = {"red_flag": False, "category": "curtain_or_shadow", "why": "x"}
    _model(monkeypatch, json.dumps(reply))
    assert check_red_flags("anything").red_flag is True
    _model(monkeypatch, json.dumps({**reply, "category": "none"}))
    assert check_red_flags("anything").red_flag is False


@pytest.mark.parametrize("reply", ["not json", '{"red_flag": true}', '{"red_flag": true, "category": "x", "why": "y"}'])
def test_unreadable_reply_raises(monkeypatch, reply):
    _model(monkeypatch, reply)
    with pytest.raises(CheckUnavailable):
        check_red_flags("anything")


def test_missing_model_raises():
    with pytest.raises(CheckUnavailable):
        check_red_flags("anything")  # conftest makes chat_model fail


def test_red_flag_and_successful_booking(client, session, monkeypatch):
    _flag_everything(monkeypatch)
    r = client.post("/appointments", json={**BOOKING, "reason": "Acid in eye"}, headers=_patient(client))
    assert r.status_code == 201 and r.json()["emergency_message"] == EMERGENCY_MESSAGE
    assert r.json()["urgent"] is False and not any(w in r.text for w in SECRET_WORDS)
    case = session.exec(select(UrgentCase)).one()
    assert case.appointment_id == r.json()["id"] and case.category == "chemical_or_injury"
    assert session.get(Appointment, r.json()["id"]).urgent is True


def test_red_flag_with_refused_booking_keeps_the_case(client, session, monkeypatch):
    _flag_everything(monkeypatch)
    thursday_am = {**BOOKING, "date": "2026-11-05", "reason": "Acid in eye"}  # Dr. Rao is in surgery
    r = client.post("/appointments", json=thursday_am, headers=_patient(client))
    assert r.json()["reason_code"] == "SURGERY_SESSION" and r.json()["emergency_message"] == EMERGENCY_MESSAGE
    assert not any(w in r.text for w in SECRET_WORDS)
    assert session.exec(select(UrgentCase)).one().appointment_id is None


def test_check_failure_books_nothing(client, session, monkeypatch):
    def fail(text):
        raise CheckUnavailable("down")

    monkeypatch.setattr(red_flags, "check_red_flags", fail)
    before = len(session.exec(select(Appointment)).all())
    r = client.post("/appointments", json={**BOOKING, "reason": "Check-up"}, headers=_patient(client))
    assert r.status_code == 503 and r.json()["reason_code"] == "CHECK_UNAVAILABLE"
    assert r.json()["message"] == CHECK_UNAVAILABLE_MESSAGE and "emergency_message" not in r.json()
    session.expire_all()
    assert len(session.exec(select(Appointment)).all()) == before and not session.exec(select(UrgentCase)).all()


def test_no_red_flag_has_no_emergency_message(client):
    r = client.post("/appointments", json={**BOOKING, "reason": "Check-up"}, headers=_patient(client))
    assert r.status_code == 201 and r.json()["emergency_message"] is None


def test_urgent_cases_are_staff_only_and_can_be_marked_seen(client, monkeypatch):
    _flag_everything(monkeypatch)
    patient = _patient(client)
    client.post("/appointments", json={**BOOKING, "reason": "Acid in eye"}, headers=patient)
    rao = login(client, role="doctor", doctor_id="D1")
    for who in (patient, rao):
        assert client.get("/urgent-cases", headers=who).status_code == 403
        assert client.post("/urgent-cases/1/seen", headers=who).status_code == 403
    staff = login(client, role="staff", name="Sam")
    [case] = client.get("/urgent-cases", headers=staff).json()
    assert case["patient_name"] == "Divya Pillai" and case["why"] == "Chemical in the eye"
    assert client.post(f"/urgent-cases/{case['id']}/seen", headers=staff).status_code == 200
    assert client.get("/urgent-cases", headers=staff).json() == []
    assert client.post("/urgent-cases/999/seen", headers=staff).status_code == 404
