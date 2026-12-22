"""Iteration 4: the agent graph, with a scripted model. Real tools, real rules, fake LLM and red-flag check."""
import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlmodel import select

from app import agent, llm, rag, red_flags
from app.booking import EMERGENCY_MESSAGE
from app.main import app
from app.models import Appointment, UrgentCase
from app.routers.chat import CHAT_UNAVAILABLE_MESSAGE, CHECK_UNAVAILABLE_MESSAGE


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def script(monkeypatch, *replies):
    """The model returns these in order: a string, a (tool, args) pair, or a list of pairs."""
    calls = []

    def message(i, reply):
        if isinstance(reply, str):
            return AIMessage(reply)
        pairs = reply if isinstance(reply, list) else [reply]
        return AIMessage("", tool_calls=[
            {"name": name, "args": args, "id": f"c{i}-{j}-{id(calls)}"} for j, (name, args) in enumerate(pairs)
        ])

    model = ScriptedModel(messages=iter([message(i, r) for i, r in enumerate(replies)]))

    def build(temperature):
        calls.append(temperature)
        return model

    monkeypatch.setattr(llm, "chat_model", build)
    return calls


@pytest.fixture()
def client(session):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def thread(request):
    return "t-" + str(abs(hash(request.node.name)))


def login(client, mobile="9000000017", name="Divya Pillai"):
    token = client.post("/login", json={"role": "patient", "mobile": mobile, "name": name}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def say(client, headers, thread, message=None, confirm=None):
    body = {"thread_id": thread, "message": message, "confirm": confirm}
    return client.post("/chat", json=body, headers=headers)


def booked(session, patient_id="P17"):
    session.expire_all()
    return session.exec(select(Appointment).where(
        Appointment.patient_id == patient_id, Appointment.status == "booked")).all()


BOOK = ("book_appointment", {"doctor_id": "D5", "speciality": "Paediatric", "visit_type": "new",
                             "date": "2026-11-07", "start_time": "09:20", "reason": "Eyes hurt at school"})


def test_nothing_changes_until_confirm(client, session, monkeypatch, thread):
    calls = script(monkeypatch, BOOK)
    h = login(client)
    card = say(client, h, thread, "Book Saturday").json()
    assert card["pending_action"]["summary"] == (
        "Book Dr. Vikram Menon, Paediatric new consultation, Sat 7 Nov, 9:20 AM (20 min)?")
    assert booked(session) == []
    done = say(client, h, thread, confirm=True).json()
    assert done["pending_action"] is None
    assert done["text"] == "Booked: Dr. Vikram Menon, Paediatric new consultation, Sat 7 Nov, 9:20 AM."
    assert [(a.doctor_id, a.start_time.strftime("%H:%M")) for a in booked(session)] == [("D5", "09:20")]
    again = say(client, h, thread, confirm=True)  # a second click does nothing
    assert again.status_code == 409 and len(booked(session)) == 1
    assert len(calls) == 1  # code reports success: no second model call


def test_no_changes_nothing(client, session, monkeypatch, thread):
    script(monkeypatch, BOOK, "What would you like instead?")
    h = login(client)
    say(client, h, thread, "Book Saturday")
    assert say(client, h, thread, confirm=False).json()["text"] == "What would you like instead?"
    assert booked(session) == []


def test_typed_message_counts_as_no(client, session, monkeypatch, thread):
    calls = script(monkeypatch, BOOK, "Sure, which day?")
    h = login(client)
    say(client, h, thread, "Book Saturday")
    r = say(client, h, thread, "Actually another day").json()
    assert r["text"] == "Sure, which day?" and r["pending_action"] is None
    assert booked(session) == [] and len(calls) == 2  # no model call was spent on the dropped action


def test_another_patient_cannot_confirm_my_card(client, session, monkeypatch, thread):
    script(monkeypatch, BOOK)
    say(client, login(client), thread, "Book Saturday")
    other = login(client, "9000000006", "Suresh Patil")
    assert say(client, other, thread, confirm=True).json()["reason_code"] == "NOTHING_PENDING"
    assert booked(session) == []


def test_cancelling_someone_elses_appointment_shows_no_card(client, session, monkeypatch, thread):
    script(monkeypatch, ("cancel_appointment", {"appointment_id": "A105"}), "I can only cancel your own.")
    r = say(client, login(client, "9000000006", "Suresh Patil"), thread, "Cancel A105").json()
    assert r["pending_action"] is None
    state = agent.GRAPH.get_state(agent._config("P06", thread)).values["messages"]
    result = [m for m in state if isinstance(m, ToolMessage)][0].content
    assert "NOT_YOUR_APPOINTMENT" in result and "Glaucoma" not in result and "Iyer" not in result
    assert session.get(Appointment, "A105").status == "booked"


def test_a_refusal_is_a_normal_result(client, session, monkeypatch, thread):
    bad = ("book_appointment", {**BOOK[1], "doctor_id": "D2", "speciality": "Glaucoma", "date": "2026-11-05"})
    script(monkeypatch, bad, "Dr. Iyer is not in on Thursdays.")
    h = login(client)
    say(client, h, thread, "Book")
    assert say(client, h, thread, confirm=True).json()["text"] == "Dr. Iyer is not in on Thursdays."
    assert booked(session) == []


def test_an_action_must_be_the_only_call(client, session, monkeypatch, thread):
    script(monkeypatch, [BOOK, ("my_appointments", {})], "One moment.")
    r = say(client, login(client), thread, "Book").json()
    assert r["pending_action"] is None and booked(session) == []


def test_late_cancel_from_chat_goes_to_staff(client, session, monkeypatch, thread):
    script(monkeypatch, ("cancel_appointment", {"appointment_id": "A103"}), "Sent to Staff.")
    h = login(client, "9000000003", "Lakshmi Nair")
    assert "Staff" in say(client, h, thread, "Cancel today").json()["pending_action"]["summary"]
    say(client, h, thread, confirm=True)
    session.expire_all()
    assert session.get(Appointment, "A103").status == "booked"
    staff = client.post("/login", json={"role": "staff", "name": "Sam"}).json()["token"]
    waiting = client.get("/staff/approvals", headers={"Authorization": f"Bearer {staff}"}).json()
    assert [w["appointment_id"] for w in waiting] == ["A103"]


def test_red_flag_calls_no_model_or_tool(client, session, monkeypatch, thread):
    calls = script(monkeypatch)
    monkeypatch.setattr(red_flags, "check_red_flags", lambda text: red_flags.RedFlagResult(
        red_flag=True, category="chemical_or_injury", why="cleaner"))
    r = say(client, login(client), thread, "Floor cleaner went in my eye").json()
    assert (r["type"], r["text"]) == ("emergency", EMERGENCY_MESSAGE) and calls == []
    assert session.exec(select(UrgentCase)).one().source == "chat"


def test_failed_check_does_nothing_and_forgets_the_message(client, monkeypatch, thread):
    calls = script(monkeypatch)

    def unavailable(text):
        raise red_flags.CheckUnavailable("no key")

    monkeypatch.setattr(red_flags, "check_red_flags", unavailable)
    r = say(client, login(client), thread, "Book me")
    assert r.status_code == 503 and r.json()["message"] == CHECK_UNAVAILABLE_MESSAGE and calls == []
    assert agent.GRAPH.get_state(agent._config("P17", thread)).values["messages"] == []


def test_model_failure_gives_the_apology(client, thread):  # conftest's chat_model raises
    r = say(client, login(client), thread, "hello")
    assert r.status_code == 503 and r.json()["message"] == CHAT_UNAVAILABLE_MESSAGE


def test_failure_after_an_action_still_reports_it(client, session, monkeypatch, thread):
    bad = ("book_appointment", {**BOOK[1], "doctor_id": "D2", "speciality": "Glaucoma", "date": "2026-11-05"})
    script(monkeypatch, bad)  # a refusal goes back to the model, and the model has nothing left: it fails
    h = login(client)
    say(client, h, thread, "Book Thursday")
    r = say(client, h, thread, confirm=True)
    assert r.status_code == 200 and "not at the clinic" in r.json()["text"]
    assert booked(session) == []


def test_step_limit(client, monkeypatch, thread):
    script(monkeypatch, *[("my_appointments", {})] * 30, "hello again")
    assert say(client, login(client), thread, "loop").json()["text"] == agent.STEP_LIMIT_MESSAGE


def fake_search(monkeypatch, result):
    monkeypatch.setattr(rag, "hybrid_search", lambda q: [])
    monkeypatch.setattr(rag, "answer_question", lambda q, chunks: result)


def test_code_adds_sources_that_the_model_never_sees(client, monkeypatch, thread):
    fake_search(monkeypatch, {"type": "answer", "text": "₹800.", "sources": ["clinic_policy_faq.md › Consultation fees"]})
    script(monkeypatch, ("search_clinic_docs", {"question": "fee?"}), "A new consultation is ₹800.")
    r = say(client, login(client), thread, "How much?").json()
    assert r["sources"] == ["clinic_policy_faq.md › Consultation fees"]
    messages = agent.GRAPH.get_state(agent._config("P17", thread)).values["messages"]
    assert "clinic_policy_faq" not in json.dumps([m.content for m in messages])


def test_i_dont_know_is_word_for_word(client, monkeypatch, thread):
    fake_search(monkeypatch, {"type": "unknown", "text": rag.UNKNOWN_MESSAGE, "sources": []})
    script(monkeypatch, ("search_clinic_docs", {"question": "parking?"}), "I think there is parking.")
    r = say(client, login(client), thread, "Parking?").json()
    assert r["text"] == rag.UNKNOWN_MESSAGE and r["sources"] == []


def test_prompt_has_history_but_no_notes_or_health(session):
    from app import loader

    loader.load_pack2(session)
    prompt = agent.system_prompt("P03")
    assert "Lakshmi Nair" in prompt and "PAST VISITS" in prompt and "2026-11-09 holiday" in prompt
    for private in ("latanoprost", "sulfa", "Sulfa"):
        assert private not in prompt
    for visit in session.exec(select(Appointment).where(Appointment.patient_id == "P03")).all():
        assert not visit.doctor_note or visit.doctor_note not in prompt


def test_model_sees_at_most_the_last_20_and_no_orphan_calls():
    messages = []
    for i in range(15):
        messages += [HumanMessage(f"q{i}"), AIMessage(f"a{i}")]
    window = agent.recent_messages(messages)
    assert len(window) <= 20 and isinstance(window[0], HumanMessage)
    cut_short = [HumanMessage("x"), AIMessage("", tool_calls=[{"name": "my_appointments", "args": {}, "id": "z"}])]
    assert isinstance(agent.recent_messages(cut_short)[-1], ToolMessage)


@pytest.mark.parametrize("body", [
    {"thread_id": "t"}, {"thread_id": "t", "message": "a", "confirm": True},
    {"thread_id": "../x", "message": "a"}, {"thread_id": "t", "message": "a" * 501},
])
def test_bad_requests(client, body):
    assert client.post("/chat", json=body, headers=login(client)).status_code == 422


def test_only_patients_chat(client):
    token = client.post("/login", json={"role": "staff", "name": "Sam"}).json()["token"]
    r = client.post("/chat", json={"thread_id": "t", "message": "hi"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_find_slots_reports_an_existing_booking_before_a_follow_up_rule(session):
    """P01 has a Cataract booking and saw Dr. Rao: asking Dr. Iyer for a follow-up must report the booking."""
    from app import loader
    from app.tools import find_slots

    loader.load_pack2(session)
    result = find_slots.invoke(
        {"visit_type": "follow_up", "date_from": "2026-11-04", "date_to": "2026-11-04",
         "speciality": "Cataract", "doctor_id": "D2"},
        config={"configurable": {"patient_id": "P01"}},
    )
    assert result["booking_a_new_one_would_be_refused"]["reason_code"] == "ACTIVE_BOOKING_EXISTS"
