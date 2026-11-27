"""真实执行每轮测试并冻结源码/原始日志，目录不允许覆盖。"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["red", "green", "refactor", "regression", "review"])
    args = parser.parse_args()
    folder = ROOT / "evidence/construction/lab02" / args.phase
    folder.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-m", "pytest", "-v"]
    if args.phase in {"red", "green"}:
        command.append("tests/unit/test_booking.py")
    command.append(f"--junitxml={folder / 'junit.xml'}")
    completed = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               encoding="utf-8", env=dict(__import__('os').environ, PYTHONUTF8="1"))
    (folder / "pytest.txt").write_text(completed.stdout, encoding="utf-8")
    sources = {}
    for name in ("app/domain/booking.py", "tests/unit/test_booking.py", "tests/cases/booking_cases.py"):
        path = ROOT / name
        target = folder / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    suites = ET.parse(folder / "junit.xml").getroot()
    tests = list(suites.iter("testcase"))
    failures = sum(test.find("failure") is not None for test in tests)
    errors = sum(test.find("error") is not None for test in tests)
    skipped = sum(test.find("skipped") is not None for test in tests)
    record = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "phase": args.phase, "command": command, "pytest_exit_code": completed.returncode,
              "parent_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
              "tests": len(tests), "failures": failures, "errors": errors, "skipped": skipped,
              "passed": len(tests) - failures - errors - skipped, "source_sha256": sources,
              "scope": "pure Python rules, no database transactions/concurrency/browser claims"}
    (folder / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    if args.phase == "red":
        return 0 if failures > 0 and errors == 0 else 1
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
