"""生成待执行的页面测试设计及由真实源码/日志推导的阶段材料。"""
import ast
import csv
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_web_cases():
    rows = []

    def add(case_id, requirement, category, data, expected, precondition="其他字段合法；独立清理后的测试账号数据"):
        rows.append(dict(case_id=case_id, requirement=requirement, category=category, precondition=precondition,
                         input=json.dumps(data, ensure_ascii=False),
                         steps="真实浏览器打开对应页面→输入/操作→提交→检查页面跳转和提示→记录HTTP状态→按用例检查数据库",
                         expected=expected, status="待执行：页面功能未实现", actual="", evidence=""))

    username = [
        ("有效最短", "a_1", True), ("有效最长", "a" * 20, True), ("有效常规", "resident_01", True),
        ("必填", "", False), ("下边界", "a1", False), ("上边界外", "a" * 21, False),
        ("非法中文", "居民001", False), ("非法空格", "user name", False), ("非法符号", "user!", False),
        ("大小写重复", "RESIDENT_01", False),
    ]
    for number, (label, value, valid) in enumerate(username, 1):
        add(f"WEB-REG-U{number:02}", "BR-01", "用户名等价类/边界：" + label, {"username": value},
            "注册成功且新增一条哈希密码账号" if valid else "明确拒绝且不新增账号",
            "重复类预先存在resident_01，其他用例不存在该用户名；其他字段独立合法")
    passwords = [
        ("有效8位", "A1bcdefg", "A1bcdefg", True), ("有效32位", "A1" + "x" * 30, "A1" + "x" * 30, True),
        ("必填", "", "", False), ("7位", "A1bcdef", "A1bcdef", False),
        ("33位", "A1" + "x" * 31, "A1" + "x" * 31, False),
        ("无数字", "abcdefgh", "abcdefgh", False), ("无字母", "12345678", "12345678", False),
        ("确认不一致", "A1bcdefg", "A1bcdefh", False), ("确认缺失", "A1bcdefg", "", False),
        ("首空格不自动去除", " A1bcdef", " A1bcdef", True),
    ]
    for number, (label, value, confirmation, valid) in enumerate(passwords, 1):
        add(f"WEB-REG-P{number:02}", "BR-02", "密码等价类/边界：" + label,
            {"password": value, "confirm_password": confirmation}, "成功且可用原密码登录、库中为哈希" if valid else "字段错误、不新增账号")
    emails = [
        ("有效", "resident01@example.com", True), ("空", "", False), ("缺at", "resident.example.com", False),
        ("缺域", "resident@", False), ("内部空格", "resident @example.com", False),
        ("重复", "resident01@example.com", False), ("大小写重复", "RESIDENT01@EXAMPLE.COM", False),
        ("首尾空白规范化", " resident02@example.com ", True),
    ]
    for number, (label, value, valid) in enumerate(emails, 1):
        add(f"WEB-REG-E{number:02}", "BR-03", "邮箱等价类：" + label, {"email": value},
            "规范化后成功且唯一" if valid else "拒绝且不新增账号", "重复类预置相应邮箱；其他情况使用独立合法未注册字段")
    phones = [
        ("有效11位", "13800138000", True), ("空", "", False), ("10位", "1380013800", False),
        ("12位", "138001380000", False), ("非法号段", "12800138000", False),
        ("含字母", "1380013800A", False), ("全角数字", "１３８００１３８０００", False),
        ("重复", "13800138000", False), ("首尾空白", " 13900139000 ", True),
    ]
    for number, (label, value, valid) in enumerate(phones, 1):
        add(f"WEB-REG-M{number:02}", "BR-03", "手机号等价类/边界：" + label, {"phone": value},
            "去首尾空白后成功且唯一" if valid else "拒绝且不新增账号", "重复类预置手机号；其他情况使用独立合法未注册字段")
    searches = [("空关键词", "", "显示全部可用服务"), ("1字符", "家", "返回正确匹配"),
                ("49字符", "家" * 49, "接受并正确检索"), ("50字符", "家" * 50, "接受并正确检索"),
                ("51字符", "家" * 51, "提示长度上限而非500"),
                ("特殊通配字符", "%_", "按字面搜索，不作为SQL通配符"),
                ("特殊脚本字符", "<script>alert(1)</script>", "按文本检索且不执行脚本"),
                ("无匹配", "不存在的测试服务XYZ", "明确空状态"),
                ("纯空白", "   ", "按空关键词处理")]
    for number, (label, value, expected) in enumerate(searches, 1):
        add(f"WEB-SEARCH-{number:02}", "BR-04", "边界值/特殊类：" + label, {"keyword": value}, expected,
            "使用可复现服务数据，预置文字家及字面%_的服务；无页面写入")
    flows = [
        ("基本流", "已登录→选有效服务→未来空闲时段→完整联系信息→提交", "成功创建一次预约、占1名额、个人记录可查", "BR-05"),
        ("未登录", "未登录直接访问预约和提交", "转登录/拒绝，数据库无新增", "BR-05"),
        ("信息缺失", "分别省略服务、时段、联系人、手机号", "逐项错误且不写入", "BR-05"),
        ("时段已满", "其他账号已占满指定时段", "明确满额且记录/名额不变", "BR-07"),
        ("已开始", "固定测试时钟等于时段开始", "禁止新建且无写入", "BR-08"),
        ("重复预约", "同账号对已有有效预约时段再次提交", "不新增、不二次占位，提示已有/重复", "BR-06"),
        ("请求未到达", "拦截预约请求令其不发往服务器，再用原请求标识重试", "首次无写入；提示待确认；重试仅一条并可查", "BR-16"),
        ("响应丢失", "服务端确认提交后丢弃响应，再用原请求标识重试并查询", "首次已有一条；重试仍同一结果、不二次占位", "BR-16"),
        ("完成不释放", "管理员完成已确认预约后检查原时段", "完成仍消耗名额，开始后也禁止新约", "BR-07"),
        ("取消释放", "开始前取消本人有效预约后重新预约", "释放一次，可重新预约，旧记录保留", "BR-09"),
    ]
    for number, (label, flow, expected, requirement) in enumerate(flows, 1):
        add(f"WEB-BOOK-{number:02}", requirement, "场景法：" + label, {"flow": flow}, expected,
            "测试库、独立账号、固定测试时钟和可控网络故障点；正式页面完成后执行")
    with (ROOT / "docs/lab02-web-blackbox-design.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def build_mapping():
    candidates = subprocess.check_output(["git", "log", "--format=%H", "--", "app/domain/booking.py"], cwd=ROOT).decode().splitlines()
    phases = {}
    for phase in ("red", "green", "refactor", "review"):
        record = json.loads((ROOT / f"evidence/construction/lab02/{phase}/run.json").read_text(encoding="utf-8"))
        expected = record["source_sha256"]["app/domain/booking.py"]
        matching = []
        for commit in candidates:
            source = subprocess.check_output(["git", "show", f"{commit}:app/domain/booking.py"], cwd=ROOT)
            if hashlib.sha256(source).hexdigest() == expected:
                matching.append(commit)
        if not matching:
            raise ValueError(f"No committed code matches {phase}")
        phases[phase] = {"code_commit": matching[-1], "source_sha256": expected,
                         "tests": record["tests"], "passed": record["passed"], "failures": record["failures"],
                         "errors": record["errors"], "source": f"evidence/construction/lab02/{phase}/run.json"}
    source_path = ROOT / "app/domain/booking.py"
    function = next(node for node in ast.parse(source_path.read_text(encoding="utf-8")).body
                    if isinstance(node, ast.FunctionDef) and node.name == "validate_capacity")
    decisions = sum(isinstance(node, ast.If) for node in ast.walk(function))
    if decisions != 4:
        raise ValueError("Control-flow analysis requires updating")
    coverage = json.loads((ROOT / "evidence/testing/lab02/coverage-reviewed/coverage.json").read_text(encoding="utf-8"))
    report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "phases": phases,
              "current_code_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
              "whitebox_function": {"name": "validate_capacity", "line": function.lineno, "end_line": function.end_lineno,
                                    "decision_nodes": decisions, "nodes": 11, "edges": 14, "cyclomatic_complexity": 5},
              "current_coverage_totals": coverage["totals"],
              "review_test_sha256": hashlib.sha256((ROOT / "tests/unit/test_booking_review.py").read_bytes()).hexdigest(),
              "scope": "current pure-rule snapshot, not final application coverage/condition/path statistics"}
    review_commit = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", "tests/unit/test_booking_review.py"], cwd=ROOT).decode().strip()
    if review_commit:
        committed_review = subprocess.check_output(["git", "show", f"{review_commit}:tests/unit/test_booking_review.py"], cwd=ROOT)
        if hashlib.sha256(committed_review).hexdigest() != report["review_test_sha256"]:
            raise ValueError("Review test source differs from its recorded commit")
        report["review_test_commit"] = review_commit
    (ROOT / "evidence/construction/lab02/mapping.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    count = build_web_cases()
    report = build_mapping()
    print(json.dumps({"pending_web_design_cases": count, "mapping": report}, ensure_ascii=False, indent=2))
