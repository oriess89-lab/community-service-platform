"""从真实成功批次聚合统计，保持各覆盖范围和分母，不推测未执行结果。"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summary(items):
    fields = ("covered_lines", "num_statements", "covered_branches", "num_branches", "excluded_lines")
    result = {field: sum(item.get(field, 0) for item in items) for field in fields}
    result["statement_percent"] = round(100 * result["covered_lines"] / result["num_statements"], 4) if result["num_statements"] else None
    result["branch_percent"] = round(100 * result["covered_branches"] / result["num_branches"], 4) if result["num_branches"] else None
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    if meta["pytest_exit_code"] or meta["failures"] or meta["errors"] or meta["skipped"] or not meta["development_counts_unchanged"]:
        raise SystemExit("Cannot publish a passing summary from this batch")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    for name, expected in meta["source_sha256"].items():
        committed = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT)
        if hashlib.sha256(committed).hexdigest() != expected:
            raise SystemExit(f"Tested source differs from selected commit: {name}")
    coverage = json.loads((run / "coverage.json").read_text(encoding="utf-8"))
    files = {name.replace("\\", "/"): item for name, item in coverage["files"].items()}
    core = files["app/domain/booking.py"]
    scopes = {"selected_validate_capacity": summary([core["functions"]["validate_capacity"]["summary"]]),
              "booking_domain_file": summary([core["summary"]]),
              "all_app": summary([coverage["totals"]]),
              "repositories": summary([item["summary"] for name, item in files.items() if name.startswith("app/repositories/")]),
              "business_services": summary([item["summary"] for name, item in files.items() if name.startswith("app/services/")]),
              "orm_models": summary([item["summary"] for name, item in files.items() if name.startswith("app/models/")])}
    missing = {name: [{"line": line, "code": (ROOT / name).read_text(encoding="utf-8").splitlines()[line - 1].strip()} for line in item["missing_lines"]]
               for name, item in files.items() if item["missing_lines"]}
    concurrent = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((run / "concurrency").glob("*.json"))]
    if len(concurrent) != 6 or not all(item["overlap_confirmed"] for item in concurrent):
        raise SystemExit("Missing actual overlap proof")
    report = {"run": str(run.relative_to(ROOT)).replace("\\", "/"), "verified_source_commit": commit,
              "tests": meta["tests"], "passed": meta["passed"], "baseline_tests": 124, "new_tests": meta["tests"] - 124,
              "coverage_scopes": scopes, "uncovered_source": missing, "concurrency": concurrent,
              "development_counts_unchanged": True, "coverage_rules": "source=app, no application files omitted, excluded_lines=0; dependencies/scripts/tests not in app denominator; statement and branch percentages separate"}
    target = ROOT / "evidence/construction/lab03/summary.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 第三阶段实际测试摘要", "", f"成功批次：`{report['run']}`；源码与真实提交`{commit}`逐文件SHA256一致。", "",
             f"全量{meta['tests']}通过，含124项保留基线和{meta['tests'] - 124}项新增；无失败/错误/跳过。", "",
             "| 范围 | 语句覆盖/分母 | 语句% | 分支覆盖/分母 | 分支% |", "| --- | --- | --- | --- | --- |"]
    for name, item in scopes.items():
        lines.append(f"| {name} | {item['covered_lines']}/{item['num_statements']} | {item['statement_percent']} | {item['covered_branches']}/{item['num_branches']} | {item['branch_percent'] if item['branch_percent'] is not None else '不适用'} |")
    lines += ["", "175项自动化、五条基本路径跟踪和既有55条模块黑盒存在重复覆盖，不相加冒充独立测试数量。56条页面黑盒仍未执行。", "",
              "## 实际并发", "", "| 场景 | 重叠 | 记录数 | 已消耗/容量 | 邀请数 | 结果 |", "| --- | --- | --- | --- | --- | --- |"]
    for item in concurrent:
        outcomes = "; ".join(value.get("code", "replayed" if value.get("replayed") else "success") for value in item["outcomes"])
        lines.append(f"| {item['scenario']} | {item['overlap_confirmed']} | {item['record_count']} | {item['consumed']}/{item['capacity']} | {item['invitation_count']} | {outcomes} |")
    lines += ["", "各批次连接ID、事务起止、持锁等待、原始结果和最终数据库记录均在对应concurrency JSON。测试前后开发库计数一致。"]
    (ROOT / "docs/lab03-test-summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"tests": report["tests"], "source_commit": commit, "coverage_scopes": scopes}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
