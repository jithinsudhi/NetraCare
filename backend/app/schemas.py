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


class FactOut(BaseModel):
    fact: str
    caveat: str
    fallback: bool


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


class BookingOut(AppointmentOut):
    emergency_message: Optional[str] = None  # set when the reason is a red flag


# Staff only.
class UrgentCaseOut(BaseModel):
    id: int
    patient_id: str
    patient_name: str
    mobile: str
    appointment_id: Optional[str]
    reason: str
    category: str
    why: str
    source: str  # booking / chat
    created_at: dt.datetime


class VisitOut(BaseModel):
    date: dt.date
    doctor_name: str
    speciality: str
    visit_type: str
    reason: Optional[str] = None
    note: Optional[str] = None


# Doctors only: carries doctor notes.
class SummaryOut(BaseModel):
    summary: str
    available: bool
    visits: list[VisitOut]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str


class ChatRequest(BaseModel):
    message: str  # length checked in the endpoint, for a plain refusal message
    history: list[ChatMessage] = Field(default_factory=list, max_length=50)  # only the last 6 are used


class ChatOut(BaseModel):
    type: Literal["answer", "unknown", "emergency", "booking", "not_eye", "off_topic"]
    text: str
    sources: list[str] = Field(default_factory=list)  # built by code from chunk metadata


# Staff only.
class SearchHit(BaseModel):
    chunk_id: str
    source: str
    section: str
    score: float


class SearchDebugOut(BaseModel):
    keyword: list[SearchHit]
    vector: list[SearchHit]
    hybrid: list[SearchHit]
    error: Optional[str] = None
