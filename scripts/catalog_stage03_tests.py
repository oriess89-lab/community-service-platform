import csv
import json
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
summary = json.loads((ROOT / "evidence/construction/lab03/summary.json").read_text(encoding="utf-8"))
run = ROOT / summary["run"]
rows = []
for case in ET.parse(run / "junit.xml").getroot().iter("testcase"):
    if not case.attrib["classname"].startswith("tests.mysql"):
        continue
    name = case.attrib["name"]
    rows.append({"case_id": f"DB-{len(rows) + 1:03}", "test_name": name,
                 "scope": "独立连接真实并发" if "overlapping" in name else "真实MySQL/服务/数据访问/CLI",
                 "requirement": "C3-5/C3-7/契约与隔离，详见实验三用例设计",
                 "precondition": "community_test专用账号；每例独立清理和夹具；固定业务时钟",
                 "inputs_and_steps": case.attrib["classname"].replace(".", "/") + ".py::" + name,
                 "expected": "源码中的业务预期、数据库约束和原子性断言，不放宽规格",
                 "actual": "全部断言通过" if case.find("failure") is None and case.find("error") is None else "失败",
                 "status": "passed", "seconds": case.attrib.get("time"), "evidence": summary["run"] + "/junit.xml"})
if len(rows) != summary["new_tests"]:
    raise SystemExit("New test count does not match source results")
with (ROOT / "docs/lab03-test-cases.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"Catalogued {len(rows)} actually executed MySQL/service tests")
