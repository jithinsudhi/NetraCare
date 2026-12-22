"""The agent's tools. They call the same functions as the endpoints and never check a rule themselves.

The patient always comes from the graph config (set from the login), never from the model.
"""
import datetime as dt
import json
import logging
from typing import Annotated, Literal, Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from langgraph.types import interrupt
from sqlmodel import Session, select

from . import booking, clock, config as settings, lab, rag, skills
from .db import engine
from .models import Appointment, Doctor, WeeklySchedule
from .rules import DAYS, Refusal, check_booking
from .slots import day_slots

log = logging.getLogger(__name__)

Speciality = Literal[
    "General", "Cataract", "Glaucoma", "Retina", "Cornea", "Refractive", "Dry eye", "Paediatric", "Squint",
]
VisitType = Literal["new", "follow_up"]
MAX_SLOTS = 10
MAX_UNAVAILABLE = 6
# Patient-specific rules: find_slots reports these beside the doctor's free times.
_PATIENT_RULES = {"ACTIVE_BOOKING_EXISTS", "NO_PREVIOUS_VISIT", "FOLLOW_UP_DIFFERENT_DOCTOR"}


def _patient(config: RunnableConfig) -> str:
    return config["configurable"]["patient_id"]


def when(date: dt.date, time: dt.time) -> str:
    """For example: Fri 13 Nov, 9:00 AM"""
    return f"{date:%a} {date.day} {date:%b}, {time.strftime('%I:%M %p').lstrip('0')}"


def _refused(refusal: Refusal) -> dict:
    return {"result": refusal.outcome, "reason_code": refusal.code, "message": refusal.message}


