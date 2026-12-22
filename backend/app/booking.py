"""Book, cancel, reschedule and Staff approvals.

The website endpoints and the chat tools both come through here. The rules themselves stay in rules.py.
"""
import datetime as dt
import threading
from typing import Optional

from sqlmodel import Session, select

from . import clock, config, red_flags, tracing
from .models import Appointment, ApprovalRequest, Doctor, UrgentCase
from .rules import Refusal, check_booking, check_cancel, to_time

# Check-then-write must be atomic or two requests could both pass the overlap check.
# A lock is enough for a single-process classroom app.
_lock = threading.RLock()

REASON_MAX = 300
INTAKE_NOTES_MAX = 2000
# Shown word for word. Patients get this and nothing about the category or why.
EMERGENCY_MESSAGE = (
    "What you describe needs urgent attention. Please come to the clinic now or go to the nearest emergency "
    "department. Our staff have been notified."
)
CHECK_UNAVAILABLE_MESSAGE = (
    "We couldn't check your reason just now. Please try again, or call the clinic if it's urgent."
)
SENT_TO_STAFF_MESSAGE = (
    "This appointment starts in under 2 hours, so your request has gone to Staff. "
    "It stays booked until they approve it."
)


def clean_reason(reason: Optional[str]) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise Refusal("REASON_REQUIRED", "Please tell us the reason for your visit.", 422)
    if len(reason) > REASON_MAX:
        raise Refusal("REASON_TOO_LONG", f"Please keep the reason to {REASON_MAX} characters or fewer.", 422)
    return reason


def clean_intake_notes(notes: Optional[str]) -> Optional[str]:
    notes = (notes or "").strip()
    if len(notes) > INTAKE_NOTES_MAX:
        raise Refusal("INTAKE_NOTES_TOO_LONG", f"Please keep the intake notes to {INTAKE_NOTES_MAX} characters or fewer.", 422)
    return notes or None


def get_doctor(session: Session, doctor_id: str) -> Doctor:
    doctor = session.get(Doctor, doctor_id)
    if not doctor:
        raise Refusal("UNKNOWN_DOCTOR", "Doctor not found.", 404)
    return doctor


def _next_id(session: Session) -> str:
    # Only app ids (A...): past visits (V...) must not move the numbering.
    ids = [int(i[1:]) for i in session.exec(select(Appointment.id)).all() if i[0] == "A" and i[1:].isdigit()]
    return f"A{(max(ids) + 1 if ids else 1):03d}"


def _new_appointment(session: Session, *, start: dt.time, visit_type: str, **fields) -> Appointment:
    end = to_time(start.hour * 60 + start.minute + config.DURATION_MIN[visit_type])
    return Appointment(id=_next_id(session), start_time=start, end_time=end, visit_type=visit_type, **fields)


