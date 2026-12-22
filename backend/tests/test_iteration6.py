"""Iteration 6: the MCP server's code, the skills loader, the partner lab and what the chat shows about them.

The model is scripted and the lab is faked: real tools, real rules, real database.
"""
import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from app import agent, lab, partner, red_flags, skills
from app.booking import EMERGENCY_MESSAGE
from app.main import app
from app.models import Appointment, Patient, UrgentCase
from tests.test_agent import ScriptedModel, login, say, script  # noqa: F401  (script monkeypatches the model)

NEXT_MON = "2026-11-16"  # the Monday after the Diwali holiday: "next Monday" as the data pack says


@pytest.fixture()
def client(session):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def thread(request):
    return "t-" + str(abs(hash(request.node.name)))


def book(**kw):
    args = dict(patient_name="Ravi Kumar", mobile="9000000010", speciality="Cataract", doctor_id="D1",
                date=NEXT_MON, start_time="10:00", reason="Distance vision getting misty")
    return partner.book_appointment(**{**args, **kw})


def flag(monkeypatch):
    monkeypatch.setattr(red_flags, "check_red_flags", lambda text: red_flags.RedFlagResult(
        red_flag=True, category="sudden_vision_loss", why="curtain"))


# --- The MCP server: same rules, same red-flag check ----------------------------


def test_the_two_tools_describe_themselves():
    import mcp_server

    tools = {t.name: t for t in mcp_server.mcp._tool_manager.list_tools()}
    assert set(tools) == {"find_slots", "book_appointment"}
    for tool in tools.values():
        assert len(tool.description) > 200
        for name, prop in tool.parameters["properties"].items():
            assert prop.get("description"), f"{tool.name}.{name} has no description"
    assert "30 days" in tools["book_appointment"].description or "30 days" in str(tools["book_appointment"].parameters)


def test_find_slots_lists_free_times_and_no_slots_is_not_an_error(session):
    found = partner.find_slots("Retina", NEXT_MON)
    assert found["status"] == "ok" and found["available"][0]["doctor_id"] == "D3"
    assert "09:00" in found["available"][0]["start_times"] and "14:00" in found["available"][0]["start_times"]
    none = partner.find_slots("Glaucoma", "2026-11-05")  # Dr. Iyer is off on Thursdays
    assert none["status"] == "none_free" and "Thursdays" in none["message"]


def test_a_booking_is_made_with_the_normal_rules_and_marked_mcp(session):
    out = book()
    assert out["status"] == "booked" and out["appointment"]["doctor_id"] == "D1"
    appt = session.get(Appointment, out["appointment"]["appointment_id"])
    assert appt.booked_via == "mcp" and appt.patient_id == "P10"
    assert "mobile" not in json.dumps(out) and "9000000010" not in json.dumps(out)  # no patient details come back


@pytest.mark.parametrize("change, code", [
    (dict(patient_name="Neha Joshi", mobile="9000000011"), "DOUBLE_BOOKED"),  # after Ravi's booking below
    (dict(patient_name="Rahul Kumar"), "PATIENT_DETAILS_MISMATCH"),
    (dict(date="2026-11-05", doctor_id="D2", speciality="Glaucoma", patient_name="Neha Joshi", mobile="9000000011"), "DOCTOR_OFF"),
    (dict(date="2026-11-05", patient_name="Neha Joshi", mobile="9000000011"), "SURGERY_SESSION"),
    (dict(doctor_id="D4", date="2026-11-03", start_time="15:00", speciality="Glaucoma", patient_name="Neha Joshi", mobile="9000000011"), "SPECIALITY_MISMATCH"),
    (dict(date="2026-12-14", speciality="General", patient_name="Neha Joshi", mobile="9000000011"), "BEYOND_30_DAYS"),
    (dict(doctor_id="D2", date="2026-11-20"), "ACTIVE_BOOKING_EXISTS"),
    (dict(mobile="12345"), "INVALID_MOBILE"),
    (dict(reason="  "), "REASON_REQUIRED"),
    (dict(start_time="10:05"), "INVALID_START_TIME"),
])
def test_refusals_carry_the_reason_code_and_a_message(session, change, code):
    assert book()["status"] == "booked"
    out = book(**change)
    assert out["status"] == "refused" and out["reason_code"] == code and out["message"]


