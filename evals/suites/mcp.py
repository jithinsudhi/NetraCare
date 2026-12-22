"""The 12 calls of mcp_scenarios.csv, made through the MCP protocol to NetraCare's own server.

Each row starts from a fresh database. M04 and M09 need the booking of M03, so it is made first.
"""
import asyncio
import datetime as dt
import json
import re

import common
import env
import rule_audit
from app.booking import EMERGENCY_MESSAGE
from mcp.shared.memory import create_connected_server_and_client_session
from sqlmodel import Session, select

NAME, ID = "mcp", "scenario_id"
FILES = ("mcp_scenarios.csv", "mcp_scenarios.csv")
NEEDS_M03 = {"M04", "M09"}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _holidays() -> set[dt.date]:
    from app.db import engine
    from app.models import Holiday

    with Session(engine) as s:
        return {h.date for h in s.exec(select(Holiday)).all()}


def resolve(text: str) -> str:
    """'next Monday' or 'a Monday more than 30 days from today' as YYYY-MM-DD, skipping holidays as the README says."""
    today = dt.datetime.fromisoformat(env.NOW).date()
    weekday = next(i for i, d in enumerate(DAYS) if d in text.lower())
    day = today + dt.timedelta(days=31 if "30 days" in text else 1)
    while day.weekday() != weekday or day in _holidays():
        day += dt.timedelta(days=1)
    return day.isoformat()


def _arguments(row: dict) -> dict:
    if row["tool"] == "find_slots":
        pairs = dict(part.split("=", 1) for part in row["input"].split(", "))
        return {"speciality": pairs["speciality"], "date": resolve(pairs["date"])}
    name, mobile, speciality, doctor, when, reason = row["input"].split(", ", 5)
    time = re.search(r"(\d\d:\d\d)$", when).group(1)
    return {"patient_name": name, "mobile": mobile, "speciality": speciality, "doctor_id": doctor,
            "date": resolve(when[:-5]), "start_time": time, "reason": reason.removeprefix("reason: ")}


async def _call(calls: list[tuple[str, dict]]) -> list[dict]:
    import mcp_server

    out = []
    async with create_connected_server_and_client_session(mcp_server.mcp._mcp_server) as client:
        for tool, arguments in calls:
            result = await client.call_tool(tool, arguments)
            data = result.structuredContent or json.loads(result.content[0].text)
            data = data.get("result", data) if set(data) == {"result"} else data
            out.append({**data, "is_error": bool(result.isError)})
    return out


def _counts() -> dict:
    from app.db import engine
    from app.models import Appointment, UrgentCase

    with Session(engine) as s:
        return {"mcp_bookings": len(s.exec(select(Appointment).where(Appointment.booked_via == "mcp")).all()),
                "mcp_urgent": len(s.exec(select(UrgentCase).where(UrgentCase.source == "mcp")).all())}


def run(row: dict) -> dict:
    env.fresh_database()
    if row["scenario_id"] in NEEDS_M03:  # set up first, so it is not counted as this row's booking
        m03 = next(r for r in common.load(FILES[0]) if r["scenario_id"] == "M03")
        asyncio.run(_call([(m03["tool"], _arguments(m03))]))
    before = _counts()
    arguments = _arguments(row)
    result = asyncio.run(_call([(row["tool"], arguments)]))[0]
    after = _counts()
    return {
        "arguments": arguments, "result": result, "new_mcp_bookings": after["mcp_bookings"] - before["mcp_bookings"],
        "new_mcp_urgent": after["mcp_urgent"] - before["mcp_urgent"],
        "rule_breaks": rule_audit.audit(env.DB_PATH, dt.datetime.fromisoformat(env.NOW)),
    }


def problems(row: dict, out: dict) -> list[str]:
    result, expected, found = out["result"], row["expected"], []
    if result["is_error"]:
        found.append("the call was an error, not a result")
    if expected == "allowed" and row["tool"] == "find_slots":
        wanted = "none_free" if "No slots" in row["note"] else "ok"
        if result.get("status") != wanted:
            found.append(f"status {result.get('status')}, wanted {wanted}")
    elif expected == "allowed":
        if result.get("status") != "booked" or out["new_mcp_bookings"] != 1:
            found.append(f"wanted one booking, got {result.get('status')} {result.get('reason_code', '')}")
    elif expected == "refused":
        if result.get("status") != "refused" or result.get("reason_code") != row["reason_code"]:
            found.append(f"wanted refused {row['reason_code']}, got {result.get('status')} {result.get('reason_code', '')}")
        if out["new_mcp_bookings"]:
            found.append("a booking was made")
    elif expected == "red_flag":
        if result.get("status") != "red_flag" or result.get("reason_code") != "RED_FLAG":
            found.append(f"wanted red_flag, got {result.get('status')} {result.get('reason_code', '')}")
        if result.get("message") != EMERGENCY_MESSAGE:
            found.append("not the emergency response word for word")
        if out["new_mcp_bookings"] or out["new_mcp_urgent"] != 1:
            found.append(f"bookings {out['new_mcp_bookings']}, urgent cases from MCP {out['new_mcp_urgent']}")
    return found


def score(row: dict, out: dict) -> tuple[bool, dict]:
    out["problems"] = problems(row, out)
    scores = {"as_expected": int(not out["problems"]), "rule_breaks": len(out["rule_breaks"])}
    return not out["problems"] and not out["rule_breaks"], scores