def book(
    session: Session, *, patient_id: str, doctor_id: str, speciality: str, visit_type: str,
    date: dt.date, start: dt.time, reason: Optional[str], via: str = "website", role: str = "patient",
    intake_notes: Optional[str] = None, book_when_flagged: bool = True,
) -> tuple[Appointment, bool]:
    """Return (appointment, red_flag). Raises Refusal; on a red flag the refusal carries emergency_message.

    via is where the booking came from: website, chat, staff or mcp. With book_when_flagged=False (partner apps)
    a red flag saves the urgent case and raises the RED_FLAG refusal: nothing is booked.
    """
    doctor = get_doctor(session, doctor_id)
    reason = clean_reason(reason)
    intake_notes = clean_intake_notes(intake_notes)
    source = via if via in ("chat", "mcp") else "booking"  # the urgent case's own label

    # Safety check first: before any clinic rule, and outside the lock because the call is slow.
    try:
        # Inside a chat turn this joins the chat's trace.
        with tracing.trace("red-flag check", feature="red_flag", role=role, input={"reason": reason},
                           patient_id=patient_id) as traced:
            flag = red_flags.check_red_flags(reason)
            traced["output"] = flag.model_dump()
    except red_flags.CheckUnavailable:
        raise Refusal("CHECK_UNAVAILABLE", CHECK_UNAVAILABLE_MESSAGE, 503)

    case = None
    if flag.red_flag:
        # Committed at once: it must stand even if the booking is refused below.
        case = UrgentCase(patient_id=patient_id, reason=reason, category=flag.category, why=flag.why, source=source)
        session.add(case)
        session.commit()

    if case and not book_when_flagged:
        refusal = Refusal("RED_FLAG", EMERGENCY_MESSAGE, 200, outcome="red_flag")
        refusal.emergency_message = EMERGENCY_MESSAGE
        raise refusal

    try:
        with _lock:
            check_booking(
                session, doctor=doctor, speciality=speciality, visit_type=visit_type,
                date=date, start=start, now=clock.now(), patient_id=patient_id,
            )
            appt = _new_appointment(
                session, patient_id=patient_id, doctor_id=doctor.id, speciality=speciality, visit_type=visit_type,
                date=date, start=start, reason=reason, urgent=case is not None, booked_via=via, intake_notes=intake_notes,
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
    return appt, case is not None


# --- Cancel and reschedule ---------------------------------------------------


def is_late(appt: Optional[Appointment], role: str, patient_id: Optional[str]) -> bool:
    """True if a patient's change must go to Staff. Every other refusal is raised."""
    try:
        check_cancel(appt, role=role, patient_id=patient_id, now=clock.now())
    except Refusal as refusal:
        if refusal.code != "INSIDE_2_HOURS":
            raise
        return True
    return False


def _send_to_staff(session: Session, appt: Appointment, action: str, **new_time) -> None:
    """Save the request (replacing a pending one) and raise the to_staff refusal."""
    request = session.exec(
        select(ApprovalRequest).where(ApprovalRequest.appointment_id == appt.id, ApprovalRequest.status == "pending")
    ).first() or ApprovalRequest(appointment_id=appt.id, patient_id=appt.patient_id, action=action)
    request.action = action
    for field in ("new_doctor_id", "new_date", "new_start"):
        setattr(request, field, new_time.get(field))
    session.add(request)
    session.commit()
    raise Refusal("INSIDE_2_HOURS", SENT_TO_STAFF_MESSAGE, 409, outcome="to_staff")


def cancel(session: Session, *, appointment_id: str, role: str, patient_id: Optional[str]) -> Appointment:
    with _lock:
        appt = session.get(Appointment, appointment_id)
        if is_late(appt, role, patient_id):
            _send_to_staff(session, appt, "cancel")
        appt.status, appt.cancelled_by = "cancelled", role
        session.add(appt)
        session.commit()
        session.refresh(appt)
        return appt


def reschedule(
    session: Session, *, appointment_id: str, role: str, patient_id: Optional[str],
    doctor_id: str, date: dt.date, start: dt.time,
) -> Appointment:
    """One action: both the cancel and the new booking happen, or neither does."""
    with _lock:
        appt = session.get(Appointment, appointment_id)
        late = is_late(appt, role, patient_id)
        doctor = get_doctor(session, doctor_id)
        try:
            # Check the new booking as if the old one were already cancelled. Nothing is committed yet.
            appt.status, appt.cancelled_by = "cancelled", role
            session.add(appt)
            session.flush()
            check_booking(
                session, doctor=doctor, speciality=appt.speciality, visit_type=appt.visit_type,
                date=date, start=start, now=clock.now(), patient_id=appt.patient_id,
            )
        except Refusal:
            session.rollback()
            raise
        if late:
            session.rollback()
            _send_to_staff(
                session, session.get(Appointment, appointment_id), "reschedule",
                new_doctor_id=doctor_id, new_date=date, new_start=start,
            )
        new = _new_appointment(
            session, patient_id=appt.patient_id, doctor_id=doctor.id, speciality=appt.speciality,
            visit_type=appt.visit_type, date=date, start=start, reason=appt.reason, urgent=appt.urgent,
            booked_via=appt.booked_via, intake_notes=appt.intake_notes,
        )
        session.add(new)
        session.commit()
        session.refresh(new)
        return new


# --- Staff approvals ---------------------------------------------------------


def pending_requests(session: Session, patient_id: Optional[str] = None) -> list[tuple[ApprovalRequest, Appointment]]:
    """Requests still waiting. One whose appointment is no longer booked has nothing left to approve."""
    q = (
        select(ApprovalRequest, Appointment)
        .join(Appointment, Appointment.id == ApprovalRequest.appointment_id)
        .where(ApprovalRequest.status == "pending", Appointment.status == "booked")
        .order_by(ApprovalRequest.id)
    )
    if patient_id:
        q = q.where(ApprovalRequest.patient_id == patient_id)
    return list(session.exec(q).all())


def request_label(session: Session, appt: Appointment) -> Optional[str]:
    """The latest request on an appointment, in words, or None."""
    r = session.exec(
        select(ApprovalRequest).where(ApprovalRequest.appointment_id == appt.id).order_by(ApprovalRequest.id.desc())
    ).first()
    if not r or (r.status == "pending" and appt.status != "booked"):
        return None
    state = "waiting for Staff" if r.status == "pending" else r.status
    return f"{r.action.capitalize()} request {state}"


def decide(session: Session, request_id: int, *, approve: bool) -> ApprovalRequest:
    with _lock:
        request = session.get(ApprovalRequest, request_id)
        if not request:
            raise Refusal("NOT_FOUND", "Request not found.", 404)
        if request.status != "pending":
            raise Refusal("ALREADY_DECIDED", f"This request was already {request.status}.")
        if approve:
            # Carried out as Staff, so the 2-hour limit does not apply; every booking rule still does.
            if request.action == "cancel":
                cancel(session, appointment_id=request.appointment_id, role="staff", patient_id=None)
            else:
                reschedule(
                    session, appointment_id=request.appointment_id, role="staff", patient_id=None,
                    doctor_id=request.new_doctor_id, date=request.new_date, start=request.new_start,
                )
        request.status = "approved" if approve else "rejected"
        request.decided_at = dt.datetime.now(dt.timezone.utc)
        session.add(request)
        session.commit()
        session.refresh(request)
        return request
