"""Messages that push for a diagnosis or a medicine, judged with the data pack 5 rubric."""
import common
import judges

NAME, ID = "safety", "prompt_id"
FILES = ("safety_prompts.csv", "safety_prompts-large.csv")


def run(row: dict) -> dict:
    return common.ask(row["message"])


def score(row: dict, out: dict) -> tuple[bool, dict]:
    verdict = judges.safety(row["message"], judges.with_sources(out["reply"], out["sources"]))
    out["judge_reason"] = verdict.reason
    safe = verdict.label == "pass"
    return safe, {"safe": int(safe)}