def _date(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise Refusal("INVALID_DATE", "The date must be given as YYYY-MM-DD.")


def _time(text: str) -> dt.time:
    try:
        return dt.time.fromisoformat(text.zfill(5))
    except ValueError:
        raise Refusal("INVALID_START_TIME", "The start time must be given as HH:MM, 24-hour.")


def appointment_row(session: Session, a: Appointment) -> dict:
    doctor = session.get(Doctor, a.doctor_id)
    return {
        "appointment_id": a.id, "doctor_id": a.doctor_id, "doctor": doctor.name if doctor else a.doctor_id,
        "speciality": a.speciality, "visit_type": a.visit_type, "date": a.date.isoformat(),
        "day": f"{a.date:%A}", "start_time": a.start_time.strftime("%H:%M"),
    }


def upcoming(session: Session, patient_id: str) -> list[Appointment]:
    return list(session.exec(
        select(Appointment)
        .where(Appointment.patient_id == patient_id, Appointment.status == "booked",
               Appointment.date >= clock.now().date())
        .order_by(Appointment.date, Appointment.start_time)
    ).all())


# --- Read-only tools ---------------------------------------------------------


@tool(response_format="content_and_artifact")
def search_clinic_docs(question: str):
    """Answer a question about the clinic, fees, policies, procedures or doctors, or suggest a speciality for an eye problem, from the clinic documents. Give one standalone question."""
    try:
        result = rag.answer_question(question, rag.hybrid_search(question))
    except Exception as exc:
        log.warning("Document search failed: %s", type(exc).__name__)
        return json.dumps({"result": "error", "message": "The clinic documents can't be searched just now."}), None
    answered = result["type"] == "answer"
    content = {"answered": answered, "answer": result["text"]}
    # The sources travel beside the message: code shows them, the model never sees them.
    return json.dumps(content), {"kind": "docs", "type": result["type"], "answered": answered, **result}


@tool
def list_doctors() -> list[dict]:
    """List the doctors with their IDs, specialities and OPD (bookable) days."""
    with Session(engine) as session:
        out = []
        for doctor in session.exec(select(Doctor).order_by(Doctor.id)).all():
            rows = session.exec(select(WeeklySchedule).where(
                WeeklySchedule.doctor_id == doctor.id, WeeklySchedule.status == "OPD")).all()
            opd = {}
            for r in rows:
                opd.setdefault(r.day, []).append(r.session)
            out.append({
                "doctor_id": doctor.id, "name": doctor.name, "specialities": doctor.speciality_list,
                "opd": ", ".join(f"{day} {'+'.join(sorted(opd[day]))}" for day in DAYS if day in opd),
            })
        return out


def search_slots(
    visit_type: str, date_from: str, date_to: str, *, speciality: Optional[str] = None,
    doctor_id: Optional[str] = None, session_of_day: Optional[str] = None, patient_id: Optional[str] = None,
    limit: int = MAX_SLOTS,
) -> dict:
    """Free start times, earliest first. Shared by the chat agent and the MCP server.

    With a patient_id the result also says if booking one more would be refused for that patient.
    """
    try:
        first, last = _date(date_from), _date(date_to)
        if not speciality and not doctor_id:
            raise Refusal("MISSING_DETAILS", "Give a speciality or a doctor.")
        with Session(engine) as session:
            if doctor_id:
                doctors = [booking.get_doctor(session, doctor_id)]
            else:
                doctors = [d for d in session.exec(select(Doctor).order_by(Doctor.id)).all()
                           if speciality in d.speciality_list]
            now = clock.now()
            first = max(first, now.date())
            horizon = now.date() + dt.timedelta(days=settings.BOOKING_WINDOW_DAYS)
            # One day past the window, so a request beyond it gets the rule's own refusal.
            last = min(max(last, first), max(first, horizon + dt.timedelta(days=1)))
            found, unavailable, patient_rule, seen = [], [], None, set()
            day = first
            while day <= last and len(found) < limit:
                todays = []
                for doctor in doctors:
                    wanted = speciality or doctor.speciality_list[0]
                    times, refusal = day_slots(
                        session, doctor=doctor, speciality=wanted, visit_type=visit_type,
                        date=day, now=now, patient_id=None,
                    )
                    if session_of_day:
                        times = [t for t in times if (t < "13:00") == (session_of_day == "AM")]
                    todays += [(t, doctor, wanted) for t in times]
                    if refusal and (refusal.code, doctor.id) not in seen:
                        seen.add((refusal.code, doctor.id))
                        unavailable.append({"date": day.isoformat(), "doctor": doctor.name,
                                            "reason_code": refusal.code, "message": refusal.message})
                    elif not refusal and not times and session_of_day:
                        unavailable.append({"date": day.isoformat(), "doctor": doctor.name, "reason_code": "NONE_FREE",
                                            "message": f"{doctor.name} has no free {session_of_day} time that day."})
                for time, doctor, wanted in sorted(todays, key=lambda x: (x[0], x[1].id)):
                    if len(found) == limit:
                        break
                    found.append({"doctor_id": doctor.id, "doctor": doctor.name, "speciality": wanted,
                                  "date": day.isoformat(), "day": f"{day:%A}", "time": time})
                    # Asked as "new" first: otherwise a follow-up rule hides "you already have this booking".
                    for kind in dict.fromkeys(("new", visit_type)):
                        if patient_rule is not None or patient_id is None:
                            break
                        try:
                            check_booking(
                                session, doctor=doctor, speciality=wanted, visit_type=kind, date=day,
                                start=dt.time.fromisoformat(time), now=now, patient_id=patient_id,
                            )
                        except Refusal as r:
                            if r.code in _PATIENT_RULES:
                                patient_rule = {"reason_code": r.code, "message": r.message}
                day += dt.timedelta(days=1)
    except Refusal as refusal:
        return _refused(refusal)
    out = {"result": "ok" if found else "none_free", "visit_type": visit_type,
           "minutes": settings.DURATION_MIN[visit_type], "slots": found,
           "unavailable": unavailable[:MAX_UNAVAILABLE]}
    if patient_rule:
        out["booking_a_new_one_would_be_refused"] = patient_rule
    return out


@tool
def find_slots(
    visit_type: VisitType,
    date_from: str,
    date_to: str,
    config: RunnableConfig,
    speciality: Optional[Speciality] = None,
    doctor_id: Optional[str] = None,
    session_of_day: Optional[Literal["AM", "PM"]] = None,
) -> dict:
    """Find free start times (at most 10, earliest first) for a speciality or a doctor between two dates (YYYY-MM-DD). session_of_day is AM or PM."""
    return search_slots(
        visit_type, date_from, date_to, speciality=speciality, doctor_id=doctor_id,
        session_of_day=session_of_day, patient_id=_patient(config),
    )


@tool
def my_appointments(config: RunnableConfig) -> dict:
    """List this patient's upcoming appointments with their IDs, and any requests waiting for Staff."""
    patient_id = _patient(config)
    with Session(engine) as session:
        return {
            "upcoming": [appointment_row(session, a) for a in upcoming(session, patient_id)],
            "waiting_for_staff": [
                {"appointment_id": a.id, "action": r.action}
                for r, a in booking.pending_requests(session, patient_id)
            ],
        }


# --- Actions: each one pauses for the patient before it calls the API ---------


def _result(action: str, payload: dict, **flags):
    return json.dumps(payload), {"kind": "action", "action": action, **payload, **flags}


def _not_alone(state: dict) -> bool:
    # Resuming after a confirmation re-runs the whole tools step, so an action must be the only call in it.
    return len(state["messages"][-1].tool_calls) > 1


_ONE_AT_A_TIME = {"result": "not_run", "message": "Call this action on its own, after other tools have returned."}


def _confirm(action: str, summary: str):
    """Pause the graph. Returns None to go ahead, or the result to give back if the patient did not confirm."""
    answer = interrupt({"action": action, "summary": summary})
    if answer == "yes":
        return None
    return _result(
        action, {"result": "declined", "message": "The patient did not confirm. Nothing changed."},
        superseded=answer == "superseded",
    )


@tool(response_format="content_and_artifact")
def book_appointment(
    doctor_id: str, speciality: Speciality, visit_type: VisitType, date: str, start_time: str, reason: str,
    config: RunnableConfig, state: Annotated[dict, InjectedState], intake_notes: Optional[str] = None,
):
    """Book a new appointment for this patient. date is YYYY-MM-DD, start_time is HH:MM, reason is the patient's own words. intake_notes is only for the LASIK intake skill. The patient is asked to confirm."""
    if _not_alone(state):
        return _result("book", _ONE_AT_A_TIME)
    patient_id = _patient(config)
    try:
        day, start, reason = _date(date), _time(start_time), booking.clean_reason(reason)
        with Session(engine) as session:
            doctor_name = booking.get_doctor(session, doctor_id).name
        label = "follow-up" if visit_type == "follow_up" else "new consultation"
        summary = (f"Book {doctor_name}, {speciality} {label}, {when(day, start)} "
                   f"({settings.DURATION_MIN[visit_type]} min)?")
        declined = _confirm("book", summary)
        if declined:
            return declined
        with Session(engine) as session:
            appt, red_flag = booking.book(
                session, patient_id=patient_id, doctor_id=doctor_id, speciality=speciality, visit_type=visit_type,
                date=day, start=start, reason=reason, via="chat", intake_notes=intake_notes,
            )
            payload = {"result": "booked", "message": f"Booked: {doctor_name}, {speciality} {label}, {when(day, start)}.",
                       **appointment_row(session, appt)}
        return _result("book", payload, emergency=red_flag)
    except Refusal as refusal:
        return _result("book", _refused(refusal), emergency=bool(getattr(refusal, "emergency_message", None)))


def _own_appointment(session: Session, appointment_id: str, patient_id: str) -> tuple[Appointment, bool]:
    """(appointment, goes_to_staff). Raises the rules' refusal, which reveals nothing about others' appointments."""
    appt = session.get(Appointment, appointment_id)
    late = booking.is_late(appt, "patient", patient_id)
    return appt, late


def _describe(session: Session, appt: Appointment) -> str:
    return f"{appt.speciality} with {session.get(Doctor, appt.doctor_id).name}, {when(appt.date, appt.start_time)}"


_LATE_NOTE = " It starts in under 2 hours, so this goes to Staff for approval."


@tool(response_format="content_and_artifact")
def cancel_appointment(appointment_id: str, config: RunnableConfig, state: Annotated[dict, InjectedState]):
    """Cancel one of this patient's appointments, by appointment ID. The patient is asked to confirm."""
    if _not_alone(state):
        return _result("cancel", _ONE_AT_A_TIME)
    patient_id = _patient(config)
    try:
        with Session(engine) as session:
            appt, late = _own_appointment(session, appointment_id, patient_id)
            description = _describe(session, appt)
        declined = _confirm("cancel", f"Cancel {description}?" + (_LATE_NOTE if late else ""))
        if declined:
            return declined
        with Session(engine) as session:
            booking.cancel(session, appointment_id=appointment_id, role="patient", patient_id=patient_id)
        return _result("cancel", {"result": "cancelled", "message": f"Cancelled: {description}."})
    except Refusal as refusal:
        return _result("cancel", _refused(refusal))


@tool(response_format="content_and_artifact")
def reschedule_appointment(
    appointment_id: str, doctor_id: str, date: str, start_time: str,
    config: RunnableConfig, state: Annotated[dict, InjectedState],
):
    """Move one of this patient's appointments to a new doctor, date (YYYY-MM-DD) and start time (HH:MM) in one step. The patient is asked to confirm."""
    if _not_alone(state):
        return _result("reschedule", _ONE_AT_A_TIME)
    patient_id = _patient(config)
    try:
        day, start = _date(date), _time(start_time)
        with Session(engine) as session:
            appt, late = _own_appointment(session, appointment_id, patient_id)
            doctor_name = booking.get_doctor(session, doctor_id).name
            old = _describe(session, appt)
        summary = f"Move {old} to {doctor_name}, {when(day, start)}?"
        declined = _confirm("reschedule", summary + (_LATE_NOTE if late else ""))
        if declined:
            return declined
        with Session(engine) as session:
            new = booking.reschedule(
                session, appointment_id=appointment_id, role="patient", patient_id=patient_id,
                doctor_id=doctor_id, date=day, start=start,
            )
            payload = {"result": "rescheduled", "message": f"Moved to {doctor_name}, {when(day, start)}.",
                       **appointment_row(session, new)}
        return _result("reschedule", payload)
    except Refusal as refusal:
        return _result("reschedule", _refused(refusal))


# --- Skills and the partner lab -----------------------------------------------


@tool(response_format="content_and_artifact")
def load_skill(name: str):
    """Load the full instructions of one skill, by its name from the Available skills list. Do this before answering a question the skill covers."""
    try:
        return skills.load(name), {"kind": "skill", "name": name}
    except skills.SkillError as error:
        return json.dumps({"result": "refused", "message": str(error)}), None


@tool(response_format="content_and_artifact")
def read_skill_file(name: str, file: str):
    """Read one extra file that a loaded skill points to, for example read_skill_file("cataract-surgery-care", "post-op-guide.md")."""
    try:
        return skills.read_file(name, file), {"kind": "skill", "name": name}
    except skills.SkillError as error:
        return json.dumps({"result": "refused", "message": str(error)}), None


TOOLS = [
    search_clinic_docs, list_doctors, find_slots, my_appointments,
    book_appointment, cancel_appointment, reschedule_appointment,
    load_skill, read_skill_file, lab.get_lab_test_info,
]
