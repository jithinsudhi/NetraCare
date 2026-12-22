"""What partner apps can do through the MCP server: find free slots and book a new consultation.

Both go through the same code as the website and the chat: tools.search_slots and booking.book. No rule is
checked here. A partner never sees appointments, notes, summaries or any patient's details.
"""
import datetime as dt
import re
from typing import Optional

from sqlmodel import Session, select

from . import booking, clock, tools, tracing
from .db import engine
from .models import Patient, UrgentCase
from .routers.auth import next_patient_id
from .rules import Refusal

RED_FLAG_NOTE = "No appointment was booked. The partner app must show this message to the patient exactly as it is."
MAX_DAYS_SLOTS = 60  # free start times in one answer, earliest first


def _refused(refusal: Refusal) -> dict:
    return {"status": "refused", "reason_code": refusal.code, "message": refusal.message}


def find_slots(speciality: str, date: str, date_to: Optional[str] = None, doctor_id: Optional[str] = None,
               session_of_day: Optional[str] = None) -> dict:
    """Free 20-minute starts for a new consultation, grouped by doctor and day. Never an error for 'no slots'."""
    with tracing.trace("mcp find_slots", feature="mcp", role="partner", input={
            "speciality": speciality, "date": date, "date_to": date_to, "doctor_id": doctor_id}) as traced:
        found = tools.search_slots("new", date, date_to or date, speciality=speciality, doctor_id=doctor_id,
                                   session_of_day=session_of_day, limit=MAX_DAYS_SLOTS)
        if found.get("result") == "refused":
            out = {"status": "refused", "reason_code": found["reason_code"], "message": found["message"]}
        else:
            grouped: dict[tuple, dict] = {}
            for slot in found["slots"]:
                key = (slot["date"], slot["doctor_id"])
                entry = grouped.setdefault(key, {
                    "date": slot["date"], "day": slot["day"], "doctor_id": slot["doctor_id"],
                    "doctor": slot["doctor"], "speciality": slot["speciality"], "start_times": []})
                entry["start_times"].append(slot["time"])
            out = {"status": "ok" if grouped else "none_free", "minutes": found["minutes"],
                   "available": list(grouped.values()), "unavailable": found["unavailable"]}
            out["message"] = (
                "Free start times for a 20-minute new consultation." if grouped else
                "No free slots for that. " + " ".join(u["message"] for u in found["unavailable"][:3])).strip()
        traced["output"] = {k: out[k] for k in ("status", "message") if k in out}
        return out


def _patient(session: Session, mobile: str, name: str) -> tuple[Patient, bool]:
    """Find the patient by mobile and name, as at website login. (patient, was_created)."""
    mobile, name = (mobile or "").strip(), " ".join((name or "").split())
    if not re.fullmatch(r"\d{10}", mobile):
        raise Refusal("INVALID_MOBILE", "Mobile number must be exactly 10 digits.", 422)
    if not name or len(name) > 100:
        raise Refusal("NAME_REQUIRED", "Please give the patient's name (up to 100 characters).", 422)
    patient = session.exec(select(Patient).where(Patient.mobile == mobile)).first()
    if patient:
        if patient.name.casefold() != name.casefold():
            raise Refusal("PATIENT_DETAILS_MISMATCH",
                          "That mobile number belongs to a patient with a different name. Nothing was booked.")
        return patient, False
    patient = Patient(id=next_patient_id(session), name=name, mobile=mobile)
    session.add(patient)
    session.commit()
    session.refresh(patient)
    return patient, True


def book_appointment(patient_name: str, mobile: str, speciality: str, doctor_id: str, date: str, start_time: str,
                     reason: str) -> dict:
    with tracing.trace("mcp book_appointment", feature="mcp", role="partner", input={
            "speciality": speciality, "doctor_id": doctor_id, "date": date, "start_time": start_time,
            "reason": reason}) as traced:
        out = _book(patient_name, mobile, speciality, doctor_id, date, start_time, reason)
        traced["output"] = {k: out[k] for k in ("status", "reason_code") if k in out}
        return out


def _book(patient_name, mobile, speciality, doctor_id, date, start_time, reason) -> dict:
    created = None
    try:
        day, start = tools._date(date), tools._time(start_time)
        with Session(engine) as session:
            patient, was_created = _patient(session, mobile, patient_name)
            created = patient.id if was_created else None
            appt, _ = booking.book(
                session, patient_id=patient.id, doctor_id=doctor_id, speciality=speciality, visit_type="new",
                date=day, start=start, reason=reason, via="mcp", role="partner", book_when_flagged=False,
            )
            row = tools.appointment_row(session, appt)
        return {
            "status": "booked",
            "message": f"Booked: {row['doctor']}, {speciality} new consultation, {tools.when(day, start)}.",
            "appointment": {**row, "end_time": appt.end_time.strftime("%H:%M")},
        }
    except Refusal as refusal:
        if created:
            _forget_new_patient(created)
        if refusal.code == "RED_FLAG":
            return {"status": "red_flag", "reason_code": "RED_FLAG", "message": booking.EMERGENCY_MESSAGE,
                    "note": RED_FLAG_NOTE}
        return _refused(refusal)


def _forget_new_patient(patient_id: str) -> None:
    """A refused booking must not leave a new patient record behind (unless an urgent case refers to it)."""
    with Session(engine) as session:
        if session.exec(select(UrgentCase).where(UrgentCase.patient_id == patient_id)).first():
            return
        patient = session.get(Patient, patient_id)
        if patient:
            session.delete(patient)
            session.commit()
