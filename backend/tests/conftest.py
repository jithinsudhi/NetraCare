import os
import tempfile

# Must be set before the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["NETRACARE_DB_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["NOW_OVERRIDE"] = "2026-11-02T10:00"
os.environ["NETRACARE_LOAD_PACK2"] = "0"  # test_pack2.py loads it explicitly

import pytest  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from app import loader  # noqa: E402
from app.db import engine, init_db  # noqa: E402


@pytest.fixture()
def session():
    """Fresh DB with the core CSVs and the seed appointments for every test."""
    SQLModel.metadata.drop_all(engine)
    init_db()
    with Session(engine) as s:
        loader.load_core(s)
        loader.load_seed_appointments(s)
        yield s