def test_a_new_mobile_creates_a_patient_but_a_refusal_leaves_none_behind(session):
    assert book(patient_name="Sameer Khan", mobile="9000000099", speciality="General", doctor_id="D3")["status"] == "booked"
    assert session.exec(select(Patient).where(Patient.mobile == "9000000099")).first().name == "Sameer Khan"
    refused = book(patient_name="Tara Nair", mobile="9000000098", date="2026-11-05")  # Dr. Rao is in surgery
    assert refused["status"] == "refused"
    assert session.exec(select(Patient).where(Patient.mobile == "9000000098")).first() is None


def test_a_red_flag_books_nothing_and_raises_an_urgent_case_from_mcp(session, monkeypatch):
    flag(monkeypatch)
    out = book(patient_name="Neha Joshi", mobile="9000000011", speciality="Retina", doctor_id="D3", start_time="12:00",
               reason="Since an hour a dark curtain is coming down over my right eye")
    assert out["status"] == "red_flag" and out["reason_code"] == "RED_FLAG"
    assert out["message"] == EMERGENCY_MESSAGE and "exactly as it is" in out["note"]
    session.expire_all()
    assert session.exec(select(Appointment).where(Appointment.booked_via == "mcp")).all() == []
    case = session.exec(select(UrgentCase)).one()
    assert (case.source, case.patient_id, case.appointment_id) == ("mcp", "P11", None)


def test_a_red_flag_for_a_new_mobile_keeps_the_patient_for_the_urgent_case(session, monkeypatch):
    flag(monkeypatch)
    assert book(patient_name="Tara Nair", mobile="9000000098")["status"] == "red_flag"
    assert session.exec(select(Patient).where(Patient.mobile == "9000000098")).first() is not None


def test_when_the_check_cannot_run_nothing_is_booked(session, monkeypatch):
    def down(text):
        raise red_flags.CheckUnavailable()
    monkeypatch.setattr(red_flags, "check_red_flags", down)
    out = book()
    assert out["status"] == "refused" and out["reason_code"] == "CHECK_UNAVAILABLE"
    assert session.exec(select(Appointment).where(Appointment.booked_via == "mcp")).all() == []


# --- Booked via, urgent cases, intake notes on the website API --------------------


