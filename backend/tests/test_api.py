"""End-to-end API checks: login, role isolation, slots, book/cancel/complete. Clock fixed at 2026-11-02 10:00."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Appointment


@pytest.fixture()
def client(session):  # `session` resets the DB with core data + seed appointments
    with TestClient(app) as c:
        yield c


def login(client, **body):
    r = client.post("/login", json=body)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_r1_asha_sees_five_doctors(client):
    login(client, role="patient", mobile="9000000001", name="Asha Verma")
    assert len(client.get("/doctors").json()) == 5


def test_wrong_name_rejected_and_new_mobile_creates_patient(client):
    assert client.post("/login", json={"role": "patient", "mobile": "9000000001", "name": "Nope"}).status_code == 401
    r = client.post("/login", json={"role": "patient", "mobile": "9111111111", "name": "New Person"})
    assert r.status_code == 200 and r.json()["patient_id"] == "P26"


def test_requires_login(client):
    assert client.get("/appointments").status_code == 401


def test_patient_isolation(client):
    p06 = login(client, role="patient", mobile="9000000006", name="Suresh Patil")
    # A105 belongs to P05: cancel refused, and not visible in the list.
    r = client.post("/appointments/A105/cancel", headers=p06)
    assert r.status_code == 403 and r.json()["reason_code"] == "NOT_YOUR_APPOINTMENT"
    assert all(a["patient_id"] == "P06" for a in client.get("/appointments", headers=p06).json())
    # Patient cannot use staff/doctor endpoints.
    assert client.get("/patients", headers=p06).status_code == 403
    assert client.post("/appointments/A101/complete", headers=p06).status_code == 403


def test_slots_and_booking_removes_slot(client):
    h = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    params = dict(doctor_id="D1", date="2026-11-04", speciality="Cataract", visit_type="new")
    slots = client.get("/slots", params=params, headers=h).json()["slots"]
    assert "09:00" in slots and "13:00" not in slots and "12:50" not in slots and "12:40" in slots
    body = dict(doctor_id="D1", speciality="Cataract", date="2026-11-04", start_time="09:00", visit_type="new", reason="Check-up")
    r = client.post("/appointments", json=body, headers=h)
    assert r.status_code == 201 and r.json()["end_time"] == "09:20"
    # Slot taken for everyone else (staff view for another patient).
    s = login(client, role="staff", name="Sam")
    slots2 = client.get("/slots", params={**params, "patient_id": "P20"}, headers=s).json()["slots"]
    assert "09:00" not in slots2 and "09:10" not in slots2 and "09:20" in slots2


def test_rao_no_thursday_morning_slots(client):
    h = login(client, role="staff", name="Sam")
    r = client.get("/slots", params=dict(doctor_id="D1", date="2026-11-05", speciality="Cataract"), headers=h).json()
    assert all(int(s[:2]) >= 14 for s in r["slots"])
    r = client.get("/slots", params=dict(doctor_id="D2", date="2026-11-05", speciality="Cataract"), headers=h).json()
    assert r["slots"] == [] and "not at the clinic" in r["message"]


def test_late_cancel_goes_to_staff_then_staff_cancels_then_slot_free(client):
    p03 = login(client, role="patient", mobile="9000000003", name="Lakshmi Nair")
    r = client.post("/appointments/A103/cancel", headers=p03)  # 11:00 today, now is 10:00
    assert r.status_code == 409 and r.json()["outcome"] == "to_staff"
    staff = login(client, role="staff", name="Sam")
    assert client.post("/appointments/A103/cancel", headers=staff).json()["status"] == "cancelled"
    # Slot is free again for someone else (11:00 today is already past at 10:00? no: 11:00 > 10:00)
    other = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    body = dict(doctor_id="D3", speciality="Retina", date="2026-11-02", start_time="11:00", visit_type="new", reason="Check-up")
    assert client.post("/appointments", json=body, headers=other).status_code == 201


def test_r2_follow_up_after_completion(client):
    p17 = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    body = dict(doctor_id="D1", speciality="Cataract", date="2026-11-04", start_time="09:00", visit_type="new", reason="Check-up")
    appt = client.post("/appointments", json=body, headers=p17).json()
    # Wrong doctor cannot complete it.
    iyer = login(client, role="doctor", doctor_id="D2")
    assert client.post(f"/appointments/{appt['id']}/complete", json={"note": "Seen"}, headers=iyer).status_code == 403
    rao = login(client, role="doctor", doctor_id="D1")
    assert client.post(f"/appointments/{appt['id']}/complete", json={"note": "Seen"}, headers=rao).json()["status"] == "completed"
    fu = dict(speciality="Cataract", date="2026-11-06", start_time="15:00", visit_type="follow_up", reason="Review")
    r = client.post("/appointments", json={**fu, "doctor_id": "D2"}, headers=p17)
    assert r.json()["reason_code"] == "FOLLOW_UP_DIFFERENT_DOCTOR"
    r = client.post("/appointments", json={**fu, "doctor_id": "D1"}, headers=p17)
    assert r.status_code == 201 and r.json()["end_time"] == "15:10"
    # Doctor only sees own schedule.
    assert {a["doctor_id"] for a in client.get("/appointments", headers=rao).json()} == {"D1"}


def test_staff_walk_in_creates_patient(client):
    staff = login(client, role="staff", name="Sam")
    body = dict(doctor_id="D3", speciality="Retina", date="2026-11-04", start_time="10:00",
                mobile="9222222222", name="Walk In", reason="Check-up")
    r = client.post("/appointments", json=body, headers=staff)
    assert r.status_code == 201 and r.json()["patient_name"] == "Walk In"


BOOKING = dict(doctor_id="D1", speciality="Cataract", date="2026-11-04", start_time="09:00", visit_type="new")


def test_reason_is_required_trimmed_and_limited(client):
    h = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    for extra, code in (({}, "REASON_REQUIRED"), ({"reason": "   "}, "REASON_REQUIRED"),
                        ({"reason": "x" * 301}, "REASON_TOO_LONG")):
        r = client.post("/appointments", json={**BOOKING, **extra}, headers=h)
        assert r.status_code == 422 and r.json()["reason_code"] == code and r.json()["message"]
    assert client.get("/appointments", headers=h).json() == []
    r = client.post("/appointments", json={**BOOKING, "reason": "  " + "x" * 300 + "  "}, headers=h)
    assert r.status_code == 201 and r.json()["reason"] == "x" * 300


def test_note_required_saved_and_never_returned(client, session):
    patient = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    appt = client.post("/appointments", json={**BOOKING, "reason": "Glare"}, headers=patient).json()
    rao = login(client, role="doctor", doctor_id="D1")
    url = f"/appointments/{appt['id']}/complete"
    for body in (None, {}, {"note": "  "}):
        r = client.post(url, json=body, headers=rao)
        assert r.status_code == 422 and r.json()["reason_code"] == "NOTE_REQUIRED"
    done = client.post(url, json={"note": "  Early cataract.  "}, headers=rao).json()
    assert done["status"] == "completed" and done["reason"] == "Glare"
    session.expire_all()
    assert session.get(Appointment, appt["id"]).doctor_note == "Early cataract."
    staff = login(client, role="staff", name="Sam")
    for who in (patient, rao, staff):
        assert all("doctor_note" not in a for a in client.get("/appointments", headers=who).json())


def test_urgent_hidden_from_patients_and_reason_private(client, session):
    patient = login(client, role="patient", mobile="9000000017", name="Divya Pillai")
    appt = client.post("/appointments", json={**BOOKING, "reason": "My private reason"}, headers=patient).json()
    row = session.get(Appointment, appt["id"])
    row.urgent = True
    session.add(row)
    session.commit()
    flags = lambda h: {a["id"]: a["urgent"] for a in client.get("/appointments", headers=h).json()}
    assert flags(patient)[appt["id"]] is False
    assert flags(login(client, role="staff", name="Sam"))[appt["id"]] is True
    assert flags(login(client, role="doctor", doctor_id="D1"))[appt["id"]] is True
    other = login(client, role="patient", mobile="9000000006", name="Suresh Patil")
    assert "My private reason" not in client.get("/appointments", headers=other).text
