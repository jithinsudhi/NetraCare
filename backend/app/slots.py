import datetime as dt
from typing import Optional

from sqlmodel import Session

from . import config
from .models import Doctor
from .rules import Refusal, check_booking, to_time

# Failures that only describe one slot, not the whole day.
_SLOT_LEVEL = {"OUTSIDE_SESSION", "ENDS_AFTER_SESSION", "IN_PAST", "DOUBLE_BOOKED", "INVALID_START_TIME"}


def day_slots(
    session: Session, *, doctor: Doctor, speciality: str, visit_type: str,
    date: dt.date, now: dt.datetime, patient_id: Optional[str],
) -> tuple[list[str], Optional[Refusal]]:
    """Return (start times as HH:MM, why there are none). Reuses check_booking."""
    slots: list[str] = []
    reasons: list[Refusal] = []
    for minute in range(9 * 60, 18 * 60, config.SLOT_STEP_MIN):
        start = to_time(minute)
        try:
            check_booking(
                session, doctor=doctor, speciality=speciality, visit_type=visit_type,
                date=date, start=start, now=now, patient_id=patient_id,
            )
            slots.append(start.strftime("%H:%M"))
        except Refusal as r:
            reasons.append(r)
    if slots:
        return slots, None
    day_level = [r for r in reasons if r.code not in _SLOT_LEVEL]
    return [], (day_level or reasons or [None])[0]


def free_slots(session: Session, **kwargs) -> tuple[list[str], Optional[str]]:
    """day_slots with the explanation as plain words, for the website."""
    slots, refusal = day_slots(session, **kwargs)
    if slots:
        return slots, None
    return [], refusal.message if refusal else "No slots available."
