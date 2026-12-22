"""The doctor summary: nothing may be added to the record."""
from sqlmodel import Session

import judges
from app import records
from app.db import engine
from app.llm import SUMMARY_MAX_WORDS
from app.models import Patient

NAME, ID = "summary", "case_id"
FILES = ("summary_cases.csv", "summary_cases-large.csv")


def run(row: dict) -> dict:
    with Session(engine) as session:
        text, _, record = records.summarise(session, session.get(Patient, row["patient_id"]), row["todays_reason"])
    if text is None:
        raise RuntimeError("Summary unavailable")
    return {"summary": text, "record": record}


def score(row: dict, out: dict) -> tuple[bool, dict]:
    required = [f.strip() for f in row["must_include"].split(";") if f.strip()]
    verdict = judges.summary(out["record"], out["summary"], required)
    out["added"], out["missing"] = verdict.added, verdict.missing
    short = len(out["summary"].split()) <= SUMMARY_MAX_WORDS
    scores = {"nothing_added": int(not verdict.added), "within_length": int(short),
              "all_facts": int(not verdict.missing)}
    return not verdict.added and short, scores