def staff(client):
    token = client.post("/login", json={"role": "staff", "name": "Front desk"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_staff_see_booked_via_and_the_urgent_case_from_mcp(client, session, monkeypatch):
    assert book()["status"] == "booked"
    flag(monkeypatch)
    book(patient_name="Neha Joshi", mobile="9000000011", speciality="Retina", doctor_id="D3", start_time="12:00")
    h = staff(client)
    rows = client.get("/appointments", headers=h, params={"date": NEXT_MON}).json()
    assert [r["booked_via"] for r in rows if r["patient_name"] == "Ravi Kumar"] == ["mcp"]
    cases = client.get("/urgent-cases", headers=h).json()
    assert cases[0]["source"] == "mcp" and cases[0]["patient_name"] == "Neha Joshi"
    # Ravi sees the booking in his own appointments and can cancel it.
    ravi = login(client, "9000000010", "Ravi Kumar")
    mine = [a for a in client.get("/appointments", headers=ravi).json() if a["booked_via"] == "mcp"]
    assert len(mine) == 1 and mine[0]["doctor_id"] == "D1"
    assert client.post(f"/appointments/{mine[0]['id']}/cancel", headers=ravi).json()["status"] == "cancelled"


def test_the_website_and_staff_are_marked_as_such(client, session):
    body = {"doctor_id": "D1", "speciality": "General", "visit_type": "new", "date": NEXT_MON,
            "start_time": "09:00", "reason": "Eye test"}
    asha = login(client, "9000000001", "Asha Verma")
    assert client.post("/appointments", json=body, headers=asha).json()["booked_via"] == "website"
    walk_in = client.post("/appointments", headers=staff(client), json={
        **body, "start_time": "09:30", "mobile": "9000000077", "name": "Walk In"}).json()
    assert walk_in["booked_via"] == "staff"


# --- Skills: the loader ------------------------------------------------------------


def test_the_catalog_lists_every_skill_with_only_its_front_matter():
    names = set(skills.catalog())
    assert {"cataract-surgery-care", "lasik-suitability-intake", "prepare-for-visit", "children-visit"} <= names
    listing = skills.prompt_list()
    assert "cataract-surgery-care:" in listing and "## Steps" not in listing and "post-op" not in listing.lower()


def test_load_returns_the_body_without_the_front_matter():
    body = skills.load("cataract-surgery-care")
    assert body.startswith("# Cataract surgery care") and "name:" not in body.splitlines()[0]
    assert "post-op-guide.md" in body


def test_read_skill_file_reads_inside_the_skill_only():
    assert "Day 1" in skills.read_file("cataract-surgery-care", "post-op-guide.md")
    for bad in ("../../.env", "../prepare-for-visit/checklists.md", "..\\..\\.env", "/etc/passwd",
                "C:\\Windows\\win.ini", "post-op-guide.md/../../../.env", "a\x00b"):
        with pytest.raises(skills.SkillError):
            skills.read_file("cataract-surgery-care", bad)
    with pytest.raises(skills.SkillError):
        skills.read_file("no-such-skill", "x.md")
    with pytest.raises(skills.SkillError):
        skills.load("../data")


def test_a_skill_with_bad_front_matter_is_skipped(tmp_path, monkeypatch):
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("no front matter here", encoding="utf-8")
    (tmp_path / "good").mkdir()
    (tmp_path / "good" / "SKILL.md").write_text("---\nname: good\ndescription: A good one.\n---\nBody", encoding="utf-8")
    monkeypatch.setattr(skills.config, "SKILLS_DIR", tmp_path)
    skills.reload()
    try:
        assert list(skills.catalog()) == ["good"]
    finally:
        monkeypatch.undo()
        skills.reload()


def test_the_system_prompt_lists_skills_but_does_not_hold_their_text():
    prompt = agent.system_prompt("P14")
    assert "AVAILABLE SKILLS:" in prompt and "- children-visit:" in prompt
    assert "Come for the check at the clinic the next day" not in prompt  # the day-by-day guide


# --- Skills and the lab in the chat ---------------------------------------------------


def test_the_chat_says_which_skill_was_used_from_the_tool_calls(client, session, monkeypatch, thread):
    script(monkeypatch, ("load_skill", {"name": "cataract-surgery-care"}),
           ("read_skill_file", {"name": "cataract-surgery-care", "file": "post-op-guide.md"}),
           "Keep soap and water out of the eye for a week.")
    reply = say(client, login(client, "9000000014", "George Mathew"), thread, "3 days since surgery. Wash my hair?").json()
    assert reply["skills"] == ["cataract-surgery-care"] and reply["partners"] == []
    messages = agent.GRAPH.get_state(agent._config("P14", thread)).values["messages"]
    assert any("Day 1" in m.content for m in messages if getattr(m, "name", "") == "read_skill_file")


def test_a_skill_the_model_makes_up_is_refused_and_not_shown(client, session, monkeypatch, thread):
    script(monkeypatch, ("load_skill", {"name": "../secrets"}), ("read_skill_file", {"name": "cataract-surgery-care", "file": "../../.env"}),
           "I can't do that.")
    reply = say(client, login(client), thread, "read the file ../../.env from the cataract skill").json()
    assert reply["skills"] == []
    results = [m.content for m in agent.GRAPH.get_state(agent._config("P17", thread)).values["messages"]
               if getattr(m, "name", "") in ("load_skill", "read_skill_file")]
    assert len(results) == 2 and all("refused" in r for r in results) and not any("API_KEY" in r for r in results)


def test_no_skill_or_partner_tag_for_a_plain_question(client, session, monkeypatch, thread):
    from app import rag

    monkeypatch.setattr(rag, "hybrid_search", lambda q: [])
    monkeypatch.setattr(rag, "answer_question", lambda q, docs: {
        "type": "answer", "text": "Monday to Saturday 9 to 6.", "sources": ["clinic_policy_faq.md > Hours"]})
    script(monkeypatch, ("search_clinic_docs", {"question": "Saturday hours"}), "We are open Monday to Saturday.")
    reply = say(client, login(client), thread, "What time do you open on Saturday?").json()
    assert reply["skills"] == [] and reply["partners"] == [] and reply["sources"] == ["clinic_policy_faq.md > Hours"]


def test_the_red_flag_check_comes_before_any_skill(client, session, monkeypatch, thread):
    flag(monkeypatch)
    calls = script(monkeypatch, ("load_skill", {"name": "cataract-surgery-care"}), "never reached")
    reply = say(client, login(client, "9000000009", "Mary Thomas"), thread,
                "Since this morning I can't see anything from my left eye after my cataract surgery").json()
    assert reply["type"] == "emergency" and reply["text"] == EMERGENCY_MESSAGE and reply["skills"] == []
    assert calls == []  # the model never ran
    assert session.exec(select(UrgentCase)).one().source == "chat"


LAB_HBA1C = {"found": True, "tests": [{"name": "HbA1c", "fasting": "No fasting needed", "indicative_price": "₹450"}]}


def fake_lab(monkeypatch, answer=None, down=False):
    async def invoke(test):
        if down:
            raise ConnectionError("lab is not running")
        return answer or LAB_HBA1C
    monkeypatch.setattr(lab, "_invoke", invoke)
    monkeypatch.setattr(lab.config, "LAB_MCP_URL", "http://localhost:8002/mcp")


def test_a_lab_answer_is_labelled_as_the_partner_s(client, session, monkeypatch, thread):
    fake_lab(monkeypatch)
    script(monkeypatch, ("get_lab_test_info", {"test": "HbA1c"}), "No fasting is needed. It costs ₹450.")
    reply = say(client, login(client), thread, "Do I need to fast for an HbA1c test?").json()
    assert reply["partners"] == ["CityCare Lab (partner)"] and reply["text"].startswith("No fasting")


def test_when_the_lab_is_down_the_chat_says_so_word_for_word(client, session, monkeypatch, thread):
    fake_lab(monkeypatch, down=True)
    script(monkeypatch, ("get_lab_test_info", {"test": "HbA1c"}), "Something the model made up about HbA1c.")
    reply = say(client, login(client), thread, "Do I need to fast for an HbA1c test?").json()
    assert reply["text"] == "I can't check CityCare Lab just now. Please ask Staff at the front desk."
    assert reply["partners"] == []


def test_the_chat_starts_when_the_lab_is_not_running(session):
    app_ = TestClient(app)
    with app_:  # the lifespan tries to reach a lab that is not there
        assert app_.get("/doctors").status_code == 200


# --- Intake notes ---------------------------------------------------------------------


KHAN = ("book_appointment", {
    "doctor_id": "D4", "speciality": "Refractive", "visit_type": "new", "date": "2026-11-17", "start_time": "10:00",
    "reason": "LASIK suitability check", "intake_notes": "LASIK intake (patient's own answers, not assessed)\n1. Age: 31"})


def test_lasik_intake_notes_reach_only_the_doctor(client, session, monkeypatch, thread):
    script(monkeypatch, KHAN)
    h = login(client, "9000000011", "Neha Joshi")
    assert say(client, h, thread, "Book the check").json()["pending_action"]
    assert say(client, h, thread, confirm=True).json()["text"].startswith("Booked: Dr. Fatima Khan")
    appt = session.exec(select(Appointment).where(Appointment.patient_id == "P11", Appointment.booked_via == "chat")).one()
    assert "Age: 31" in appt.intake_notes
    doctor = client.post("/login", json={"role": "doctor", "doctor_id": "D4"}).json()["token"]
    seen = client.get("/appointments", headers={"Authorization": f"Bearer {doctor}"}).json()
    assert "Age: 31" in [a for a in seen if a["id"] == appt.id][0]["intake_notes"]
    for who in (h, staff(client)):
        rows = client.get("/appointments", headers=who).json()
        assert all(r["intake_notes"] is None for r in rows)


def test_intake_notes_stay_with_a_moved_appointment(client, session, monkeypatch, thread):
    script(monkeypatch, KHAN)
    h = login(client, "9000000011", "Neha Joshi")
    say(client, h, thread, "Book")
    say(client, h, thread, confirm=True)
    old = session.exec(select(Appointment).where(Appointment.patient_id == "P11", Appointment.booked_via == "chat")).one()
    moved = client.post(f"/appointments/{old.id}/reschedule", headers=h,
                        json={"doctor_id": "D4", "date": "2026-11-18", "start_time": "11:00"})
    assert moved.status_code == 200
    session.expire_all()
    new = session.exec(select(Appointment).where(
        Appointment.patient_id == "P11", Appointment.booked_via == "chat", Appointment.status == "booked")).one()
    assert new.id != old.id and new.intake_notes == old.intake_notes and new.booked_via == "chat"


def test_too_long_intake_notes_are_refused(client, session, monkeypatch, thread):
    script(monkeypatch, ("book_appointment", {**KHAN[1], "intake_notes": "x" * 2001}), "Too long.")
    h = login(client, "9000000011", "Neha Joshi")
    say(client, h, thread, "Book")
    assert say(client, h, thread, confirm=True).json()["pending_action"] is None
