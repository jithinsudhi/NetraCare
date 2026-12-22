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
    # New columns must also be listed in db._NEW_COLUMNS so existing databases get them.
    reason: Optional[str] = Field(default=None, max_length=300)  # what the patient said
    doctor_note: Optional[str] = None  # doctors only: never send to a patient
    urgent: bool = False  # the red-flag check flagged the reason
    booked_via: str = "website"  # website / chat / staff / mcp
    intake_notes: Optional[str] = None  # the patient's own answers to the LASIK questions; doctors only


class PatientProfile(SQLModel, table=True):
    # Separate from Patient because load_core merges Patient rows on every startup.
    patient_id: str = Field(primary_key=True, foreign_key="patient.id")
    general_health: Optional[str] = None
    allergies: Optional[str] = None


class UrgentCase(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: str = Field(foreign_key="patient.id", index=True)
    appointment_id: Optional[str] = Field(default=None, foreign_key="appointment.id")
    reason: str
    category: str
    why: str
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.timezone.utc))
    seen_at: Optional[dt.datetime] = None
    source: str = "booking"  # booking / chat / mcp


class ApprovalRequest(SQLModel, table=True):
    """A patient's cancel or reschedule inside 2 hours, waiting for Staff."""

    id: Optional[int] = Field(default=None, primary_key=True)
    appointment_id: str = Field(foreign_key="appointment.id", index=True)
    patient_id: str = Field(foreign_key="patient.id", index=True)
    action: str  # cancel / reschedule
    new_doctor_id: Optional[str] = None  # reschedule only
    new_date: Optional[dt.date] = None
    new_start: Optional[dt.time] = None
    status: str = "pending"  # pending / approved / rejected
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.timezone.utc))
    decided_at: Optional[dt.datetime] = None
