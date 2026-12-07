"""Load the CSV data pack into the database. Safe to run repeatedly.

    python -m app.loader            # load core CSVs
    python -m app.loader --seed     # also load data/stretch/appointments_seed.csv (for tests)
"""
import csv
import datetime as dt
import sys
from pathlib import Path

from sqlmodel import Session, delete, select

from . import config
from .db import engine, init_db
from .models import Appointment, Doctor, Holiday, Patient, WeeklySchedule


def _rows(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def load_core(session: Session, data_dir: Path = config.DATA_DIR) -> None:
    for r in _rows(data_dir / "doctors.csv"):
        session.merge(Doctor(id=r["doctor_id"], name=r["name"], specialities=r["specialities"]))
    for r in _rows(data_dir / "holidays.csv"):
        session.merge(Holiday(date=dt.date.fromisoformat(r["date"]), name=r["name"]))
    for r in _rows(data_dir / "patients.csv"):
        session.merge(
            Patient(id=r["patient_id"], name=r["name"], mobile=r["mobile"], year_of_birth=int(r["year_of_birth"]))
        )
    # Weekly schedule has no natural key: replace it wholesale.
    session.exec(delete(WeeklySchedule))
    for r in _rows(data_dir / "weekly_schedule.csv"):
        session.add(WeeklySchedule(doctor_id=r["doctor_id"], day=r["day"], session=r["session"], status=r["status"]))
    session.commit()


def load_seed_appointments(session: Session, data_dir: Path = config.DATA_DIR) -> None:
    for r in _rows(data_dir / "stretch" / "appointments_seed.csv"):
        session.merge(
            Appointment(
                id=r["appointment_id"], patient_id=r["patient_id"], doctor_id=r["doctor_id"],
                speciality=r["speciality"], visit_type=r["visit_type"],
                date=dt.date.fromisoformat(r["date"]),
                start_time=dt.time.fromisoformat(r["start_time"]),
                end_time=dt.time.fromisoformat(r["end_time"]),
                status=r["status"],
            )
        )
    session.commit()


def run(seed: bool = False) -> None:
    init_db()
    with Session(engine) as session:
        load_core(session)
        if seed:
            load_seed_appointments(session)
        n = len(session.exec(select(Doctor)).all())
        print(f"Loaded. doctors={n}")


if __name__ == "__main__":
    run(seed="--seed" in sys.argv)
