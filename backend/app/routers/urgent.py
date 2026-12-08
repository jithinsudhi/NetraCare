"""Urgent cases raised by the red-flag check. Staff only."""
import datetime as dt

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import User, require_role
from ..db import get_session
from ..models import Patient, UrgentCase
from ..rules import Refusal
from ..schemas import UrgentCaseOut

router = APIRouter(tags=["urgent"])


def _out(c: UrgentCase, session: Session) -> UrgentCaseOut:
    p = session.get(Patient, c.patient_id)
    return UrgentCaseOut(
        id=c.id, patient_id=c.patient_id, patient_name=p.name if p else "", mobile=p.mobile if p else "",
        appointment_id=c.appointment_id, reason=c.reason, category=c.category, why=c.why, source=c.source,
        created_at=c.created_at.replace(tzinfo=dt.timezone.utc),  # SQLite drops the zone
    )


@router.get("/urgent-cases", response_model=list[UrgentCaseOut])
def unseen_cases(_: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    q = select(UrgentCase).where(UrgentCase.seen_at == None).order_by(UrgentCase.id.desc())  # noqa: E711
    return [_out(c, session) for c in session.exec(q).all()]


@router.post("/urgent-cases/{case_id}/seen", response_model=UrgentCaseOut)
def mark_seen(case_id: int, _: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    case = session.get(UrgentCase, case_id)
    if not case:
        raise Refusal("NOT_FOUND", "Urgent case not found.", 404)
    if case.seen_at is None:
        case.seen_at = dt.datetime.now(dt.timezone.utc)
        session.add(case)
        session.commit()
        session.refresh(case)
    return _out(case, session)
