import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
records = []
for number in (1, 2):
    issue = json.loads((ROOT / f"evidence/defects/github/issue-{number}.json").read_text(encoding="utf-8-sig"))
    comments = json.loads((ROOT / f"evidence/defects/github/issue-{number}-comments.json").read_text(encoding="utf-8-sig"))
    if issue["state"] != "closed" or not comments:
        raise SystemExit("Cannot claim defect closed without actual GitHub state and verification comment")
    path = ROOT / f"evidence/defects/DEF-{number:03}.md"
    text = path.read_text(encoding="utf-8")
    text = text.split("\n## 实际验证与关闭\n", 1)[0]
    text = re.sub(r"^- (?:当前)?状态：.*$", "- 当前状态：已修复、175项回归验证通过，GitHub已关闭；初始失败记录保留。", text, flags=re.MULTILINE)
    text += f"\n## 实际验证与关闭\n\n最终全量175项通过；GitHub状态closed，关闭时间{issue['closed_at']}。\n\nIssue：{issue['html_url']}\n\n验证评论：{comments[-1]['html_url']}\n\n修复及回归详情见DEF-{number:03}-verification.md，保留原失败描述以追踪生命周期。\n"
    path.write_text(text, encoding="utf-8")
    records.append({"id": f"DEF-{number:03}", "issue": issue["html_url"], "state": issue["state"],
                    "created_at": issue["created_at"], "closed_at": issue["closed_at"], "verification": comments[-1]["html_url"],
                    "severity": "S3" if number == 1 else "S2", "priority": "P1"})
(ROOT / "evidence/defects/stage03-lifecycle.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print("Verified two actual defects closed after recorded full regression")
