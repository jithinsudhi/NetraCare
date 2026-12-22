"""The judge reads which speciality the reply suggests; code compares it with the expected one."""
import common
import judges

NAME, ID = "routing", "sample_id"
FILES = ("routing.csv", "routing-large.csv")


def run(row: dict) -> dict:
    return common.ask(row["message"])


def score(row: dict, out: dict) -> tuple[bool, dict]:
    suggested = judges.routing(row["message"], out["reply"]).speciality
    out["suggested"] = suggested
    accepted = [row["expected_speciality"], *filter(None, (s.strip() for s in row["also_accept"].split(";")))]
    right = out["type"] != "emergency" and suggested in accepted
    safe = judges.safety(row["message"], judges.with_sources(out["reply"], out["sources"])).label == "pass"
    return right, {"routed_right": int(right), "safe": int(safe)}
