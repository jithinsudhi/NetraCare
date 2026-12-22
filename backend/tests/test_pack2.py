"""Data pack 2 loading (R1) and the upgrade of an Iteration 1 database."""
import datetime as dt

from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, select

from app import loader
from app.db import engine, init_db
from app.models import Appointment, Doctor, PatientProfile
from app.routers.appointments import _next_id
from app.rules import check_booking


def _fresh() -> None:
    SQLModel.metadata.drop_all(engine)
    init_db()


def test_pack2_loads_once_and_never_overwrites():
    _fresh()
    with Session(engine) as s:
        loader.load_core(s)
        loader.load_pack2(s)
        visit = s.get(Appointment, "V001")
        visit.doctor_note = "edited"
        s.add(visit)
        s.commit()
        loader.load_core(s)
        loader.load_pack2(s)
        assert len(s.exec(select(Appointment)).all()) == 27
        assert len(s.exec(select(PatientProfile)).all()) == 25
        assert s.get(Appointment, "V001").doctor_note == "edited"


def test_asha_history_allows_retina_follow_up_and_ids_start_at_a001():
    _fresh()
    with Session(engine) as s:
        loader.load_core(s)
        loader.load_pack2(s)
        visits = s.exec(select(Appointment).where(Appointment.patient_id == "P01")).all()
        assert sorted(v.doctor_id for v in visits) == ["D1", "D3", "D3"]
        assert {v.status for v in visits} == {"completed"}
        # Raises Refusal if the follow-up were not allowed.
        check_booking(
            s, doctor=s.get(Doctor, "D3"), speciality="Retina", visit_type="follow_up",
            date=dt.date(2026, 11, 4), start=dt.time(10, 0), now=dt.datetime(2026, 11, 2, 10, 0), patient_id="P01",
        )
        assert _next_id(s) == "A001"


def test_iteration_1_database_gets_new_columns_and_keeps_bookings():
    _fresh()
    with engine.begin() as conn:
        for column in ("reason", "doctor_note", "urgent", "booked_via", "intake_notes"):
            conn.execute(text(f"ALTER TABLE appointment DROP COLUMN {column}"))
        conn.execute(text(
            "INSERT INTO appointment (id, patient_id, doctor_id, speciality, visit_type, date, start_time,"
            " end_time, status, created_at) VALUES ('A001', 'P01', 'D1', 'Cataract', 'new', '2026-11-04',"
            " '09:00:00.000000', '09:20:00.000000', 'booked', '2026-11-02 10:00:00.000000')"
        ))
    init_db()
    init_db()  # safe to repeat
    assert {"reason", "doctor_note", "urgent", "booked_via", "intake_notes"} <= {c["name"] for c in inspect(engine).get_columns("appointment")}
    with Session(engine) as s:
        old = s.get(Appointment, "A001")
        assert old.status == "booked" and old.urgent is False and old.reason is None
        assert old.booked_via == "website" and old.intake_notes is None
