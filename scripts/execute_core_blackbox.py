"""实际调用纯业务模块，逐条保存输入、预期、返回值及通过状态。"""
import csv
import json
import subprocess
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain.booking import RuleViolation, validate_booking, validate_capacity
from tests.cases.booking_cases import BOOKING_CASES, CAPACITY_CASES
from tests.unit.test_booking import baseline

ROOT = Path(__file__).resolve().parents[1]


def main():
    rows = []
    for case_id, description, changes, expected in BOOKING_CASES:
        inputs = baseline(changes)
        before = repr(inputs)
        try:
            decision = validate_booking(**inputs)
            actual = asdict(decision)
            passed = expected is None and decision.remaining_after >= 0 and decision.occupied_before + decision.remaining_after + 1 == inputs["slot"].capacity
        except RuleViolation as error:
            actual = {"error_code": error.code}
            passed = error.code == expected
        rows.append({"case_id": case_id, "method": description, "precondition": "固定NOW；服务1、时段10、用户1；完整输入见input",
                     "input": repr(inputs), "expected": expected or "允许预约；容量守恒且输入不变",
                     "actual": json.dumps(actual, ensure_ascii=False), "status": "passed" if passed and before == repr(inputs) else "failed"})
    for case_id, capacity, occupied, expected in CAPACITY_CASES:
        try:
            actual = validate_capacity(capacity, occupied)
        except RuleViolation as error:
            actual = error.code
        rows.append({"case_id": case_id, "method": "容量等价类/边界值", "precondition": "无数据库、无副作用",
                     "input": repr({"capacity": capacity, "occupied": occupied}), "expected": expected,
                     "actual": actual, "status": "passed" if actual == expected else "failed"})
    folder = ROOT / "evidence/construction/lab02/blackbox"
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "execution.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
               "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
               "cases": len(rows), "passed": sum(row["status"] == "passed" for row in rows),
               "scope": "pure rule black-box execution; not browser/network/transaction/concurrency testing"}
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["passed"] == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
