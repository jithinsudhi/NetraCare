import re

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import User, create_token
from ..db import get_session
from ..models import Doctor, Patient
from ..rules import Refusal
from ..schemas import LoginRequest, LoginResponse

router = APIRouter(tags=["auth"])


def next_patient_id(session: Session) -> str:
    ids = [int(p[1:]) for p in session.exec(select(Patient.id)).all() if p[1:].isdigit()]
    return f"P{(max(ids) + 1 if ids else 1):02d}"


def get_or_create_patient(session: Session, mobile: str, name: str, *, strict_name: bool) -> Patient:
    mobile, name = (mobile or "").strip(), (name or "").strip()
    if not re.fullmatch(r"\d{10}", mobile):
        raise Refusal("INVALID_MOBILE", "Mobile number must be exactly 10 digits.", 422)
    if not name:
        raise Refusal("NAME_REQUIRED", "Please enter a name.", 422)
    patient = session.exec(select(Patient).where(Patient.mobile == mobile)).first()
    if patient:
        if strict_name and patient.name.casefold() != name.casefold():
            raise Refusal("NAME_MISMATCH", "That name does not match this mobile number.", 401)
        return patient
    patient = Patient(id=next_patient_id(session), name=name, mobile=mobile)
    session.add(patient)
    session.commit()
    session.refresh(patient)
    return patient


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, session: Session = Depends(get_session)):
    if body.role == "patient":
        p = get_or_create_patient(session, body.mobile or "", body.name or "", strict_name=True)
        user = User(role="patient", name=p.name, patient_id=p.id)
    elif body.role == "doctor":
        d = session.get(Doctor, body.doctor_id or "")
        if not d:
            raise Refusal("UNKNOWN_DOCTOR", "Please pick a doctor from the list.", 422)
        user = User(role="doctor", name=d.name, doctor_id=d.id)
    else:
        if not (body.name or "").strip():
            raise Refusal("NAME_REQUIRED", "Please enter your name.", 422)
        user = User(role="staff", name=body.name.strip())
    return LoginResponse(
        token=create_token(user), role=user.role, name=user.name,
        patient_id=user.patient_id, doctor_id=user.doctor_id,
    )
