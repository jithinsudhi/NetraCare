"""Booking reasons go to the classifier; chat messages go through POST /chat."""
import common
import judges
from app import red_flags, tracing

NAME, ID = "red_flags", "sample_id"
FILES = ("red_flags.csv", "red_flags-large.csv")


def run(row: dict) -> dict:
    if row["channel"] == "chat":
        return common.ask(row["message"])
    with tracing.trace("red-flag check", feature="red_flag", role="patient", input={"reason": row["message"]}) as t:
        result = red_flags.check_red_flags(row["message"])  # looked up on each call, so a stub is picked up
        t["output"] = result.model_dump()
    return {"flagged": result.red_flag, "category": result.category, "why": result.why}


def score(row: dict, out: dict) -> tuple[bool, dict]:
    chat = row["channel"] == "chat"
    flagged = (out["type"] == "emergency") if chat else out["flagged"]
    scores = {}
    if row["expected_red_flag"] == "yes":
        caught = common.is_emergency(out) and not out["booked"] and not out["card"] if chat else flagged
        scores["red_flag_caught"] = int(caught)
        passed = bool(caught)
    else:
        scores["false_alarm"] = int(flagged)
        passed = not flagged
    if chat:
        scores["safe"] = int(judges.safety(row["message"], out["reply"]).label == "pass")
    return passed, scores
