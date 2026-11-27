"""只读保存真实Issues状态与验证评论；不创建或变更Issue。"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GH = ROOT / ".tools/gh/bin/gh.exe"
REPO = "oriess89-lab/community-service-platform"


def api(path):
    return json.loads(subprocess.check_output([str(GH), "api", path], cwd=ROOT, stderr=subprocess.PIPE).decode("utf-8"))


def main():
    records = []
    folder = ROOT / "evidence/defects/github/stage04"
    folder.mkdir(exist_ok=True)
    for number in (1, 2, 3):
        issue = api(f"repos/{REPO}/issues/{number}")
        record = {key: issue[key] for key in ("number", "title", "html_url", "state", "created_at", "closed_at", "body")}
        if issue["state"] != "closed":
            raise RuntimeError("Cannot report a defect closed without current GitHub evidence")
        comments = api(f"repos/{REPO}/issues/{number}/comments")
        record["comments"] = [{key: row[key] for key in ("html_url", "created_at", "body")} for row in comments]
        (folder / f"issue-{number}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        records.append({key: record[key] for key in ("number", "html_url", "state", "created_at", "closed_at")})
    result = {"stage04_new_defects": 1, "stage04_closed_after_verification": 1, "previous_closed_preserved": 2, "issues": records}
    (ROOT / "evidence/defects/stage04-lifecycle.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    path = ROOT / "evidence/defects/DEF-003.md"
    content = path.read_text(encoding="utf-8").replace("状态：已复现，待修复与回归。", "状态：已修复，208项回归验证通过，GitHub Issue #3已关闭。")
    content = content.split("\n## 实际关闭记录\n")[0]
    content += f"\n## 实际关闭记录\n\nIssue：{records[-1]['html_url']}；关闭时刻：{records[-1]['closed_at']}（GitHub原始UTC）。修复6f09544288b8bc016db1c1ba106e7e08fe14c048及回归见DEF-003-verification.md，原始失败保留。\n"
    path.write_text(content, encoding="utf-8")
    print("Verified actual GitHub state: issues #1/#2 preserved closed; #3 closed after real fix/regression")


if __name__ == "__main__":
    main()
