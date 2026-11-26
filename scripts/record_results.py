"""从实际JUnit导入阶段一结果，禁止预先填通过。"""

import csv
import hashlib
import importlib.metadata as metadata
import json
import platform
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import psutil

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = {
    "TC-BASE-01": "test_home_contains",
    "TC-BASE-02": "test_health_is",
    "TC-BASE-03": "test_unimplemented_business",
    "TC-BASE-04": "test_csrf_is",
    "TC-BASE-05": "test_db_check",
    "TC-BASE-06": "test_independent_app",
    "TC-BASE-07": "test_environment_selects",
    "TC-BASE-08": "test_production_rejects",
    "TC-BASE-09": "test_short_idle",
    "TC-GUARD-01": "test_only_exact",
    "TC-GUARD-02": "test_development_root",
}


def main():
    junit_path = ROOT / "evidence/construction/lab01/baseline/junit.xml"
    root = ET.parse(junit_path).getroot()
    tests = list(root.iter("testcase"))
    failures = sum(test.find("failure") is not None or test.find("error") is not None for test in tests)
    skipped = sum(test.find("skipped") is not None for test in tests)
    rows = list(csv.DictReader((ROOT / "docs/test-cases.csv").open(encoding="utf-8-sig", newline="")))
    for row in rows:
        prefix = PREFIXES.get(row["case_id"])
        selected = [test for test in tests if prefix and test.attrib["name"].startswith(prefix)]
        row["executed_instances"] = len(selected)
        if selected:
            errors = sum(test.find("failure") is not None or test.find("error") is not None for test in selected)
            pending = sum(test.find("skipped") is not None for test in selected)
            row["status"] = "失败" if errors else "阻塞/跳过" if pending else "通过"
            row["actual_result"] = f"JUnit: {len(selected)} instances; failures={errors}; skipped={pending}"
        else:
            row["actual_result"] = ""
    with (ROOT / "docs/test-cases.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat()
    summary = {"recorded_at": stamp, "source": str(junit_path.relative_to(ROOT)),
               "source_sha256": hashlib.sha256(junit_path.read_bytes()).hexdigest(),
               "tests": len(tests), "failures_or_errors": failures, "skipped": skipped,
               "passed": len(tests) - failures - skipped, "junit_timestamp": root.find("testsuite").attrib.get("timestamp"),
               "scope": "foundation_only; no business/MySQL/performance/security acceptance yet"}
    (junit_path.parent / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    code = {}
    for folder in ("app", "tests"):
        for path in sorted((ROOT / folder).rglob("*")):
            if path.is_file() and path.suffix in {".py", ".html", ".css", ".txt"}:
                code[str(path.relative_to(ROOT)).replace("\\", "/")] = hashlib.sha256(path.read_bytes()).hexdigest()
    (junit_path.parent / "verified-code-sha256.json").write_text(json.dumps(code, ensure_ascii=False, indent=2), encoding="utf-8")
    environment = {"recorded_at": stamp, "python": sys.version, "os": platform.platform(),
                   "logical_cpus": psutil.cpu_count(), "memory_bytes": psutil.virtual_memory().total,
                   "packages": {distribution.metadata["Name"]: distribution.version for distribution in metadata.distributions()},
                   "database_credentials_logged": False}
    (ROOT / "evidence/environment/python-environment.json").write_text(json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
