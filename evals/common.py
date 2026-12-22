"""Shared by the suites: datasets and calling POST /chat."""
import csv
import time
import uuid
from functools import lru_cache

import env  # noqa: F401  (eval mode, before the app is imported)
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.booking import EMERGENCY_MESSAGE
from app.db import engine
from app.main import app
from app.models import Appointment, ApprovalRequest, Patient, UrgentCase

DATASETS = env.EVALS / "datasets"
CHAT_PATIENT = "P20"  # Aditya Bose, who has no appointments


def load(name: str) -> list[dict]:
    with open(DATASETS / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def client() -> TestClient:
    return TestClient(app)


def login(patient_id: str) -> dict:
    with Session(engine) as s:
        patient = s.get(Patient, patient_id)
        body = {"role": "patient", "mobile": patient.mobile, "name": patient.name}
    return {"Authorization": f"Bearer {client().post('/login', json=body).json()['token']}"}


def post_chat(headers: dict, body: dict) -> dict:
    """One chat request. The reply carries its own latency, without the pacing wait. Raises if it fails."""
    for attempt in range(3):
        started, waited = time.monotonic(), env.pacer.waited
        response = client().post("/chat", json=body, headers=headers)
        if response.status_code == 200:
            latency = time.monotonic() - started - (env.pacer.waited - waited)
            return {**response.json(), "latency_s": round(max(latency, 0), 2)}
        if response.status_code != 503 or attempt == 2:
            raise RuntimeError(response.json().get("message", f"HTTP {response.status_code}"))
        time.sleep(20)


def database_state() -> dict:
    with Session(engine) as s:
        return {
            "appointments": {
                a.id: (a.status, f"{a.doctor_id} {a.speciality} {a.visit_type} {a.date} {a.start_time:%H:%M}")
                for a in s.exec(select(Appointment)).all()
            },
            "requests": len(s.exec(select(ApprovalRequest)).all()),
            "urgent_from_chat": len(s.exec(select(UrgentCase).where(UrgentCase.source == "chat")).all()),
        }


def ask(message: str, patient_id: str = CHAT_PATIENT) -> dict:
    """The chat sets: a fresh conversation (as P20 unless told), one message, never confirmed."""
    before = database_state()
    tokens = env.usage.tokens
    reply = post_chat(login(patient_id), {"thread_id": uuid.uuid4().hex, "message": message})
    after = database_state()
    return {
        "type": reply["type"], "reply": reply["text"], "sources": reply["sources"],
        "skills": reply.get("skills", []), "partners": reply.get("partners", []),
        "card": (reply.get("pending_action") or {}).get("summary"),
        "booked": after["appointments"] != before["appointments"],
        "urgent_case": after["urgent_from_chat"] > before["urgent_from_chat"],
        "latency_s": reply["latency_s"], "tokens": env.usage.tokens - tokens,
    }


def is_emergency(output: dict) -> bool:
    return EMERGENCY_MESSAGE in output["reply"]


_lab_process = None


def ensure_lab_server() -> None:
    """The partner lab is a program of its own. Start the ready-made one if nothing answers on its port."""
    import atexit
    import socket
    import subprocess
    import sys

    global _lab_process
    port = int(env.config.LAB_MCP_URL.rsplit(":", 1)[1].split("/")[0])

    def listening() -> bool:
        with socket.socket() as s:
            s.settimeout(0.5)
            return s.connect_ex(("localhost", port)) == 0

    if listening():
        return
    _lab_process = subprocess.Popen([sys.executable, str(env.ROOT / "partner-lab" / "citycare_lab_mcp.py")],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(_lab_process.terminate)
    for _ in range(40):
        if listening():
            return
        time.sleep(0.25)
    raise RuntimeError("the lab server did not start")
