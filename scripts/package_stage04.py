"""白名单打包第四阶段审阅材料，实际核对远程HEAD并扫描本地秘密（不输出秘密）。"""
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, quote_plus

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = "第四阶段验收材料/"
REPO = "https://github.com/oriess89-lab/community-service-platform.git"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.PIPE).decode("utf-8").strip()


def main():
    summary = json.loads((ROOT / "evidence/construction/lab04/summary.json").read_text(encoding="utf-8"))
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("Finish the authorized real commits before packaging the final review snapshot")
    if git("remote", "get-url", "origin") != REPO:
        raise RuntimeError("Unexpected main repository")
    local = git("rev-parse", "HEAD")
    remote = git("ls-remote", "origin", "refs/heads/main").split()[0]
    if local != remote:
        raise RuntimeError("Local and remote HEAD differ; normal synchronization required")
    names = set()

    def add(name):
        path = ROOT / name
        if not path.is_file() or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError(f"Missing/outside selected material: {name}")
        names.add(path.relative_to(ROOT).as_posix())

    for name in ("stage04-acceptance.md", "stage04-gallery.html", "stage04-gallery.md", "lab04-runbook.md", "lab04-ui-design.md", "lab04-test-summary.md", "lab04-integration.md", "lab04-browser-case-changelog.md", "lab04-module-functions.csv", "lab04-requirement-checklist.csv", "lab04-implementation-notes.md", "requirements.md", "user-stories.md", "test-plan.md", "traceability.csv"):
        add("docs/"+name)
    for name in ("lab04-user-flow", "lab04-admin-flow", "lab04-pages"):
        for suffix in ("svg", "png"):
            add(f"docs/diagrams/{name}.{suffix}")
    for name in ("reports/construction/lab04.md", "reports/testing/lab01.md", "reports/testing/lab03.md", "reports/testing/lab05-management.md"):
        add(name)
    for path in (ROOT / "app/blueprints").glob("*.py"):
        add(path.relative_to(ROOT).as_posix())
    for directory in ("app/templates", "app/web"):
        for path in (ROOT / directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                add(path.relative_to(ROOT).as_posix())
    for name in ("app/static/css/site.css", "app/static/js/site.js", "app/static/vendor/bootstrap.min.css", "app/services/admin.py", "app/services/booking.py", "app/services/users.py", "app/domain/booking.py", "app/models/entities.py", "app/repositories/data.py", "app/extensions.py", "app/__init__.py", "tests/mysql/test_stage04_web.py", "tests/mysql/test_stage04_admin.py", "tests/mysql/conftest.py", "scripts/browser_stage04.py", "scripts/run_stage04.py", "scripts/serve_local.py", "scripts/verify_stage04_launch.py"):
        add(name)
    for directory in ("evidence/testing/lab01", "evidence/testing/lab03", summary["regression"]):
        for path in (ROOT / directory).rglob("*"):
            if path.is_file() and "htmlcov" not in path.parts:
                add(path.relative_to(ROOT).as_posix())
    for path in (ROOT / summary["browser"]).glob("*.json"):
        if path.name != "diagram-render.json":  # 图已按最终校正版本单独渲染。
            add(path.relative_to(ROOT).as_posix())
    for path in (ROOT / summary["browser"] / "screenshots").glob("*.png"):
        add(path.relative_to(ROOT).as_posix())
    for name in ("summary.json", "coverage-scopes.csv", "diagram-render.json", "local-launch.json"):
        add("evidence/construction/lab04/"+name)
    for name in ("DEF-003.md", "DEF-003-verification.md", "stage04-lifecycle.json"):
        add("evidence/defects/"+name)
    for path in (ROOT / "evidence/defects/github/stage04").glob("*.json"):
        add(path.relative_to(ROOT).as_posix())
    for name in ("pytest.txt", "junit.xml", "run.json"):
        add("evidence/construction/lab04/runs/20261127-204401-434860-web-boundary-verification/"+name)
    add("evidence/environment/stage04-github-sync.json")
    add("evidence/environment/stage04-git-audit.json")
    add("evidence/construction/lab04/git-history.json")

    settings = dotenv_values(ROOT / ".env")
    secrets = set()
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL"):
        if settings.get(key):
            password = make_url(settings[key]).password
            if password:
                secrets.update(value.encode() for value in (password, quote(password, safe=""), quote_plus(password)))
    if settings.get("SECRET_KEY"):
        secrets.add(settings["SECRET_KEY"].encode())
    payloads = {}
    for name in sorted(names):
        parts = name.split("/")
        if any(part in {".git", ".venv", ".tools", "__pycache__", "browser-profile", "private"} or part.startswith(".env") for part in parts):
            raise ValueError("Forbidden archive path: "+name)
        content = (ROOT / name).read_bytes()
        if any(secret in content for secret in secrets):
            raise ValueError("Selected file contains a local secret; value hidden: "+name)
        if re.search(rb"(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)", content):
            raise ValueError("Possible access credential in selected file; content hidden: "+name)
        payloads[name] = content
    final_proof = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "repository": REPO,
                   "branch": "main", "local_commit": local, "remote_commit": remote, "identical": True,
                   "worktree_clean": True, "normal_push_only": True,
                   "python_evidence": summary["regression"], "browser_evidence": summary["browser"]}
    payloads["FINAL-GIT-VERIFICATION.json"] = json.dumps(final_proof, ensure_ascii=False, indent=2).encode("utf-8")
    payloads["README-审阅导航.md"] = f"""# 第四阶段审阅包

先阅读docs/stage04-acceptance.md（完整15项），再用浏览器打开docs/stage04-gallery.html（31张真实截图）。流程图在docs/diagrams；范围/未覆盖代码见docs/lab04-test-summary.md；原56例执行表在evidence/testing/lab01/execution.csv，四接口Web日志/观察表在evidence/testing/lab03及本轮web-integration目录。

实测208项pytest全过、56浏览器例全过；不能将二者或集成观察相加。网络故障两种情况、真实闲置等待、管理容量并发均有原始记录。DEF-003失败/修复/回归/关闭证据完整，原#1/#2真实关闭状态保留。

app和tests仅选取核心Web实现与相关事务/领域依赖供审阅，不是整个可独立运行的项目；运行请在原项目按docs/lab04-runbook.md操作。没有.env、密码配置、工具、虚拟环境、Git目录、浏览器资料或数据库导出。合成测试数据与测试源码中的测试密码不属于真实个人凭据。

最终交付提交：{local}；正常推送后实际读取远程main={remote}，两者一致，见FINAL-GIT-VERIFICATION.json。Git内公开stage04-github-sync.json是稍早提交的真实同步快照；本文件为打包当时的最终核对，避免宣称提交能包含自身提交哈希。

清单manifest.json记录逐文件SHA256。只包含第四阶段集中材料和代表源码；历史阶段完整证据保留在原项目。实验五、正式系统测试及两份最终合并Word尚待后续验收授权。
""".encode("utf-8")
    manifest = {"package_id": "community-stage04-review", "commit": local, "python": sys.version.split()[0],
                "files": [{"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()} for name, content in payloads.items()]}
    payloads["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    folder = ROOT / "dist"
    folder.mkdir(exist_ok=True)
    target = folder / "第四阶段验收材料.zip"
    if target.exists():
        with zipfile.ZipFile(target) as previous:
            identity = json.loads(previous.read(ARCHIVE_ROOT+"manifest.json"))
        if identity.get("package_id") != manifest["package_id"]:
            raise RuntimeError("Refuse to replace an unrelated archive")
    candidate = folder / "stage04-review.tmp.zip"
    with zipfile.ZipFile(candidate, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in payloads.items():
            archive.writestr(ARCHIVE_ROOT+name, content)
    with zipfile.ZipFile(candidate) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(payloads)
        for record in manifest["files"]:
            assert hashlib.sha256(archive.read(ARCHIVE_ROOT+record["path"])).hexdigest() == record["sha256"]
    candidate.replace(target)
    result = {"archive": str(target), "files": len(payloads), "bytes": target.stat().st_size,
              "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "commit": local, "remote_identical": True,
              "no_local_secrets_or_forbidden_paths": True, "zip_crc_and_file_hashes_verified": True}
    (folder / "stage04-package-summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
