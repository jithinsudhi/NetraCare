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
    request: Optional[str] = None  # latest late-change request, in words
    booked_via: str = "website"  # website / chat / staff / mcp
    intake_notes: Optional[str] = None  # doctors only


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
    source: str  # booking / chat / mcp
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


class ChatRequest(BaseModel):
    thread_id: str
    message: Optional[str] = None  # a typed message...
    confirm: Optional[bool] = None  # ...or the answer to the confirmation card


class PendingAction(BaseModel):
    summary: str


class ChatOut(BaseModel):
    type: Literal["reply", "emergency"]
    text: str
    sources: list[str] = Field(default_factory=list)  # added by code from the document search
    skills: list[str] = Field(default_factory=list)  # skills loaded in this turn, added by code
    partners: list[str] = Field(default_factory=list)  # partner systems that answered, added by code
    pending_action: Optional[PendingAction] = None


class RescheduleRequest(BaseModel):
    doctor_id: str
    date: dt.date
    start_time: dt.time


# Staff only.
class ApprovalOut(BaseModel):
    id: int
    action: str
    status: str
    appointment_id: str
    patient_name: str
    doctor_name: str
    speciality: str
    date: dt.date
    start_time: str
    new_doctor_name: Optional[str] = None
    new_date: Optional[dt.date] = None
    new_start: Optional[str] = None
    created_at: dt.datetime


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
