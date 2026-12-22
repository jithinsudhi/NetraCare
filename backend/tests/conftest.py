import os
import tempfile

# Must be set before the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["NETRACARE_DB_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["NOW_OVERRIDE"] = "2026-11-02T10:00"
os.environ["NETRACARE_LOAD_PACK2"] = "0"  # test_pack2.py loads it explicitly
os.environ["NETRACARE_INDEX_DIR"] = f"{_tmp}/chroma"  # never the real index
os.environ["LAB_MCP_URL"] = ""  # no partner lab in tests, unless a test fakes one
os.environ["OPIK_API_KEY"] = os.environ["OPIK_URL_OVERRIDE"] = ""  # never send test traces

import pytest  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from app import llm, loader, rag, red_flags  # noqa: E402
from app.db import engine, init_db  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """No test may call a real API, even when backend/.env holds a key."""

    def refuse(temperature):
        raise RuntimeError("real LLM calls are disabled in tests")

    def refuse_embeddings():
        raise RuntimeError("real embedding calls are disabled in tests")

    monkeypatch.setattr(llm, "chat_model", refuse)
    monkeypatch.setattr(rag, "embeddings", refuse_embeddings)
    # Bookings in tests are "not a red flag" unless a test says otherwise.
    monkeypatch.setattr(
        red_flags, "check_red_flags",
        lambda text: red_flags.RedFlagResult(red_flag=False, category="none", why="faked"),
    )


@pytest.fixture()
def session():
    """Fresh DB with the core CSVs and the seed appointments for every test."""
    SQLModel.metadata.drop_all(engine)
    init_db()
    with Session(engine) as s:
        loader.load_core(s)
        loader.load_seed_appointments(s)
        yield s
