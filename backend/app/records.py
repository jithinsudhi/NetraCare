"""The doctor summary for one patient. The website and the evals both call this."""
from typing import Optional

from sqlmodel import Session, select

from . import clock, llm, tracing
from .models import Appointment, Doctor, Patient, PatientProfile
from .schemas import VisitOut


def past_visits(session: Session, patient_id: str) -> list[VisitOut]:
    completed = session.exec(
        select(Appointment)
        .where(Appointment.patient_id == patient_id, Appointment.status == "completed")
        .order_by(Appointment.date.desc(), Appointment.start_time.desc())
    ).all()
    return [
        VisitOut(
            date=a.date, doctor_name=session.get(Doctor, a.doctor_id).name, speciality=a.speciality,
            visit_type=a.visit_type, reason=a.reason, note=a.doctor_note,
        )
        for a in completed
    ]


def summarise(session: Session, patient: Patient, todays_reason: Optional[str]) -> tuple[Optional[str], list[VisitOut], str]:
    """Return (summary or None, past visits, the record the model was given)."""
    visits = past_visits(session, patient.id)
    profile = session.get(PatientProfile, patient.id)
    record = llm.build_record(
        age=clock.now().year - patient.year_of_birth if patient.year_of_birth else None,
        general_health=profile.general_health if profile else None,
        allergies=profile.allergies if profile else None,
        todays_reason=todays_reason,
        visits=[
            {"date": v.date.isoformat(), "doctor": v.doctor_name, "speciality": v.speciality, "note": v.note}
            for v in visits
        ],
    )
    with tracing.trace("doctor summary", feature="summary", role="doctor", input={"record": record},
                       patient_id=patient.id) as traced:
        summary = llm.doctor_summary(record)
        traced["output"] = {"summary": summary}
    return summary, visits, record
