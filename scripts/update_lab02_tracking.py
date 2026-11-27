"""将本阶段实际成果更新到可持续生成的追踪状态，不提前标记后续完成。"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
target = ROOT / "docs/traceability-status.json"
status = json.loads(target.read_text(encoding="utf-8"))
artifacts = {
    "C2-1": "docs/lab02-module-design.md;docs/diagrams/module-structure.png",
    "C2-2": "docs/lab02-module-design.md",
    "C2-3": "docs/lab02-module-design.md;app/domain/booking.py",
    "C2-4": "docs/lab02-tdd.md;evidence/construction/lab02/mapping.json",
    "C2-5": "docs/lab02-blackbox.md;evidence/construction/lab02/blackbox/execution.csv",
    "C2-6": "docs/lab02-tdd.md;evidence/environment/local-verification/github-sync/latest.json",
    "C2-7": "reports/construction/lab02.md",
    "C2-PURPOSE-1": "docs/lab02-module-design.md;docs/lab02-tdd.md",
    "C2-SUBMIT-1": "docs/lab02-module-design.md;docs/diagrams/module-structure.png",
    "C2-SUBMIT-2": "docs/lab02-module-design.md;app/domain/booking.py",
    "C2-SUBMIT-3": "evidence/construction/lab02/blackbox/execution.csv;evidence/construction/lab02/review/run.json",
    "C2-SUBMIT-4": "docs/lab02-tdd.md",
    "C2-SUBMIT-5": "reports/construction/lab02.md",
}
for key, artifact in artifacts.items():
    state = "实验二本阶段已完成，详见阶段验收"
    if key == "C2-7":
        state = "实验二完整报告素材已完成；最终合并Word待汇编"
    if key == "C2-6":
        state = "真实增量提交完成；正常远程同步凭证见本机latest.json"
    status[key] = {"status": state, "artifact": artifact, "evidence": "docs/stage02-acceptance.md;evidence/construction/lab02/mapping.json"}
for key in ("T1-2", "T1-3", "T1-4"):
    status[key] = {"status": "页面黑盒设计完成；尚未执行，实际结果留空",
                   "artifact": "docs/lab02-web-blackbox-design.csv;reports/testing/lab01-design.md"}
status["T1-1"] = {"status": "统一六模块需求阅读和基线已落实；页面功能测试仍待实现后执行",
                   "artifact": "docs/requirements.md;docs/user-stories.md"}
for key in ("T2-1", "T2-2", "T2-3", "T2-4", "T2-5", "T2-6"):
    status[key] = {"status": "阶段二纯核心白盒准备及单元测试已有证据；实验三后按最终代码复核",
                   "artifact": "docs/lab02-whitebox.md;reports/testing/lab02-preparation.md",
                   "evidence": "evidence/testing/lab02/coverage-reviewed;evidence/construction/lab02/mapping.json"}
for key in ("BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "US-05", "US-07", "US-10"):
    status[key] = {"status": "纯规则部分已实现并测试；页面/持久化/事务后续实施",
                   "artifact": "app/domain/booking.py;docs/lab02-module-design.md",
                   "evidence": "evidence/construction/lab02/blackbox/execution.csv"}
status["BR-11"] = {"status": "仅状态决策标志已实现；邀请写入/唯一性/事务仍待后续"}
status["NFR-TEST-01"] = {"status": "三库隔离及纯核心当前覆盖快照已验证；完整系统测试待后续",
                         "evidence": "evidence/environment/mysql-isolation.json;evidence/testing/lab02/coverage-reviewed"}
status["NFR-PROC-01"] = {"status": "两阶段真实增量、TDD及本轮真实重构已落实；实验五两种重构与最终交付仍待后续",
                         "evidence": "docs/lab02-tdd.md;evidence/construction/lab02/mapping.json"}
target.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")

cases_path = ROOT / "docs/test-cases.csv"
rows = list(csv.DictReader(cases_path.open(encoding="utf-8-sig", newline="")))
for row in rows:
    if row["case_id"] == "TC-WB-01":
        row["status"] = "阶段二白盒准备及纯核心执行完成；最终版本待实验三复核"
        row["actual_result"] = "validate_capacity复杂度5；104核心通过；语句153/153、分支66/66仅限领域文件"
        row["result_source"] = "docs/lab02-whitebox.md;evidence/testing/lab02/coverage-reviewed"
with cases_path.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print("Updated stage-specific statuses; all page/system/transaction cases remain unexecuted")
