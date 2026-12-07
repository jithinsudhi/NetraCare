"""Fact of the Day (R5), with the model faked."""
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app import llm
from test_api import client, login  # noqa: F401  (client is a fixture)


def _fake(monkeypatch, reply):
    monkeypatch.setattr(llm, "chat_model", lambda temperature: FakeListChatModel(responses=[reply]))


def _patient(client):
    return login(client, role="patient", mobile="9000000001", name="Asha Verma")


def test_fact_comes_with_caveat_and_is_cut_to_two_sentences(client, monkeypatch):
    _fake(monkeypatch, '"Eyes are  amazing. They move fast. A third sentence."')
    r = client.get("/fact-of-the-day", headers=_patient(client)).json()
    assert r == {"fact": "Eyes are amazing. They move fast.", "caveat": llm.FACT_CAVEAT, "fallback": False}


def test_failure_or_empty_reply_gives_the_fallback(client, monkeypatch):
    h = _patient(client)
    expected = {"fact": llm.FALLBACK_FACT, "caveat": llm.FACT_CAVEAT, "fallback": True}
    assert client.get("/fact-of-the-day", headers=h).json() == expected  # conftest makes the model fail
    _fake(monkeypatch, "   ")
    assert client.get("/fact-of-the-day", headers=h).json() == expected


def test_a_reply_naming_a_condition_or_treatment_is_not_shown(client, monkeypatch):
    h = _patient(client)
    for reply in ("Glaucoma can steal sight quietly.", "Eye drops soothe tired eyes.", "Surgery can fix it."):
        _fake(monkeypatch, reply)
        assert client.get("/fact-of-the-day", headers=h).json()["fallback"] is True


def test_previous_fact_is_sent_and_capped(client, monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "fact_of_the_day", lambda previous: (seen.append(previous), ("A fact.", False))[1])
    client.get("/fact-of-the-day", params={"previous": "x" * 900}, headers=_patient(client))
    assert seen == ["x" * 500]


def test_only_patients_get_the_fact(client):
    assert client.get("/fact-of-the-day").status_code == 401
    staff = login(client, role="staff", name="Sam")
    assert client.get("/fact-of-the-day", headers=staff).status_code == 403
