"""Iteration 3: knowledge base, search, chat order, sources and roles. LLM and embeddings are faked."""
import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import FakeListChatModel
from sqlmodel import select

from app import llm, rag, red_flags
from app.main import app
from app.models import UrgentCase
from app.routers.appointments import EMERGENCY_MESSAGE
from app.routers.chat import CHAT_UNAVAILABLE_MESSAGE, CHECK_UNAVAILABLE_MESSAGE

COST_ID = "procedures--cataract-surgery--2"


@pytest.fixture()
def client(session):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def index(monkeypatch):
    monkeypatch.setattr(rag, "embeddings", lambda: DeterministicFakeEmbedding(size=32))
    rag.build_index()
    yield
    rag.reset_cache()


def login(client, role="patient"):
    body = {"role": role, "mobile": "9000000001", "name": "Asha Verma"}
    if role == "doctor":
        body = {"role": "doctor", "doctor_id": "D1"}
    token = client.post("/login", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def fake_model(monkeypatch, *replies):
    model = FakeListChatModel(responses=[r if isinstance(r, str) else json.dumps(r) for r in replies])
    monkeypatch.setattr(llm, "chat_model", lambda temperature: model)


def reply(**changes):
    return {"kind": "answer", "answered": True, "answer": "It is a day care procedure.", "source_ids": [], **changes}


def chunks_for(*ids):
    return [c for c in rag.load_chunks() if c.metadata["chunk_id"] in ids]


def test_one_chunk_per_section_with_metadata():
    chunks = rag.load_chunks()
    assert len({(c.metadata["source"], c.metadata["section"]) for c in chunks}) == 38
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)
    for c in chunks:
        assert c.page_content.startswith(c.metadata["section"] + "\n")


def test_keyword_search_finds_the_rare_word_without_embeddings(index, monkeypatch):
    def broken():
        raise RuntimeError("no key")

    monkeypatch.setattr(rag, "embeddings", broken)
    result = rag.search_debug("Should I bring my HbA1c report?")
    assert result["keyword"][0]["section"] == "Diabetic eye check"
    assert result["vector"] == [] and result["error"]


def test_hybrid_returns_four(index):
    assert len(rag.hybrid_search("cataract surgery cost")) == 4


def test_search_debug_is_staff_only(client, index):
    for role, expected in (("patient", 403), ("doctor", 403), ("staff", 200)):
        r = client.get("/staff/search-debug", params={"q": "Menon?"}, headers=login(client, role))
        assert r.status_code == expected, role
    body = client.get("/staff/search-debug", params={"q": "Menon?"}, headers=login(client, "staff")).json()
    assert len(body["hybrid"]) == 4


@pytest.mark.parametrize("role", ["staff", "doctor"])
def test_chat_is_for_patients_only(client, role):
    assert client.post("/chat", json={"message": "hello"}, headers=login(client, role)).status_code == 403


def test_chat_needs_login_and_a_short_message(client):
    assert client.post("/chat", json={"message": "hello"}).status_code == 401
    headers = login(client)
    for message in ("   ", "a" * 501):
        assert client.post("/chat", json={"message": message}, headers=headers).status_code == 422


def test_sources_come_from_metadata(monkeypatch):
    fake_model(monkeypatch, reply(source_ids=[COST_ID, COST_ID]))
    result = rag.answer_question("cost?", chunks_for(COST_ID))
    assert result["type"] == "answer"
    assert result["sources"] == ["procedures.md › Cataract surgery"]


@pytest.mark.parametrize("changes", [
    {"answered": False, "source_ids": [COST_ID]},
    {"source_ids": []},
    {"source_ids": [COST_ID, "doctors--made-up--1"]},
    {"answer": "  ", "source_ids": [COST_ID]},
])
def test_code_decides_i_dont_know(monkeypatch, changes):
    fake_model(monkeypatch, reply(**changes))
    result = rag.answer_question("parking?", chunks_for(COST_ID))
    assert result == {"type": "unknown", "text": rag.UNKNOWN_MESSAGE, "sources": []}


@pytest.mark.parametrize("kind", ["booking", "not_eye", "off_topic"])
def test_fixed_replies_ignore_model_text(monkeypatch, kind):
    fake_model(monkeypatch, reply(kind=kind, answer="Booked you in!", source_ids=[COST_ID]))
    result = rag.answer_question("book me", chunks_for(COST_ID))
    assert result == {"type": kind, "text": rag.FIXED_REPLIES[kind], "sources": []}


def test_answer_is_at_most_120_words(monkeypatch):
    fake_model(monkeypatch, reply(answer="This is a sentence of words. " * 40, source_ids=[COST_ID]))
    assert len(rag.answer_question("x", chunks_for(COST_ID))["text"].split()) <= 120


def test_rewrite_is_skipped_without_history():
    assert rag.rewrite_question("When are you open?", []) == "When are you open?"  # no model is built


def test_red_flag_stops_before_search_and_saves_a_chat_case(client, session, monkeypatch):
    def must_not_run(*args):
        raise AssertionError("no rewrite, search or answer after a red flag")

    for name in ("rewrite_question", "hybrid_search", "answer_question"):
        monkeypatch.setattr(rag, name, must_not_run)
    monkeypatch.setattr(red_flags, "check_red_flags", lambda text: red_flags.RedFlagResult(
        red_flag=True, category="curtain_or_shadow", why="curtain"))
    body = client.post("/chat", json={"message": "A curtain came down"}, headers=login(client)).json()
    assert body == {"type": "emergency", "text": EMERGENCY_MESSAGE, "sources": []}
    case = session.exec(select(UrgentCase)).one()
    assert (case.source, case.patient_id, case.appointment_id) == ("chat", "P01", None)
    staff = client.get("/urgent-cases", headers=login(client, "staff")).json()
    assert staff[0]["source"] == "chat"


def test_failed_check_means_no_answer(client, session, monkeypatch):
    def unavailable(text):
        raise red_flags.CheckUnavailable("no key")

    monkeypatch.setattr(red_flags, "check_red_flags", unavailable)
    monkeypatch.setattr(rag, "hybrid_search", lambda q: pytest.fail("searched without a safety check"))
    r = client.post("/chat", json={"message": "hours?"}, headers=login(client))
    assert r.status_code == 503 and r.json()["message"] == CHECK_UNAVAILABLE_MESSAGE
    assert session.exec(select(UrgentCase)).all() == []


def test_later_failure_gives_the_apology(client, monkeypatch):
    def broken(q):
        raise TimeoutError

    monkeypatch.setattr(rag, "hybrid_search", broken)
    r = client.post("/chat", json={"message": "hours?"}, headers=login(client))
    assert r.status_code == 503 and r.json()["message"] == CHAT_UNAVAILABLE_MESSAGE


def test_only_last_six_messages_are_used(client, monkeypatch):
    seen = {}

    def rewrite(message, history):
        seen["history"] = history
        return message

    monkeypatch.setattr(rag, "rewrite_question", rewrite)
    monkeypatch.setattr(rag, "hybrid_search", lambda q: [])
    monkeypatch.setattr(rag, "answer_question", lambda q, c: {"type": "unknown", "text": "x", "sources": []})
    history = [{"role": "user", "text": str(i)} for i in range(10)]
    assert client.post("/chat", json={"message": "and?", "history": history}, headers=login(client)).status_code == 200
    assert [t for _, t in seen["history"]] == ["4", "5", "6", "7", "8", "9"]
