"""Doctor summary (R6): access control, what goes into the prompt, and failure. The model is faked."""
import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app import llm, loader
from app.routers.summary import UNAVAILABLE
from test_api import client, login  # noqa: F401  (client is a fixture)


@pytest.fixture()
def booked(client, session):
    """Pack 2 history, plus Lakshmi (P03) booked with Dr. Iyer (D2)."""
    loader.load_pack2(session)
    staff = login(client, role="staff", name="Sam")
    for a in client.get("/appointments", headers=staff).json():  # clear seed bookings that would clash
        if a["status"] == "booked" and a["patient_id"] == "P03":
            client.post(f"/appointments/{a['id']}/cancel", headers=staff)
    r = client.post("/appointments", headers=staff, json=dict(
        patient_id="P03", doctor_id="D2", speciality="Glaucoma", visit_type="follow_up",
        date="2026-11-04", start_time="15:00", reason="Pressure check"))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _url(appointment_id, patient="P03"):
    return f"/doctor/patients/{patient}/summary?appointment_id={appointment_id}"


def test_summary_and_prompt_contents(client, booked, monkeypatch):
    records = []
    monkeypatch.setattr(llm, "doctor_summary", lambda record: records.append(record) or "A summary.")
    r = client.get(_url(booked), headers=login(client, role="doctor", doctor_id="D2")).json()
    assert r["summary"] == "A summary." and r["available"] is True
    dates = [v["date"] for v in r["visits"]]
    assert dates == sorted(dates, reverse=True) and any("latanoprost" in v["note"] for v in r["visits"] if v["note"])
    [record] = records
    assert "Allergies: Sulfa drugs" in record and "Reason for today's appointment: Pressure check" in record
    assert "Dr. Anand Rao" in record and "Age: 77" in record
    assert "Lakshmi" not in record and "9000000003" not in record


def test_notes_still_returned_when_the_model_fails(client, booked):
    r = client.get(_url(booked), headers=login(client, role="doctor", doctor_id="D2")).json()
    assert r["summary"] == UNAVAILABLE and r["available"] is False and r["visits"]


def test_only_the_treating_doctor(client, booked):
    patient = login(client, role="patient", mobile="9000000003", name="Lakshmi Nair")
    staff = login(client, role="staff", name="Sam")
    for who in (patient, staff):
        assert client.get(_url(booked), headers=who).status_code == 403
    assert client.get(_url(booked)).status_code == 401
    other = login(client, role="doctor", doctor_id="D4")
    assert client.get(_url(booked), headers=other).json()["reason_code"] == "NOT_YOUR_PATIENT"
    iyer = login(client, role="doctor", doctor_id="D2")
    assert client.get(_url(booked, patient="P01"), headers=iyer).status_code == 403
    assert client.get(_url("A999"), headers=iyer).status_code == 403


def test_record_leaves_out_missing_values_and_long_replies_are_cut(monkeypatch):
    record = llm.build_record(age=None, general_health="None recorded", allergies="None known",
                              todays_reason=None, visits=[])
    assert record == "Allergies: None known\nPast visits: none on record"
    reply = "word " * 100 + "end. " + "extra " * 50 + "tail."
    monkeypatch.setattr(llm, "chat_model", lambda temperature: FakeListChatModel(responses=[reply]))
    assert len(llm.doctor_summary(record).split()) <= llm.SUMMARY_MAX_WORDS


def test_a_visit_without_a_note_is_left_out_of_the_record_when_others_have_notes():
    visit = {"doctor": "Dr. Anand Rao", "speciality": "Cataract"}
    record = llm.build_record(age=68, general_health=None, allergies=None, todays_reason=None, visits=[
        {**visit, "date": "2026-10-12", "note": None}, {**visit, "date": "2026-08-10", "note": "Glare at night."},
    ])
    assert "2026-10-12" not in record and "2026-08-10" in record
    only = llm.build_record(age=68, general_health=None, allergies=None, todays_reason=None,
                            visits=[{**visit, "date": "2026-10-12", "note": None}])
    assert "2026-10-12" in only


def test_the_word_limit_does_not_cut_at_a_doctor_title():
    text = "Age 68. " + "On Monday Dr. Shah recorded a stable finding in both eyes. " * 3
    assert llm._limit_words(text, 20) == "Age 68. On Monday Dr. Shah recorded a stable finding in both eyes."
