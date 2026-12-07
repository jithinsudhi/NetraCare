import datetime as dt
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from .. import clock
from ..auth import User, current_user
from ..db import get_session
from ..models import Doctor
from ..rules import Refusal
from ..schemas import SlotsOut
from ..slots import free_slots

router = APIRouter(tags=["slots"])


@router.get("/slots", response_model=SlotsOut)
def get_slots(
    doctor_id: str,
    date: dt.date,
    speciality: str,
    visit_type: Literal["new", "follow_up"] = "new",
    patient_id: Optional[str] = None,  # staff may pass this to apply that patient's rules
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    doctor = session.get(Doctor, doctor_id)
    if not doctor:
        raise Refusal("UNKNOWN_DOCTOR", "Doctor not found.", 404)
    if user.role == "patient":
        patient_id = user.patient_id
    elif user.role == "doctor":
        patient_id = None
    slots, message = free_slots(
        session, doctor=doctor, speciality=speciality, visit_type=visit_type,
        date=date, now=clock.now(), patient_id=patient_id,
    )
    return SlotsOut(doctor_id=doctor_id, date=date, speciality=speciality, visit_type=visit_type, slots=slots, message=message)
