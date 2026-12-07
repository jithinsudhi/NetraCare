"""AI summary of a patient's records, for the treating doctor only."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from .. import clock, llm
from ..auth import User, require_role
from ..db import get_session
from ..models import Appointment, Doctor, Patient, PatientProfile
from ..rules import Refusal
from ..schemas import SummaryOut, VisitOut

router = APIRouter(tags=["summary"])

UNAVAILABLE = "Summary unavailable. See the notes below."


@router.get("/doctor/patients/{patient_id}/summary", response_model=SummaryOut)
def patient_summary(
    patient_id: str,
    appointment_id: str,
    user: User = Depends(require_role("doctor")),
    session: Session = Depends(get_session),
):
    # The opened appointment must be this doctor's and this patient's, and not cancelled
    # appointments only: a doctor cannot browse patients they are not seeing.
    opened = session.get(Appointment, appointment_id)
    seeing = session.exec(
        select(Appointment).where(
            Appointment.patient_id == patient_id, Appointment.doctor_id == user.doctor_id,
            Appointment.status != "cancelled",
        )
    ).first()
    patient = session.get(Patient, patient_id)
    if not opened or opened.patient_id != patient_id or opened.doctor_id != user.doctor_id or not seeing or not patient:
        raise Refusal("NOT_YOUR_PATIENT", "You can only open patients booked with you.", 403)

    completed = session.exec(
        select(Appointment)
        .where(Appointment.patient_id == patient_id, Appointment.status == "completed")
        .order_by(Appointment.date.desc(), Appointment.start_time.desc())
    ).all()
    visits = [
        VisitOut(
            date=a.date, doctor_name=session.get(Doctor, a.doctor_id).name, speciality=a.speciality,
            visit_type=a.visit_type, reason=a.reason, note=a.doctor_note,
        )
        for a in completed
    ]

    profile = session.get(PatientProfile, patient_id)
    record = llm.build_record(
        age=clock.now().year - patient.year_of_birth if patient.year_of_birth else None,
        general_health=profile.general_health if profile else None,
        allergies=profile.allergies if profile else None,
        todays_reason=opened.reason,
        visits=[
            {"date": v.date.isoformat(), "doctor": v.doctor_name, "speciality": v.speciality, "note": v.note}
            for v in visits
        ],
    )
    summary = llm.doctor_summary(record)
    return SummaryOut(summary=summary or UNAVAILABLE, available=summary is not None, visits=visits)
