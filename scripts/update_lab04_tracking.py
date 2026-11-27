"""只以阶段四实际完成证据更新追踪，系统测试与最终Word保持待办。"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
summary = json.loads((ROOT / "evidence/construction/lab04/summary.json").read_text(encoding="utf-8"))
path = ROOT / "docs/traceability-status.json"
statuses = json.loads(path.read_text(encoding="utf-8"))
rows = list(csv.DictReader((ROOT / "docs/traceability.csv").open(encoding="utf-8-sig", newline="")))
common = "docs/stage04-acceptance.md;evidence/construction/lab04/summary.json"
for row in rows:
    key = row["requirement_id"]
    if key.startswith("C4-"):
        statuses[key] = {"status": "实验四实现及真实交互验证完成；完整报告素材就绪，合并Word待最终交付",
                         "artifact": "docs/lab04-ui-design.md;reports/construction/lab04.md;docs/lab04-requirement-checklist.csv", "evidence": common}
    if key.startswith("T1-"):
        statuses[key] = {"status": "正式黑盒56/56浏览器通过；完整报告素材就绪，合并Word待最终汇编",
                         "artifact": "reports/testing/lab01.md;docs/lab02-web-blackbox-design.csv;evidence/testing/lab01/execution.csv", "evidence": common}
    if key.startswith("T3-"):
        statuses[key] = {"status": "自底向上Web四集成点正式完成；HTTP/会话/CSRF与SQL快照已有真实结果",
                         "artifact": "docs/lab04-integration.md;reports/testing/lab03.md;evidence/testing/lab03/web-integration.csv", "evidence": common}
    if key.startswith("FR-") or key in {f"BR-{i:02d}" for i in range(1, 18)} or key in {f"US-{i:02d}" for i in range(1, 14)}:
        statuses[key] = {"status": "本阶段六模块实现与对应业务验证完成；系统专项测试另行执行",
                         "artifact": "docs/lab04-module-functions.csv;app/blueprints;app/web;app/services", "evidence": common}
statuses["US-14"] = {"status": "本地启动、可复现数据与隔离证据完成；正式重构、系统测试和最终Word交付后续", "artifact": "docs/lab04-runbook.md", "evidence": common}
statuses["NFR-UX-01"] = {"status": "统一暖绿圆角、交互反馈与三种代表分辨率已有真实截图；九组合兼容性后续", "artifact": "app/static;docs/stage04-gallery.html", "evidence": common}
statuses["NFR-SEC-01"] = {"status": "安全机制及CSRF/权限/归属/真实闲置/安全跳转已验证；正式系统安全测试仍待下一阶段", "artifact": "app/web/security.py;tests/mysql/test_stage04_web.py", "evidence": common}
statuses["NFR-TEST-01"] = {"status": "208项全回归及分范围覆盖已验证；原175/白盒快照保留；系统测试后续", "artifact": "docs/lab04-test-summary.md", "evidence": common}
for key in ("T5-2", "T5-3"):
    statuses[key] = {"status": "真实缺陷管理持续；原#1/#2保留关闭，新增#3修复/208回归后真实关闭", "artifact": "reports/testing/lab05-management.md;evidence/defects/DEF-003.md", "evidence": "evidence/defects/stage04-lifecycle.json"}
path.write_text(json.dumps(statuses, ensure_ascii=False, indent=2), encoding="utf-8")

case_path = ROOT / "docs/test-cases.csv"
cases = list(csv.DictReader(case_path.open(encoding="utf-8-sig", newline="")))
for row in cases:
    key = row["case_id"]
    if key.startswith("TC-BB-"):
        counts = {"TC-BB-REG-01": 10, "TC-BB-REG-02": 10, "TC-BB-REG-03": 17, "TC-BB-SEARCH-01": 9, "TC-BB-BOOK-01": 10, "TC-BB-NET-01": 1, "TC-BB-NET-02": 1}
        row.update(status="通过：真实浏览器", precondition="明确testing/community_test及合成前置数据", steps="按原56条详细设计实际浏览器执行并核对HTTP/DB",
                   result_source="evidence/testing/lab01/execution.csv", executed_instances=counts[key], actual_result="对应原用例全部通过；网络两项包含在预约10项中，索引条目不可相加")
    elif key == "TC-INT-01":
        row.update(status="通过：四个Web集成点", precondition="实际六模块、CSRF、登录、独立测试库", result_source="evidence/testing/lab03/web-integration.csv", executed_instances=23,
                   actual_result="23条Web参数化自动用例，22个请求验收观察点，均通过；与208项及浏览器存在重叠")
    elif key in {"TC-SYS-IDLE-01", "TC-SYS-CAP-01", "TC-SYS-CONC-01"}:
        row.update(status="C3/C4前置验证通过；正式系统测试阶段仍待执行", result_source="docs/lab04-test-summary.md", actual_result="已有真实业务不变量/闲置/并发证据，不冒充正式系统性能、安全及兼容性测试")
with case_path.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(cases[0])); writer.writeheader(); writer.writerows(cases)
print("Tracked C4/T1/T3 actual results; T5 ongoing; system tests/final Word remain future")
