"""Late cancel and reschedule requests. Staff only."""
import datetime as dt

from fastapi import APIRouter, Depends
from sqlmodel import Session

from .. import booking
from ..auth import User, require_role
from ..db import get_session
from ..models import Appointment, ApprovalRequest, Doctor, Patient
from ..schemas import ApprovalOut

router = APIRouter(tags=["approvals"])


def _out(r: ApprovalRequest, a: Appointment, session: Session) -> ApprovalOut:
    patient, doctor = session.get(Patient, r.patient_id), session.get(Doctor, a.doctor_id)
    new_doctor = session.get(Doctor, r.new_doctor_id) if r.new_doctor_id else None
    return ApprovalOut(
        id=r.id, action=r.action, status=r.status, appointment_id=a.id,
        patient_name=patient.name if patient else "", doctor_name=doctor.name if doctor else "",
        speciality=a.speciality, date=a.date, start_time=a.start_time.strftime("%H:%M"),
        new_doctor_name=new_doctor.name if new_doctor else None, new_date=r.new_date,
        new_start=r.new_start.strftime("%H:%M") if r.new_start else None,
        created_at=r.created_at.replace(tzinfo=dt.timezone.utc),  # SQLite drops the zone
    )


@router.get("/staff/approvals", response_model=list[ApprovalOut])
def waiting(_: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    return [_out(r, a, session) for r, a in booking.pending_requests(session)]


def _decide(session: Session, request_id: int, approve: bool) -> ApprovalOut:
    r = booking.decide(session, request_id, approve=approve)
    return _out(r, session.get(Appointment, r.appointment_id), session)


@router.post("/staff/approvals/{request_id}/approve", response_model=ApprovalOut)
def approve(request_id: int, _: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    return _decide(session, request_id, True)


@router.post("/staff/approvals/{request_id}/reject", response_model=ApprovalOut)
def reject(request_id: int, _: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    return _decide(session, request_id, False)
