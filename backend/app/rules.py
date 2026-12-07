"""ALL clinic rules live here. Every endpoint (and the slot generator) calls these functions.

Checks run in a fixed order and the first failure wins; the order matches the
reason codes expected by data/stretch/rule_tests.csv.
"""
import datetime as dt
from typing import Optional

from sqlmodel import Session, select

from . import config
from .models import Appointment, Doctor, Holiday, Patient, WeeklySchedule

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class Refusal(Exception):
    """A rule was broken. Rendered as a JSON response by main.py."""

    def __init__(self, code: str, message: str, status_code: int = 409, outcome: str = "refused"):
        self.code, self.message, self.status_code, self.outcome = code, message, status_code, outcome
        super().__init__(message)


def _fmt_date(d: dt.date) -> str:
    return d.strftime("%A %d %b %Y")


def _mins(t: dt.time) -> int:
    return t.hour * 60 + t.minute


def to_time(minutes: int) -> dt.time:
    return dt.time(minutes // 60, minutes % 60)


def _session_of(minute: int) -> Optional[str]:
    for name, (s, e) in config.SESSIONS.items():
        if s <= minute < e:
            return name
    return None


def check_booking(
    session: Session,
    *,
    doctor: Doctor,
    speciality: str,
    visit_type: str,
    date: dt.date,
    start: dt.time,
    now: dt.datetime,
    patient_id: Optional[str] = None,
) -> None:
    """Raise Refusal if the booking breaks any rule. patient_id=None skips patient-specific rules (used for slot lists)."""
    duration = config.DURATION_MIN[visit_type]
    start_min = _mins(start)
    end_min = start_min + duration

    # 1. 10-minute marks
    if start.minute % config.SLOT_STEP_MIN != 0 or start.second:
        raise Refusal("INVALID_START_TIME", "Appointments must start on a 10-minute mark (for example 9:00, 9:10, 9:20).")

    # 2-3. booking window
    if dt.datetime.combine(date, start) <= now:
        raise Refusal("IN_PAST", "That time has already passed. Please choose a later time.")
    if date > now.date() + dt.timedelta(days=config.BOOKING_WINDOW_DAYS):
        raise Refusal("BEYOND_30_DAYS", f"Bookings can be made up to {config.BOOKING_WINDOW_DAYS} days ahead only.")

    # 4-5. clinic open
    if date.weekday() == 6:
        raise Refusal("CLINIC_CLOSED", "The clinic is closed on Sundays.")
    holiday = session.get(Holiday, date)
    if holiday:
        raise Refusal("HOLIDAY", f"The clinic is closed on {_fmt_date(date)} ({holiday.name}).")

    # 6-7. inside a session
    sess = _session_of(start_min)
    if sess is None:
        raise Refusal("OUTSIDE_SESSION", "The clinic sees patients 9:00 AM to 1:00 PM and 2:00 PM to 6:00 PM.")
    if end_min > config.SESSIONS[sess][1]:
        end_label = to_time(config.SESSIONS[sess][1]).strftime("%I:%M %p").lstrip("0")
        raise Refusal("ENDS_AFTER_SESSION", f"That visit would end after the session closes at {end_label}. Choose an earlier time.")

    # 8-9. doctor schedule
    day = DAYS[date.weekday()]
    sched = session.exec(
        select(WeeklySchedule).where(
            WeeklySchedule.doctor_id == doctor.id, WeeklySchedule.day == day, WeeklySchedule.session == sess
        )
    ).first()
    status = sched.status if sched else "OFF"
    if status == "OFF":
        raise Refusal("DOCTOR_OFF", f"{doctor.name} is not at the clinic on {date.strftime('%A')}s ({'morning' if sess == 'AM' else 'afternoon'}).")
    if status == "SURGERY":
        raise Refusal("SURGERY_SESSION", f"{doctor.name} is in surgery on {date.strftime('%A')} {'mornings' if sess == 'AM' else 'afternoons'}.")

    # 10. speciality
    if speciality not in doctor.speciality_list:
        raise Refusal("SPECIALITY_MISMATCH", f"{doctor.name} does not cover {speciality}.")

    if patient_id is not None:
        # 11-12. follow-ups
        if visit_type == "follow_up":
            last = session.exec(
                select(Appointment)
                .where(
                    Appointment.patient_id == patient_id,
                    Appointment.speciality == speciality,
                    Appointment.status == "completed",
                )
                .order_by(Appointment.date.desc(), Appointment.start_time.desc())
            ).first()
            if last is None:
                raise Refusal("NO_PREVIOUS_VISIT", f"A follow-up needs a completed {speciality} visit first. Please book a new consultation.")
            if last.doctor_id != doctor.id:
                prev = session.get(Doctor, last.doctor_id)
                raise Refusal("FOLLOW_UP_DIFFERENT_DOCTOR", f"Follow-ups must be with the doctor who saw you last ({prev.name if prev else last.doctor_id}).")

        # 13. one active booking per speciality
        active = session.exec(
            select(Appointment).where(
                Appointment.patient_id == patient_id,
                Appointment.speciality == speciality,
                Appointment.status == "booked",
            )
        ).first()
        if active:
            raise Refusal("ACTIVE_BOOKING_EXISTS", f"You already have an active {speciality} booking. Cancel it first to book another.")

    # 14. overlap with another booked appointment for this doctor
    clash = session.exec(
        select(Appointment).where(
            Appointment.doctor_id == doctor.id, Appointment.date == date, Appointment.status == "booked"
        )
    ).all()
    for a in clash:
        if _mins(a.start_time) < end_min and _mins(a.end_time) > start_min:
            raise Refusal("DOUBLE_BOOKED", f"{doctor.name} already has an appointment at that time. Please pick another slot.")


def check_cancel(appt: Optional[Appointment], *, role: str, patient_id: Optional[str], now: dt.datetime) -> None:
    """Raise Refusal if the cancel is not allowed. Returns normally if it is."""
    if role == "patient" and (appt is None or appt.patient_id != patient_id):
        raise Refusal("NOT_YOUR_APPOINTMENT", "You can only manage your own appointments.", 403)
    if appt is None:
        raise Refusal("NOT_FOUND", "Appointment not found.", 404)
    if appt.status != "booked":
        raise Refusal("NOT_ACTIVE", f"This appointment is already {appt.status}.")
    if role == "patient":
        starts = dt.datetime.combine(appt.date, appt.start_time)
        if starts - now < dt.timedelta(hours=config.CANCEL_CUTOFF_HOURS):
            raise Refusal(
                "INSIDE_2_HOURS", "This appointment starts in under 2 hours. Please contact Staff.",
                409, outcome="to_staff",
            )


def check_complete(appt: Optional[Appointment], *, doctor_id: str) -> None:
    if appt is None or appt.doctor_id != doctor_id:
        raise Refusal("NOT_YOUR_APPOINTMENT", "You can only complete your own appointments.", 403)
    if appt.status != "booked":
        raise Refusal("NOT_ACTIVE", f"This appointment is already {appt.status}.")
