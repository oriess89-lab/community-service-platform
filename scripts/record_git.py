"""将首次提交前的验证文件摘要关联到真实提交，不重写历史。"""

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    commit = git("rev-parse", "HEAD").decode().strip()
    manifest = json.loads((ROOT / "evidence/construction/lab01/baseline/verified-code-sha256.json").read_text(encoding="utf-8"))
    mismatched = [path for path, expected in manifest.items()
                  if hashlib.sha256(git("show", f"{commit}:{path}")).hexdigest() != expected]
    record = {"verified_code_commit": commit,
              "verification_run": "evidence/construction/lab01/20261126-230725/run.json",
              "unit_test_result": "evidence/construction/lab01/baseline/junit.xml",
              "code_sha256_manifest": "evidence/construction/lab01/baseline/verified-code-sha256.json",
              "verified_files": len(manifest), "mismatched": mismatched,
              "explanation": "Verification happened in the pre-commit working tree. This later mapping verifies identical committed code bytes."}
    if mismatched:
        raise SystemExit("Committed code does not match the verified manifest; do not claim mapping success")
    (ROOT / "evidence/construction/lab01/code-commit-map.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    history = git("log", "--format=fuller", "--date=iso-strict").decode("utf-8")
    (ROOT / "docs/git-history.txt").write_text(
        "真实提交历史快照，截至首次代码提交。之后的证据整理提交请用 git log --oneline 查看。\n\n" + history,
        encoding="utf-8",
    )
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
