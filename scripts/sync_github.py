"""使用既有认证正常同步并验证远程HEAD；不强推、不改仓库配置。"""
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GH = ROOT / ".tools/gh/bin/gh.exe"
REPOSITORY = "oriess89-lab/community-service-platform"


def run(*command):
    return subprocess.check_output(command, cwd=ROOT, stderr=subprocess.PIPE).decode("utf-8").strip()


def main():
    report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat()}
    try:
        if run("git", "remote", "get-url", "origin") != f"https://github.com/{REPOSITORY}.git":
            raise ValueError("Unexpected origin")
        repository = json.loads(run(str(GH), "api", f"repos/{REPOSITORY}"))
        report.update(repository=REPOSITORY, issues_enabled=repository["has_issues"],
                      permissions=repository["permissions"], default_branch=repository["default_branch"],
                      authenticated_account=run(str(GH), "api", "user", "--jq", ".login"))
        if not repository["permissions"].get("push"):
            raise ValueError("Missing push permission")
        # 再次审计当前全部历史，检查失败则不推送。
        run(str(ROOT / ".venv/Scripts/python.exe"), "scripts/audit_git_history.py")
        run("git", "fetch", "origin")
        report["remote_before"] = run("git", "ls-remote", "origin", "refs/heads/main")
        run("git", "push", "--set-upstream", "origin", "main")
        local = run("git", "rev-parse", "HEAD")
        remote = run("git", "ls-remote", "origin", "refs/heads/main").split()[0]
        report.update(local_commit=local, remote_commit=remote, identical=local == remote,
                      issues_count=int(run(str(GH), "api", f"repos/{REPOSITORY}/issues?state=all&per_page=100", "--jq", "length")),
                      status="passed" if local == remote else "failed")
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__)
        if isinstance(error, subprocess.CalledProcessError):
            report["exit_code"] = error.returncode
            # 不将可能包含凭据的外部命令错误正文写入公开证据。
    target = ROOT / "evidence/environment/local-verification/github-sync"
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
    (target / f"{stamp}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (target / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
