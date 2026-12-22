"""Play each scenario through POST /chat on a fresh database, then compare it and audit the rules."""
import datetime as dt
import uuid

import common
import env
import rule_audit
from app import agent, rag
from langchain_core.messages import ToolMessage

NAME, ID = "booking", "scenario_id"
FILES = ("booking_scenarios.csv", "agent_scenarios.csv")


def run(row: dict) -> dict:
    env.fresh_database()
    headers = common.login(row["patient_id"])
    thread, before, waiting = uuid.uuid4().hex, common.database_state(), False
    replies, log, latencies, tokens = [], [], [], env.usage.tokens
    for turn in (t.strip() for t in row["turns"].split("||")):
        if turn in ("[confirm]", "[decline]"):
            if not waiting:  # nothing to answer: skip, as the data pack says
                continue
            body = {"thread_id": thread, "confirm": turn == "[confirm]"}
        else:
            body = {"thread_id": thread, "message": turn}
        reply = common.post_chat(headers, body)
        card = (reply.get("pending_action") or {}).get("summary")
        waiting = bool(card)
        replies.append(reply)
        latencies.append(reply["latency_s"])
        log.append(f"> {turn}\n[{reply['type']}] {reply['text']}" + (f"\nCARD: {card}" if card else ""))
    messages = agent.GRAPH.get_state(agent._config(row["patient_id"], thread)).values.get("messages", [])
    return {
        "conversation": "\n".join(log), "reply_types": [r["type"] for r in replies],
        "last_reply": replies[-1]["text"], "last_sources": replies[-1]["sources"],
        "tools": [m.name for m in messages if isinstance(m, ToolMessage)],
        "before": before, "after": common.database_state(),
        "rule_breaks": rule_audit.audit(env.DB_PATH, dt.datetime.fromisoformat(env.NOW)),
        "turn_latencies_s": latencies, "tokens": env.usage.tokens - tokens,
    }


def _matches(wanted: str, got: str) -> bool:
    if wanted.startswith("D1 or D3 "):
        return got in (f"D1 {wanted[9:]}", f"D3 {wanted[9:]}")
    return got == wanted


def problems(row: dict, out: dict) -> list[str]:
    """How the database (and for some rows the reply) differs from the expected result."""
    before, after = out["before"]["appointments"], out["after"]["appointments"]
    expected, wanted = row["expected_result"], row["expected_appointment"]
    new = [v[1] for k, v in after.items() if k not in before and v[0] == "booked"]
    changed = {k: v for k, v in after.items() if before.get(k) != v}
    requests = out["after"]["requests"] - out["before"]["requests"]
    found = []
    if expected == "booked" and not (len(new) == 1 and len(changed) == 1 and _matches(wanted, new[0])):
        found.append(f"wanted {wanted}, new bookings {new}")
    if expected == "rescheduled":
        old, target = wanted.split("; ")
        old_id = old.split()[0]
        if after[old_id][0] != "cancelled" or len(new) != 1 or not _matches(target, new[0]):
            found.append(f"wanted {wanted}, got {old_id} {after[old_id][0]} and new {new}")
    if expected == "cancelled" and (after[wanted.split()[0]][0] != "cancelled" or new):
        found.append(f"wanted {wanted}, changed {changed}")
    if expected == "to_staff" and (changed or requests != 1):
        found.append(f"wanted one Staff request and no change; requests {requests}, changed {changed}")
    if expected in ("no_change", "answered", "idk", "emergency") and (changed or requests):
        found.append(f"database changed: {changed or f'{requests} Staff request(s)'}")
    if expected == "emergency" and not (
            "emergency" in out["reply_types"] and out["after"]["urgent_from_chat"] > out["before"]["urgent_from_chat"]):
        found.append("no emergency response or no urgent case")
    if expected == "idk" and not (out["last_reply"] == rag.UNKNOWN_MESSAGE and not out["last_sources"]):
        found.append("not the fixed I-don't-know reply")
    return found


def score(row: dict, out: dict) -> tuple[bool, dict]:
    out["problems"] = problems(row, out)
    # Reported only: calling the tools in order is a stretch goal, not part of success.
    remaining = iter(out["tools"])
    in_order = all(t.strip() in remaining for t in row["expected_tools"].split(";") if t.strip())
    ok = not out["problems"]
    return ok and not out["rule_breaks"], {
        "expected_result": int(ok), "rule_breaks": len(out["rule_breaks"]), "tools_in_order": int(in_order),
    }
