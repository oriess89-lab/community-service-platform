"""执行真实阶段四测试，脱敏日志、关联源码、验证测试前后开发库未改变。"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from dotenv import dotenv_values
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.extensions import db
from app import models
from app.persistence import checked_engine, verify_identity

ROOT = Path(__file__).resolve().parents[1]


def development_counts():
    engine = checked_engine("development")
    try:
        identity = verify_identity(engine, "development")
        with engine.connect() as connection:
            counts = {table.name: connection.scalar(select(func.count()).select_from(table)) for table in db.metadata.sorted_tables}
        return {"identity": identity, "counts": counts}
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--mysql-only", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    args = parser.parse_args()
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S-%f")
    folder = ROOT / "evidence/construction/lab04/runs" / f"{stamp}-{args.label}"
    folder.mkdir(parents=True, exist_ok=False)
    before = development_counts()
    command = [sys.executable, "-m", "pytest", "-v"]
    if args.mysql_only:
        command.append("tests/mysql")
    command.append(f"--junitxml={folder / 'junit.xml'}")
    if args.coverage:
        command += ["--cov=app", "--cov-branch", f"--cov-report=json:{folder / 'coverage.json'}",
                    f"--cov-report=html:{folder / 'htmlcov'}", "--cov-report=term-missing"]
    env = dict(os.environ, COMMUNITY_MYSQL_TESTS="1", PYTHONUTF8="1", STAGE03_EVIDENCE_DIR=str(folder), STAGE04_EVIDENCE_DIR=str(folder))
    process = subprocess.run(command, cwd=ROOT, env=env, encoding="utf-8", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = process.stdout
    settings = dotenv_values(ROOT / ".env")
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL"):
        if settings.get(key):
            url = make_url(settings[key])
            output = output.replace(settings[key], "<redacted-database-url>")
            if url.password:
                output = output.replace(url.password, "<redacted-local-secret>")
    if settings.get("SECRET_KEY"):
        output = output.replace(settings["SECRET_KEY"], "<redacted-local-secret>")
    output = re.sub(r"mysql\+pymysql://[^\s'\"\)]+", "<redacted-database-url>", output)
    (folder / "pytest.txt").write_text(output, encoding="utf-8")
    junit_path = folder / "junit.xml"
    junit = junit_path.read_text(encoding="utf-8")
    junit = re.sub(r"mysql\+pymysql://[^\s'\"\)]+", "REDACTED_DATABASE_URL", junit)
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL"):
        if settings.get(key):
            password = make_url(settings[key]).password
            if password:
                junit = junit.replace(password, "REDACTED_LOCAL_SECRET")
    junit_path.write_text(junit, encoding="utf-8")
    after = development_counts()
    tests = list(ET.parse(folder / "junit.xml").getroot().iter("testcase"))
    failures = sum(test.find("failure") is not None for test in tests)
    errors = sum(test.find("error") is not None for test in tests)
    skipped = sum(test.find("skipped") is not None for test in tests)
    sources = {str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest()
               for base in ("app", "tests") for path in (ROOT / base).rglob("*.py")}
    record = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "label": args.label, "command": command,
              "parent_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
              "pytest_exit_code": process.returncode, "tests": len(tests), "failures": failures, "errors": errors, "skipped": skipped,
              "passed": len(tests) - failures - errors - skipped, "development_before": before, "development_after": after,
              "development_counts_unchanged": before == after, "source_sha256": sources}
    (folder / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in record.items() if key not in {"source_sha256", "command"}}, ensure_ascii=False, indent=2))
    print("Evidence:", folder.relative_to(ROOT))
    return 0 if process.returncode == 0 and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
