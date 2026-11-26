"""提交前检查暂存路径和明显凭据；不输出命中内容。"""

import re
import subprocess


def main():
    paths = subprocess.check_output(["git", "diff", "--cached", "--name-only", "-z"]).decode("utf-8").split("\0")
    errors = []
    count = 0
    for path in filter(None, paths):
        count += 1
        parts = path.replace("\\", "/").split("/")
        if any(part in {".venv", ".tools", "private", "__pycache__"} for part in parts):
            errors.append((path, "ignored/private directory"))
        if any(part.startswith(".env") and part != ".env.example" for part in parts):
            errors.append((path, "local environment configuration"))
        if path.lower().endswith((".pem", ".key", ".dump")):
            errors.append((path, "credential/dump extension"))
        data = subprocess.check_output(["git", "show", ":" + path])
        if b"\0" in data:
            continue
        text = data.decode("utf-8-sig", errors="replace")
        if re.search(r"(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)", text):
            errors.append((path, "possible access token/private key"))
        for match in re.finditer(r"mysql\+pymysql://[^\s/:]+:([^\s@]+)@", text):
            if match.group(1) not in {"unused", "{password}"}:
                errors.append((path, "possible real database URL"))
    for path, reason in errors:
        print(f"REJECT: {path}: {reason} (content hidden)")
    if errors:
        return 1
    print(f"PASS: inspected {count} staged files; no forbidden path or obvious credential detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
