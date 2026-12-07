import datetime as dt
from typing import Optional

from sqlmodel import Field, SQLModel


class Doctor(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    specialities: str  # ";"-separated, as in doctors.csv

    @property
    def speciality_list(self) -> list[str]:
        return [s.strip() for s in self.specialities.split(";") if s.strip()]


class WeeklySchedule(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    doctor_id: str = Field(foreign_key="doctor.id", index=True)
    day: str  # Mon..Sat
    session: str  # AM / PM
    status: str  # OPD / SURGERY / OFF


class Holiday(SQLModel, table=True):
    date: dt.date = Field(primary_key=True)
    name: str


class Patient(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    mobile: str = Field(unique=True, index=True)
    year_of_birth: Optional[int] = None


class Appointment(SQLModel, table=True):
    id: str = Field(primary_key=True)
    patient_id: str = Field(foreign_key="patient.id", index=True)
    doctor_id: str = Field(foreign_key="doctor.id", index=True)
    speciality: str
    visit_type: str  # new / follow_up
    date: dt.date = Field(index=True)
    start_time: dt.time
    end_time: dt.time
    status: str = "booked"  # booked / cancelled / completed
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.timezone.utc))
    cancelled_by: Optional[str] = None  # patient / staff
