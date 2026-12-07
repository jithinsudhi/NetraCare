import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    role: Literal["patient", "staff", "doctor"]
    mobile: Optional[str] = None
    name: Optional[str] = None
    doctor_id: Optional[str] = None


class LoginResponse(BaseModel):
    token: str
    role: str
    name: str
    patient_id: Optional[str] = None
    doctor_id: Optional[str] = None


class DoctorOut(BaseModel):
    id: str
    name: str
    specialities: list[str]


class PatientOut(BaseModel):
    id: str
    name: str
    mobile: str


class SlotsOut(BaseModel):
    doctor_id: str
    date: dt.date
    speciality: str
    visit_type: str
    slots: list[str]
    message: Optional[str] = None


class BookRequest(BaseModel):
    doctor_id: str
    speciality: str
    visit_type: Literal["new", "follow_up"] = "new"
    date: dt.date
    start_time: dt.time
    # Staff only: who the booking is for (existing id, or mobile + name for a walk-in).
    patient_id: Optional[str] = None
    mobile: Optional[str] = None
    name: Optional[str] = Field(default=None, max_length=100)
    # Required, but checked in the endpoint so the refusal has a plain message.
    reason: Optional[str] = None


class CompleteRequest(BaseModel):
    note: Optional[str] = None


# Deliberately has no doctor_note: patients receive this model.
class AppointmentOut(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    doctor_id: str
    doctor_name: str
    speciality: str
    visit_type: str
    date: dt.date
    start_time: str
    end_time: str
    status: str
    reason: Optional[str] = None
    urgent: bool = False  # always false for patients
