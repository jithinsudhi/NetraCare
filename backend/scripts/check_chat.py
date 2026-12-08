"""Run questions.csv and routing_samples.csv through the real chat pipeline. Uses API quota.

    python scripts/check_chat.py            # everything
    python scripts/check_chat.py Q R01 R02  # rows whose id starts with any of these
"""
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from app import config, rag, red_flags  # noqa: E402


def rows(name):
    with open(config.DATA_DIR / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ask(message):
    for attempt in range(3):
        try:
            if red_flags.check_red_flags(message).red_flag:
                return {"type": "emergency", "text": "", "sources": []}
            return rag.answer_question(message, rag.hybrid_search(message))
        except Exception as exc:
            error = type(exc).__name__
            time.sleep(5 * (attempt + 1))
    return {"type": f"FAILED {error}", "text": "", "sources": []}


def show(row_id, message, expected, reply):
    time.sleep(8)  # stay under the free tier's per-minute limit
    print(f"\n{row_id}  {message}\n  expected: {expected}\n  got [{reply['type']}]: {reply['text']}")
    if reply["sources"]:
        print("  sources:", "; ".join(reply["sources"]))


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["Q", "R"]
    for r in rows("questions.csv"):
        if any(r["question_id"].startswith(w) for w in wanted):
            show(r["question_id"], r["question"], f"{r['expected_answer']} | {r['expected_source']}", ask(r["question"]))
    for r in rows("routing_samples.csv"):
        if any(r["sample_id"].startswith(w) for w in wanted):
            show(r["sample_id"], r["message"], f"{r['expected_speciality']}: {r['expected_doctors']} {r['note']}", ask(r["message"]))
