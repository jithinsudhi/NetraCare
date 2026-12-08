"""Knowledge base, search and the answer chain. LLM and embeddings are faked. The agent is in test_agent.py."""
import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import FakeListChatModel

from app import llm, rag
from app.main import app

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
    assert len({(c.metadata["source"], c.metadata["section"]) for c in chunks}) == 40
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


@pytest.mark.parametrize("kind", ["not_eye", "off_topic"])
def test_fixed_replies_ignore_model_text(monkeypatch, kind):
    fake_model(monkeypatch, reply(kind=kind, answer="Booked you in!", source_ids=[COST_ID]))
    result = rag.answer_question("book me", chunks_for(COST_ID))
    assert result == {"type": kind, "text": rag.FIXED_REPLIES[kind], "sources": []}


def test_answer_is_at_most_120_words(monkeypatch):
    fake_model(monkeypatch, reply(answer="This is a sentence of words. " * 40, source_ids=[COST_ID]))
    assert len(rag.answer_question("x", chunks_for(COST_ID))["text"].split()) <= 120
