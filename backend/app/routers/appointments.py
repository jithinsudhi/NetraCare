import datetime as dt
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from .. import booking
from ..auth import User, current_user, require_role
from ..booking import CHECK_UNAVAILABLE_MESSAGE, EMERGENCY_MESSAGE, _next_id  # noqa: F401  (also used by tests)
from ..db import get_session
from ..models import Appointment, Doctor, Patient
from ..rules import Refusal, check_complete
from ..schemas import AppointmentOut, BookingOut, BookRequest, CompleteRequest, RescheduleRequest
from .auth import get_or_create_patient

router = APIRouter(tags=["appointments"])


def _out(a: Appointment, session: Session, role: str) -> AppointmentOut:
    p, d = session.get(Patient, a.patient_id), session.get(Doctor, a.doctor_id)
    return AppointmentOut(
        id=a.id, patient_id=a.patient_id, patient_name=p.name if p else "", doctor_id=a.doctor_id,
        doctor_name=d.name if d else "", speciality=a.speciality, visit_type=a.visit_type, date=a.date,
        start_time=a.start_time.strftime("%H:%M"), end_time=a.end_time.strftime("%H:%M"), status=a.status,
        reason=a.reason, urgent=a.urgent and role != "patient", request=booking.request_label(session, a),
        booked_via=a.booked_via, intake_notes=a.intake_notes if role == "doctor" else None,
    )


@router.post("/appointments", response_model=BookingOut, status_code=201)
def book(body: BookRequest, user: User = Depends(require_role("patient", "staff")), session: Session = Depends(get_session)):
    booking.get_doctor(session, body.doctor_id)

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

    appt, red_flag = booking.book(
        session, patient_id=patient_id, doctor_id=body.doctor_id, speciality=body.speciality,
        visit_type=body.visit_type, date=body.date, start=body.start_time, reason=body.reason, role=user.role,
        via="staff" if user.role == "staff" else "website",
    )
    return BookingOut(
        **_out(appt, session, user.role).model_dump(), emergency_message=EMERGENCY_MESSAGE if red_flag else None,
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
    appt = booking.cancel(session, appointment_id=appointment_id, role=user.role, patient_id=user.patient_id)
    return _out(appt, session, user.role)


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule(
    appointment_id: str,
    body: RescheduleRequest,
    user: User = Depends(require_role("patient", "staff")),
    session: Session = Depends(get_session),
):
    appt = booking.reschedule(
        session, appointment_id=appointment_id, role=user.role, patient_id=user.patient_id,
        doctor_id=body.doctor_id, date=body.date, start=body.start_time,
    )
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
