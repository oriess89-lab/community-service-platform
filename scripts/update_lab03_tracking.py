import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "docs/traceability-status.json"
statuses = json.loads(path.read_text(encoding="utf-8"))
artifacts = {
    "C3-1": "docs/diagrams/lab03-classes.png;docs/lab03-database-design.md",
    "C3-2": "docs/lab03-contracts.md;app/services/booking.py",
    "C3-3": "docs/lab03-database-design.md;app/domain/booking.py",
    "C3-4": "docs/diagrams/lab03-er.png;database/data-dictionary.md;database/schema_v001.sql;app/models/entities.py",
    "C3-5": "app/repositories/data.py;app/services/users.py;app/services/booking.py",
    "C3-6": "app/domain/booking.py;docs/lab03-contracts.md",
    "C3-7": "tests/mysql;docs/lab03-test-summary.md;docs/lab03-test-cases.csv",
    "C3-8": "reports/construction/lab03.md",
    "C3-PURPOSE-1": "docs/lab03-database-design.md;docs/lab03-contracts.md",
    "C3-SUBMIT-1": "docs/diagrams/lab03-classes.png",
    "C3-SUBMIT-2": "docs/lab03-contracts.md",
    "C3-SUBMIT-3": "database/data-dictionary.md;app/models/entities.py",
    "C3-SUBMIT-4": "tests/mysql;docs/lab03-test-summary.md",
    "C3-SUBMIT-5": "reports/construction/lab03.md",
}
for requirement, artifact in artifacts.items():
    statuses[requirement] = {"status": "实验三已完成，有代码及真实MySQL/契约证据" if requirement != "C3-8" else "实验三完整报告素材完成，最终合并Word待总交付汇编",
                             "artifact": artifact, "evidence": "docs/stage03-acceptance.md;evidence/construction/lab03/summary.json"}
for number in range(1, 8):
    statuses[f"T2-{number}"] = {"status": "正式白盒与单元测试已完成；完整素材待最终Word汇编",
                              "artifact": "docs/lab03-whitebox-formal.md;reports/testing/lab02.md",
                              "evidence": "evidence/testing/lab02/formal-stage03/paths-and-conditions.json;evidence/construction/lab03/summary.json"}
for number in (1, 2, 3, 4, 5, 6, 7):
    statuses[f"T3-{number}"] = {"status": "自底向上方案及服务/数据库集成已有实际结果；Web登录/跳转/会话/CSRF仍待实验四",
                              "artifact": "docs/lab03-integration-plan.md;reports/testing/lab03-preparation.md",
                              "evidence": "evidence/construction/lab03/summary.json"}
for requirement in ("FR-AUTH-01", "FR-AUTH-02", "FR-BOOK-01", "FR-BOOK-02", "FR-REVIEW-01", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11", "BR-12", "US-05", "US-07", "US-09", "US-10"):
    statuses[requirement] = {"status": "领域/持久化/事务服务已实现并验证；相应页面交互待实验四",
                            "artifact": "app/services;app/models;docs/lab03-contracts.md",
                            "evidence": "evidence/construction/lab03/summary.json"}
statuses["BR-16"] = {"status": "业务层幂等与参数冲突真实并发验证完成；浏览器请求未达/响应丢失仍待后续",
                      "evidence": "evidence/construction/lab03/summary.json"}
statuses["BR-17"] = {"status": "真实InnoDB事务/行锁/重叠并发/flush后回滚已验证；性能负载及Web端到端后续",
                      "evidence": "evidence/construction/lab03/summary.json"}
statuses["NFR-TEST-01"] = {"status": "三库隔离基线及第三阶段全量/正式分范围覆盖已有证据；系统测试后续",
                          "evidence": "docs/lab03-test-summary.md;evidence/construction/lab03/summary.json"}
statuses["T5-2"] = {"status": "两条真实缺陷已用GitHub Issues记录并关联证据，后续持续管理",
                    "evidence": "evidence/defects/stage03-lifecycle.json"}
statuses["T5-3"] = {"status": "两条真实缺陷已修复、验证并关闭，后续持续跟踪",
                    "evidence": "evidence/defects/stage03-lifecycle.json"}
path.write_text(json.dumps(statuses, ensure_ascii=False, indent=2), encoding="utf-8")
cases_path = ROOT / "docs/test-cases.csv"
rows = list(csv.DictReader(cases_path.open(encoding="utf-8-sig", newline="")))
for row in rows:
    if row["case_id"] == "TC-WB-01":
        row["status"] = "正式完成：实际代码复核、五路径追踪及分范围覆盖"
        row["actual_result"] = "4判定/V5；函数9/9语句8/8分支；领域153/153、66/66；全app690/709、163/176"
        row["result_source"] = "docs/lab03-whitebox-formal.md;evidence/construction/lab03/summary.json"
with cases_path.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print("C3-1..8 and formal T2 tracked; Web and system cases remain pending")
