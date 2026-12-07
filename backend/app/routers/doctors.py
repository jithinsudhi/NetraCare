from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import User, current_user, require_role
from ..db import get_session
from ..models import Doctor, Patient
from ..schemas import DoctorOut, PatientOut

router = APIRouter(tags=["directory"])


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(session: Session = Depends(get_session)):
    """Public: used by the doctor login picker and by patients choosing a doctor."""
    docs = session.exec(select(Doctor).order_by(Doctor.id)).all()
    return [DoctorOut(id=d.id, name=d.name, specialities=d.speciality_list) for d in docs]


@router.get("/patients", response_model=list[PatientOut])
def list_patients(_: User = Depends(require_role("staff")), session: Session = Depends(get_session)):
    """Staff only, for choosing who to book for."""
    return session.exec(select(Patient).order_by(Patient.id)).all()
