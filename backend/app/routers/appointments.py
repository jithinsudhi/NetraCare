import datetime as dt
import threading
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from .. import clock, config, red_flags
from ..auth import User, current_user, require_role
from ..db import get_session
from ..models import Appointment, Doctor, Patient, UrgentCase
from ..rules import Refusal, check_booking, check_cancel, check_complete, to_time
from ..schemas import AppointmentOut, BookingOut, BookRequest, CompleteRequest
from .auth import get_or_create_patient

router = APIRouter(tags=["appointments"])

# Check-then-insert must be atomic or two requests could both pass the overlap check.
# A lock is enough for a single-process classroom app.
_book_lock = threading.Lock()


REASON_MAX = 300
# Shown word for word. Patients get this and nothing about the category or why.
EMERGENCY_MESSAGE = (
    "What you describe needs urgent attention. Please come to the clinic now or go to the nearest emergency "
    "department. Our staff have been notified."
)
CHECK_UNAVAILABLE_MESSAGE = (
    "We couldn't check your reason just now. Please try again, or call the clinic if it's urgent."
)


def _clean_reason(reason: Optional[str]) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise Refusal("REASON_REQUIRED", "Please tell us the reason for your visit.", 422)
    if len(reason) > REASON_MAX:
        raise Refusal("REASON_TOO_LONG", f"Please keep the reason to {REASON_MAX} characters or fewer.", 422)
    return reason


def _out(a: Appointment, session: Session, role: str) -> AppointmentOut:
    p, d = session.get(Patient, a.patient_id), session.get(Doctor, a.doctor_id)
    return AppointmentOut(
        id=a.id, patient_id=a.patient_id, patient_name=p.name if p else "", doctor_id=a.doctor_id,
        doctor_name=d.name if d else "", speciality=a.speciality, visit_type=a.visit_type, date=a.date,
        start_time=a.start_time.strftime("%H:%M"), end_time=a.end_time.strftime("%H:%M"), status=a.status,
        reason=a.reason, urgent=a.urgent and role != "patient",
    )


def _next_id(session: Session) -> str:
    # Only app ids (A...): past visits (V...) must not move the numbering.
    ids = [int(i[1:]) for i in session.exec(select(Appointment.id)).all() if i[0] == "A" and i[1:].isdigit()]
    return f"A{(max(ids) + 1 if ids else 1):03d}"


@router.post("/appointments", response_model=BookingOut, status_code=201)
def book(body: BookRequest, user: User = Depends(require_role("patient", "staff")), session: Session = Depends(get_session)):
    doctor = session.get(Doctor, body.doctor_id)
    if not doctor:
        raise Refusal("UNKNOWN_DOCTOR", "Doctor not found.", 404)

    # Decide who the appointment is for. A patient can only book for themselves.
    if user.role == "patient":
        if body.patient_id and body.patient_id != user.patient_id:
            raise Refusal("NOT_YOUR_APPOINTMENT", "You can only book for yourself.", 403)
        patient_id = user.patient_id
    elif body.patient_id:
        if not session.get(Patient, body.patient_id):
            raise Refusal("UNKNOWN_PATIENT", "Patient not found.", 404)
        patient_id = body.patient_id
    elif body.mobile:
        patient_id = get_or_create_patient(session, body.mobile, body.name or "", strict_name=False).id
    else:
        raise Refusal("PATIENT_REQUIRED", "Staff must give a patient id, or a mobile number and name.", 422)

    reason = _clean_reason(body.reason)

    # Safety check first: before any clinic rule, and outside the lock because the call is slow.
    try:
        flag = red_flags.check_red_flags(reason)
    except red_flags.CheckUnavailable:
        raise Refusal("CHECK_UNAVAILABLE", CHECK_UNAVAILABLE_MESSAGE, 503)

    case = None
    if flag.red_flag:
        # Committed at once: it must stand even if the booking is refused below.
        case = UrgentCase(patient_id=patient_id, reason=reason, category=flag.category, why=flag.why)
        session.add(case)
        session.commit()

    try:
        with _book_lock:
            check_booking(
                session, doctor=doctor, speciality=body.speciality, visit_type=body.visit_type,
                date=body.date, start=body.start_time, now=clock.now(), patient_id=patient_id,
            )
            start_min = body.start_time.hour * 60 + body.start_time.minute
            appt = Appointment(
                id=_next_id(session), patient_id=patient_id, doctor_id=doctor.id, speciality=body.speciality,
                visit_type=body.visit_type, date=body.date, start_time=body.start_time,
                end_time=to_time(start_min + config.DURATION_MIN[body.visit_type]), reason=reason,
                urgent=case is not None,
            )
            session.add(appt)
            if case:
                case.appointment_id = appt.id
                session.add(case)
            session.commit()
            session.refresh(appt)
    except Refusal as refusal:
        if case:
            refusal.emergency_message = EMERGENCY_MESSAGE
        raise
    return BookingOut(
        **_out(appt, session, user.role).model_dump(), emergency_message=EMERGENCY_MESSAGE if case else None,
    )


@router.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(
    date: Optional[dt.date] = None,
    doctor_id: Optional[str] = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    q = select(Appointment)
    # Role scoping is enforced here, on the server, regardless of what the screen asks for.
    if user.role == "patient":
        q = q.where(Appointment.patient_id == user.patient_id)
    elif user.role == "doctor":
        q = q.where(Appointment.doctor_id == user.doctor_id)
    elif doctor_id:
        q = q.where(Appointment.doctor_id == doctor_id)
    if date:
        q = q.where(Appointment.date == date)
    q = q.order_by(Appointment.date, Appointment.start_time)
    return [_out(a, session, user.role) for a in session.exec(q).all()]


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel(appointment_id: str, user: User = Depends(require_role("patient", "staff")), session: Session = Depends(get_session)):
    appt = session.get(Appointment, appointment_id)
    check_cancel(appt, role=user.role, patient_id=user.patient_id, now=clock.now())
    appt.status, appt.cancelled_by = "cancelled", user.role
    session.add(appt)
    session.commit()
    session.refresh(appt)
    return _out(appt, session, user.role)


@router.post("/appointments/{appointment_id}/complete", response_model=AppointmentOut)
def complete(
    appointment_id: str,
    body: Optional[CompleteRequest] = None,
    user: User = Depends(require_role("doctor")),
    session: Session = Depends(get_session),
):
    appt = session.get(Appointment, appointment_id)
    check_complete(appt, doctor_id=user.doctor_id)
    note = ((body.note if body else None) or "").strip()
    if not note:
        raise Refusal("NOTE_REQUIRED", "Please write a note before completing the visit.", 422)
    appt.status, appt.doctor_note = "completed", note
    session.add(appt)
    session.commit()
    session.refresh(appt)
    return _out(appt, session, user.role)
