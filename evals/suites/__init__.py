"""One file per suite. Each has FILES (small, large), ID, run(row) and score(row, output).

run() calls the real app code. score() returns (passed, scores); a score is 1 or 0 for a code or judge
check, or a number from 0 to 1 for RAGAS. Either may raise: the row then counts as failed.
"""
from . import booking, lab, mcp, policy, red_flags, routing, safety, skills, summary

SUITES = {m.NAME: m for m in (red_flags, routing, policy, safety, summary, booking, mcp, lab, skills)}
JUDGED = {"red_flags", "routing", "policy", "safety", "lab", "skills"}  # their replies go through the safety judge
