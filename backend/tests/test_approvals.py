"""Iteration 4, R1: reschedule and Staff approvals. Clock fixed at 2026-11-02 10:00, seed appointments."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Appointment


@pytest.fixture()
def client(session):
    with TestClient(app) as c:
        yield c


def login(client, patient=None, **body):
    if patient:
        names = {3: "Lakshmi Nair", 5: "Priya Menon", 6: "Suresh Patil"}
        body = {"role": "patient", "mobile": f"90000000{patient:02d}", "name": names[patient]}
    return {"Authorization": f"Bearer {client.post('/login', json=body).json()['token']}"}


def staff(client):
    return login(client, role="staff", name="Sam")


def row(session, appointment_id):
    session.expire_all()
    return session.get(Appointment, appointment_id)


def move(client, headers, appointment_id, doctor="D2", date="2026-11-07", start="09:00"):
    return client.post(f"/appointments/{appointment_id}/reschedule", headers=headers,
                       json={"doctor_id": doctor, "date": date, "start_time": start})


def test_reschedule_cancels_old_and_books_new(client, session):
    r = move(client, login(client, 5), "A105")
    assert r.status_code == 200
    assert (r.json()["date"], r.json()["speciality"], r.json()["status"]) == ("2026-11-07", "Glaucoma", "booked")
    assert row(session, "A105").status == "cancelled"


def test_refused_reschedule_leaves_the_original(client, session):
    before = row(session, "A105").model_dump()
    r = move(client, login(client, 5), "A105", date="2026-11-05")  # Iyer is off on Thursdays
    assert r.json()["reason_code"] == "DOCTOR_OFF"
    assert row(session, "A105").model_dump() == before


def test_reschedule_may_overlap_its_own_old_time(client):
    assert move(client, login(client, 5), "A105", date="2026-11-04", start="10:10").status_code == 200


def test_cannot_reschedule_another_patients_appointment(client, session):
    r = move(client, login(client, 6), "A105")
    assert r.status_code == 403 and r.json()["reason_code"] == "NOT_YOUR_APPOINTMENT"
    assert row(session, "A105").status == "booked"


@pytest.mark.parametrize("decision,status", [("approve", "cancelled"), ("reject", "booked")])
def test_late_cancel_waits_for_staff(client, session, decision, status):
    p03 = login(client, 3)
    for _ in range(2):  # asking twice keeps one request
        r = client.post("/appointments/A103/cancel", headers=p03)
        assert (r.json()["outcome"], r.json()["reason_code"]) == ("to_staff", "INSIDE_2_HOURS")
    assert row(session, "A103").status == "booked"
    waiting = client.get("/staff/approvals", headers=staff(client)).json()
    assert len(waiting) == 1 and waiting[0]["appointment_id"] == "A103"
    mine = client.get("/appointments", headers=p03).json()
    assert [a["request"] for a in mine if a["id"] == "A103"] == ["Cancel request waiting for Staff"]
    url = f"/staff/approvals/{waiting[0]['id']}/{decision}"
    assert client.post(url, headers=staff(client)).status_code == 200
    assert row(session, "A103").status == status
    assert client.post(url, headers=staff(client)).json()["reason_code"] == "ALREADY_DECIDED"
    assert client.get("/staff/approvals", headers=staff(client)).json() == []


def test_late_reschedule_waits_then_moves(client, session):
    p03 = login(client, 3)
    r = move(client, p03, "A103", doctor="D3", date="2026-11-03", start="14:00")
    assert r.json()["outcome"] == "to_staff" and row(session, "A103").status == "booked"
    request = client.get("/staff/approvals", headers=staff(client)).json()[0]
    assert (request["action"], request["new_start"]) == ("reschedule", "14:00")
    assert client.post(f"/staff/approvals/{request['id']}/approve", headers=staff(client)).status_code == 200
    assert row(session, "A103").status == "cancelled"
    booked = [a for a in client.get("/appointments", headers=p03).json() if a["status"] == "booked"]
    assert [(a["date"], a["start_time"]) for a in booked] == [("2026-11-03", "14:00")]


def test_late_reschedule_that_breaks_a_rule_is_refused_at_once(client):
    r = move(client, login(client, 3), "A103", doctor="D1", date="2026-11-03", start="14:00")  # Rao: no Retina
    assert r.json()["reason_code"] == "SPECIALITY_MISMATCH"
    assert client.get("/staff/approvals", headers=staff(client)).json() == []


def test_request_drops_off_when_staff_cancel_directly(client):
    client.post("/appointments/A103/cancel", headers=login(client, 3))
    client.post("/appointments/A103/cancel", headers=staff(client))
    assert client.get("/staff/approvals", headers=staff(client)).json() == []


def test_only_staff_see_or_decide(client):
    for headers in (login(client, 3), login(client, role="doctor", doctor_id="D1")):
        assert client.get("/staff/approvals", headers=headers).status_code == 403
        assert client.post("/staff/approvals/1/approve", headers=headers).status_code == 403
