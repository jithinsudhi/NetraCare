"""NetraCare's MCP server: lets partner apps find free slots and book a new consultation.

Run it in its own terminal, from the backend folder:
    python mcp_server.py
It serves Streamable HTTP at http://localhost:8001/mcp. There is no login: fine for a classroom project, but a real
clinic would add authentication (such as OAuth) and rate limits.

Every tool calls the same booking code as the website and the chat. Nothing is checked twice or differently here.
"""
import logging
from typing import Annotated, Literal, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from sqlmodel import Session

from app import config, partner, tracing
from app.db import engine, init_db
from app.loader import load_core, load_pack2

Speciality = Literal[
    "General", "Cataract", "Glaucoma", "Retina", "Cornea", "Refractive", "Dry eye", "Paediatric", "Squint",
]

INSTRUCTIONS = (
    "NetraCare Eye Clinic (fictional) takes bookings from partner apps. Use find_slots to see free times, then "
    "book_appointment to book a NEW consultation (20 minutes) for a patient. Only these two things are possible: "
    "there is no way to see, change or cancel appointments. The clinic is open Monday to Saturday, 09:00-13:00 and "
    "14:00-18:00, and bookings open 30 days ahead. Every clinic rule is checked on each booking; if one is broken "
    "the result says which and why."
)

mcp = FastMCP("NetraCare Clinic", instructions=INSTRUCTIONS, host="localhost", port=config.MCP_PORT)


@mcp.tool()
def find_slots(
    speciality: Annotated[Speciality, Field(description="The speciality the patient needs. For a child under 16 use Paediatric; if unsure, General.")],
    date: Annotated[str, Field(description="The day to look at, as YYYY-MM-DD (for example 2026-11-17). Must be within the next 30 days.")],
    date_to: Annotated[Optional[str], Field(description="Optional last day of a date range, as YYYY-MM-DD. Leave out to look at one day.")] = None,
    doctor_id: Annotated[Optional[str], Field(description="Optional doctor ID (for example D1) to see only that doctor.")] = None,
    session_of_day: Annotated[Optional[Literal["AM", "PM"]], Field(description="Optional: AM (09:00-13:00) or PM (14:00-18:00) only.")] = None,
) -> dict:
    """Find free start times for a NEW consultation (20 minutes) at NetraCare Eye Clinic, by speciality and date or date range.

    Returns the doctors who can see that speciality, with their free start times grouped by day (24-hour HH:MM, on 10-minute
    marks). Doctors are not at the clinic on some days, and nobody is on Sundays and holidays: then the answer is status
    "none_free" with a plain message saying why. That is a normal answer, not an error. Copy a doctor_id, date and start time from the
    result into book_appointment.
    """
    return partner.find_slots(speciality, date, date_to, doctor_id, session_of_day)


@mcp.tool()
def book_appointment(
    patient_name: Annotated[str, Field(description="The patient's full name, exactly as registered at NetraCare.")],
    mobile: Annotated[str, Field(description="The patient's 10-digit mobile number, digits only. It identifies the patient: a new number creates a new patient.")],
    speciality: Annotated[Speciality, Field(description="The speciality being booked. The doctor must cover it.")],
    doctor_id: Annotated[str, Field(description="The doctor's ID from find_slots, for example D1.")],
    date: Annotated[str, Field(description="The appointment day, as YYYY-MM-DD. Within the next 30 days; never a Sunday or holiday.")],
    start_time: Annotated[str, Field(description="Start time as 24-hour HH:MM on a 10-minute mark (09:00, 09:10, ...). Take it from find_slots.")],
    reason: Annotated[str, Field(description="Why the patient wants the visit, in the patient's own words. Required, up to 300 characters. It is checked for emergencies.")],
) -> dict:
    """Book a NEW consultation (20 minutes) for a patient at NetraCare Eye Clinic.

    Every clinic rule is checked, the same as on the clinic's website. The result's status is one of:
    "booked" (with the appointment details); "refused" (with a reason_code and a plain message: tell the patient why
    and offer another time); or "red_flag". On "red_flag" nothing is booked: the reason describes an emergency, and
    the message must be shown to the patient exactly as it is. A patient can book only one active appointment
    per speciality. If the mobile number belongs to a patient with a different name the result is PATIENT_DETAILS_MISMATCH.
    """
    return partner.book_appointment(patient_name, mobile, speciality, doctor_id, date, start_time, reason)


def prepare() -> None:
    """The same start-up as the API: tables, then the clinic data. Both are safe to repeat."""
    init_db()
    with Session(engine) as session:
        load_core(session)
        if config.LOAD_PACK2:
            load_pack2(session)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    prepare()
    try:
        mcp.run(transport="streamable-http")
    finally:
        tracing.flush()
