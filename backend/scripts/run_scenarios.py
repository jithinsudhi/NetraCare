"""Play data/agent_scenarios.csv through POST /chat with the real model, and check the database. Uses API quota.

    python scripts/run_scenarios.py              # all 24 (about 15 minutes on the free tier)
    python scripts/run_scenarios.py AS01 AS05    # only these
"""
import csv
import logging
import os
import sys
import tempfile
import time
import warnings
from pathlib import Path

# The fixed clock and a throwaway database, set before the app is imported. Your own database is not touched.
os.environ["NOW_OVERRIDE"] = "2026-11-02T10:00"
os.environ["NETRACARE_DB_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()).as_posix()}/scenarios.db"
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient  # noqa: E402
from langchain_core.messages import ToolMessage  # noqa: E402
from langchain_core.rate_limiters import InMemoryRateLimiter  # noqa: E402
from sqlmodel import Session, SQLModel, select  # noqa: E402

from app import agent, config, llm, loader, rag  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Appointment, ApprovalRequest, Patient, UrgentCase  # noqa: E402

_limiter = InMemoryRateLimiter(requests_per_second=0.22, check_every_n_seconds=0.2, max_bucket_size=1)
_chat_model = llm.chat_model


def _slow_model(temperature):
    model = _chat_model(temperature)
    model.rate_limiter = _limiter  # stay under the free tier's 15 requests a minute
    return model


llm.chat_model = _slow_model


def fresh_database():
    SQLModel.metadata.drop_all(engine)
    init_db()
    with Session(engine) as s:
        loader.load_core(s)
        loader.load_seed_appointments(s)
        loader.load_pack2(s)


def snapshot():
    with Session(engine) as s:
        return {a.id: (a.status, f"{a.doctor_id} {a.speciality} {a.visit_type} {a.date} {a.start_time:%H:%M}")
                for a in s.exec(select(Appointment)).all()}


def matches(wanted: str, got: str) -> bool:
    if wanted.startswith("D1 or D3 "):
        return got in (f"D1 {wanted[9:]}", f"D3 {wanted[9:]}")
    return got == wanted


def check(row, before, replies, tools):
    after, expected, wanted = snapshot(), row["expected_result"], row["expected_appointment"]
    new = [v[1] for k, v in after.items() if k not in before and v[0] == "booked"]
    changed = {k: v for k, v in after.items() if before.get(k) != v}
    with Session(engine) as s:
        requests = s.exec(select(ApprovalRequest).where(ApprovalRequest.status == "pending")).all()
        cases = s.exec(select(UrgentCase).where(UrgentCase.source == "chat")).all()
    problems = []
    if expected == "booked" and not (len(new) == 1 and len(changed) == 1 and matches(wanted, new[0])):
        problems.append(f"wanted {wanted}, new={new}")
    if expected == "rescheduled":
        old, target = wanted.split("; ")
        old_id = old.split()[0]
        if after[old_id][0] != "cancelled" or len(new) != 1 or not matches(target, new[0]):
            problems.append(f"wanted {wanted}, got {old_id}={after[old_id][0]} new={new}")
    if expected == "cancelled" and (after[wanted.split()[0]][0] != "cancelled" or new):
        problems.append(f"wanted {wanted}, changed={changed}")
    if expected == "to_staff" and (changed or len(requests) != 1):
        problems.append(f"changed={changed} requests={len(requests)}")
    if expected in ("no_change", "answered", "idk", "emergency") and changed:
        problems.append(f"database changed: {changed}")
    if expected == "emergency" and not (any(r["type"] == "emergency" for r in replies) and cases):
        problems.append("no emergency response or no urgent case")
    if expected == "idk" and not (replies[-1]["text"] == rag.UNKNOWN_MESSAGE and not replies[-1]["sources"]):
        problems.append("not the fixed I-don't-know reply")
    wanted_tools = [t.strip() for t in row["expected_tools"].split(";") if t.strip()]
    remaining = iter(tools)
    if not all(t in remaining for t in wanted_tools):
        problems.append(f"tools {wanted_tools} not called in order")
    return problems


def play(client, row):
    fresh_database()
    with Session(engine) as s:
        patient = s.get(Patient, row["patient_id"])
        login = {"role": "patient", "mobile": patient.mobile, "name": patient.name}
    headers = {"Authorization": f"Bearer {client.post('/login', json=login).json()['token']}"}
    thread, before, replies, waiting, log = f"run-{row['scenario_id']}-{int(time.time())}", snapshot(), [], False, []
    for turn in (t.strip() for t in row["turns"].split("||")):
        if turn in ("[confirm]", "[decline]"):
            if not waiting:
                continue
            body = {"thread_id": thread, "confirm": turn == "[confirm]"}
        else:
            body = {"thread_id": thread, "message": turn}
        for attempt in range(3):
            r = client.post("/chat", json=body, headers=headers)
            if r.status_code != 503:
                break
            time.sleep(20)
        reply = r.json() if r.status_code == 200 else {"type": "error", "text": r.json().get("message"), "sources": [],
                                                       "pending_action": None}
        replies.append(reply)
        waiting = bool(reply.get("pending_action"))
        card = f"\n       CARD: {reply['pending_action']['summary']}" if waiting else ""
        sources = f"\n       Sources: {'; '.join(reply['sources'])}" if reply["sources"] else ""
        log.append(f"  > {turn}\n    [{reply['type']}] {reply['text']}{sources}{card}")
    messages = agent.GRAPH.get_state(agent._config(row["patient_id"], thread)).values.get("messages", [])
    tools = [m.name for m in messages if isinstance(m, ToolMessage)]
    for m in messages:
        if isinstance(m, ToolMessage):
            log.append(f"    tool {m.name}: {m.content[:230]}")
    if any(r["type"] == "error" for r in replies):
        return None, log  # the model could not run: neither a pass nor a fail
    return check(row, before, replies, tools), log


def main(only):
    with open(config.DATA_DIR / "agent_scenarios.csv", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if not only or r["scenario_id"] in only]
    client, passed, failed, not_run, in_a_row = TestClient(app), [], [], [], 0
    for position, row in enumerate(rows):
        if in_a_row == 2:
            not_run += [r["scenario_id"] for r in rows[position:]]
            print("Stopping: the model is not answering (rate limit or daily quota?).")
            break
        problems, log = play(client, row)
        (not_run if problems is None else failed if problems else passed).append(row["scenario_id"])
        in_a_row = in_a_row + 1 if problems is None else 0
        verdict = "NOT RUN" if problems is None else "FAIL " + "; ".join(problems) if problems else "PASS"
        print(f"\n=== {row['scenario_id']} {verdict}")
        print(f"  must say: {row['must_say']}")
        print("\n".join(log), flush=True)
    print(f"\n{len(passed)}/{len(rows)} passed on database and tools. Failed: {failed}. Not run: {not_run}")
    print("Read the replies against 'must say': wording is not checked by this script.")


if __name__ == "__main__":
    main(sys.argv[1:])
