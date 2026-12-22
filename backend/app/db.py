from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine

from . import config

engine = create_engine(config.DB_URL, connect_args={"check_same_thread": False})

# Columns added after Iteration 1. create_all never alters an existing table.
_NEW_COLUMNS = {
    "appointment": {
        "reason": "VARCHAR(300)",
        "doctor_note": "VARCHAR",
        "urgent": "BOOLEAN NOT NULL DEFAULT 0",
        "booked_via": "VARCHAR NOT NULL DEFAULT 'website'",
        "intake_notes": "VARCHAR",
    },
    "urgentcase": {"source": "VARCHAR NOT NULL DEFAULT 'booking'"},
}


def _add_missing_columns() -> None:
    with engine.begin() as conn:
        for table, columns in _NEW_COLUMNS.items():
            existing = {c["name"] for c in inspect(conn).get_columns(table)}
            for name, sql_type in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))


def init_db() -> None:
    from . import models  # noqa: F401  (registers tables)

    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def get_session():
    with Session(engine) as session:
        yield session
