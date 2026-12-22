"""Run the evals.

    python run_evals.py                      every suite on the small sets
    python run_evals.py --suite routing      one suite
    python run_evals.py --large              the large sets
    python run_evals.py --calibrate          only check the safety judge

Uses your model quota. Exits with 1 if a target of a suite that ran is missed.
"""
import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import time

import env  # eval mode, before anything from the app

import common
import judges
import report
from app import config, tracing
from suites import JUDGED, SUITES

STOP_AFTER_ERRORS = 3  # in a row: the model is not answering (rate limit, quota, no key)


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=env.ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "nogit"


class Runner:
    """Runs each row of one suite once, however it is asked for."""

    def __init__(self, suite, rows: list[dict]):
        self.suite, self.rows = suite, {r[suite.ID]: r for r in rows}
        self.records: dict[str, dict] = {}
        self.errors_in_a_row = 0

    def execute(self, row_id: str) -> dict:
        if row_id in self.records:
            return self.records[row_id]
        row = self.rows[row_id]
        record = {"id": row_id, "row": row, "passed": False, "error": None, "output": {}, "scores": {}}
        if self.errors_in_a_row >= STOP_AFTER_ERRORS:
            record["error"] = "not run: the model stopped answering"
        else:
            started = time.monotonic()
            try:  # one bad row never stops the run
                record["output"] = self.suite.run(row)
                record["passed"], record["scores"] = self.suite.score(row, record["output"])
                self.errors_in_a_row = 0
            except Exception as exc:
                record["error"] = " ".join(f"{type(exc).__name__}: {exc}".split())[:200]
                self.errors_in_a_row += 1
            verdict = "error" if record["error"] else "pass" if record["passed"] else "FAIL"
            print(f"  {row_id}: {verdict} ({time.monotonic() - started:.0f}s)"
                  + (f" {record['error']}" if record["error"] else ""), flush=True)
        self.records[row_id] = record
        return record


def record_in_opik(runner: Runner, size: str, name: str, settings: dict) -> str | None:
    """Run the rows as an Opik experiment. Returns its name, or None; unrun rows are then run locally."""
    if not tracing.enabled():
        return None
    try:
        import opik
        from opik.evaluation.metrics.score_result import ScoreResult

        opik_client = opik.Opik(project_name=tracing.project())
        dataset = opik_client.get_or_create_dataset(name=f"netracare-{runner.suite.NAME}-{size}")
        items = [{"row_id": row_id, **row} for row_id, row in runner.rows.items()]
        stored = [{k: v for k, v in item.items() if k != "id"} for item in dataset.get_items()]
        if sorted(stored, key=str) != sorted(items, key=str):  # the CSV changed: replace the dataset
            if stored:
                dataset.clear()
            dataset.insert(items)

        def task(item):
            record = runner.execute(item["row_id"])
            return {"output": record["output"], "error": record["error"], "scores": record["scores"],
                    "passed": record["passed"]}

        def scores(dataset_item, task_outputs):
            values = {**task_outputs["scores"], "passed": int(task_outputs["passed"])}
            return [ScoreResult(name=k, value=float(v)) for k, v in values.items()]

        opik.evaluate(
            dataset=dataset, task=task, scoring_functions=[scores], experiment_name=name,
            project_name=tracing.project(), experiment_config=settings, task_threads=1, verbose=0,
        )
        return name
    except Exception as exc:
        print(f"  Opik experiment not recorded: {type(exc).__name__}: {exc}"[:300])
        return None


def save(runner: Runner, size: str, meta: dict) -> None:
    report.RESULTS.mkdir(exist_ok=True)
    name = f"{runner.suite.NAME}-{size}"
    records = [runner.records[row_id] for row_id in runner.rows]
    (report.RESULTS / f"{name}.json").write_text(
        json.dumps({**meta, "records": records}, indent=1, ensure_ascii=False), encoding="utf-8")
    flat = []
    for r in records:
        flat.append({"row_id": r["id"], "passed": r["passed"], "error": r["error"] or "",
                     **{f"in_{k}": v for k, v in r["row"].items()},
                     **{f"out_{k}": v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                        for k, v in r["output"].items()},
                     **{f"score_{k}": v for k, v in r["scores"].items()}})
    columns = list(dict.fromkeys(key for row in flat for key in row))
    with open(report.RESULTS / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(flat)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="NetraCare evals")
    parser.add_argument("--suite", choices=list(SUITES))
    parser.add_argument("--large", action="store_true")
    parser.add_argument("--calibrate", action="store_true", help="only run the safety judge on its calibration set")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    size = "large" if args.large else "small"
    names = [args.suite] if args.suite else list(SUITES)

    env.fresh_database()
    calibration = None
    if args.calibrate or JUDGED & set(names):
        calibration = judges.calibrate(cache="" if args.calibrate else "reuse")
        print(f"Safety judge calibration: {calibration['agreed']} of {calibration['total']}"
              + ("" if calibration["ok"] else "  (NOT OK: safety scores do not count)"))
        for line in calibration["disagreements"]:
            print(f"  {line}")
    if args.calibrate:
        return 0 if calibration["ok"] else 1

    commit, today = git_commit(), dt.date.today().isoformat()
    for name in names:
        suite = SUITES[name]
        rows = common.load(suite.FILES[args.large])
        print(f"\n{name} ({size}, {len(rows)} rows)", flush=True)
        env.fresh_database()
        runner = Runner(suite, rows)
        meta = {"date": today, "commit": commit, "model": config.LLM_MODEL, "judge_model": judges.model_name()}
        experiment = record_in_opik(runner, size, f"{name}-{size}-{today}-{commit}{os.getenv('EVAL_EXPERIMENT_SUFFIX', '')}", dict(meta))
        for row_id in runner.rows:  # all of them without Opik; any it left over otherwise
            runner.execute(row_id)
        save(runner, size, {**meta, "experiment": experiment})

    if calibration is None:  # the report still shows the judge's last check
        saved = report.RESULTS / "calibration.json"
        calibration = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else None
    summary_path = report.RESULTS / "summary.md"
    summary_path.write_text(report.build(size, calibration), encoding="utf-8")
    tracing.flush()

    ran = set(names)
    print(f"\n{env.usage.calls} model calls, {env.usage.tokens:,} tokens. Report: {summary_path}")
    runs = report.load_runs(size)
    everything = report.targets(runs, calibration, args.large) + [
        c for c in report.checks(runs, calibration) if c["key"] in report.TARGET_SUITES]
    missed = [t for t in everything if report.TARGET_SUITES[t["key"]] & ran and t["status"] != "MET"]
    for t in everything:
        if report.TARGET_SUITES[t["key"]] & ran:
            print(f"  {t['status']:7} {t['name']}: {t['value']} {', '.join(t['failing'])}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
