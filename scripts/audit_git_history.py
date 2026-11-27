"""检查全部待同步历史，匹配本机实际密码仅在内存进行，输出不含命中值。"""
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, quote_plus

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    secrets = set()
    settings = dotenv_values(ROOT / ".env")
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL"):
        if settings.get(key):
            password = make_url(settings[key]).password
            if password:
                secrets.update(value.encode() for value in (password, quote(password, safe=""), quote_plus(password)))
    if settings.get("SECRET_KEY"):
        secrets.add(settings["SECRET_KEY"].encode())
    revisions = git("rev-list", "--all").decode().splitlines()
    violations, scanned = [], set()
    paths = set()
    for revision in revisions:
        for entry in git("ls-tree", "-r", "-z", revision).split(b"\0"):
            if not entry:
                continue
            metadata, raw_path = entry.split(b"\t", 1)
            object_id = metadata.split()[2].decode()
            path = raw_path.decode("utf-8")
            paths.add(path)
            parts = path.split("/")
            if any(part in {".tools", ".venv", "__pycache__", "private"} or part.startswith("browser-profile")
                   or (part.startswith(".env") and part != ".env.example") for part in parts):
                violations.append({"path": path, "reason": "forbidden historical path"})
            if object_id in scanned:
                continue
            scanned.add(object_id)
            data = git("cat-file", "blob", object_id)
            if any(secret in data for secret in secrets):
                violations.append({"path": path, "reason": "local secret matched (value hidden)"})
            if re.search(rb"(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)", data):
                violations.append({"path": path, "reason": "token/private-key pattern (value hidden)"})
    ignored = git("check-ignore", ".env", ".tools/gh/bin/gh.exe", ".venv/Scripts/python.exe").decode().splitlines()
    report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "commits_scanned": len(revisions), "unique_blobs_scanned": len(scanned), "historical_paths_scanned": len(paths),
              "ignored_targets": ignored, "violations": violations, "status": "passed" if not violations and len(ignored) == 3 else "failed"}
    target = ROOT / "evidence/environment/local-verification/git-audit"
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
    (target / f"{stamp}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (target / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
