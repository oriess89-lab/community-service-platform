"""实际行追踪验证五条基本路径；条件真假和短路另行记录，不冒充工具统计。"""
import ast
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain import booking

ROOT = Path(__file__).resolve().parents[1]
source = Path(booking.__file__)
function = next(node for node in ast.parse(source.read_text(encoding="utf-8")).body if isinstance(node, ast.FunctionDef) and node.name == "validate_capacity")
decisions = [node for node in function.body if isinstance(node, ast.If)]
if len(decisions) != 4 or any(isinstance(node, ast.BoolOp) for node in ast.walk(function)):
    raise SystemExit("Selected function changed; update graph and path design before claiming coverage")
paths = []
for name, capacity, occupied, expected, expected_path in (
    ("P1", -1, 0, "INVALID_CAPACITY", [True]),
    ("P2", 2, -1, "INVALID_OCCUPANCY", [False, True]),
    ("P3", 2, 3, "INCONSISTENT_CAPACITY", [False, False, True]),
    ("P4", 1, 1, "SLOT_FULL", [False, False, False, True]),
    ("P5", 1, 0, 1, [False, False, False, False]),
):
    lines = []

    def trace(frame, event, arg):
        if frame.f_code is booking.validate_capacity.__code__ and event == "line":
            lines.append(frame.f_lineno)
        return trace

    sys.settrace(trace)
    try:
        actual = booking.validate_capacity(capacity, occupied)
    except booking.RuleViolation as error:
        actual = error.code
    finally:
        sys.settrace(None)
    truth = []
    for node in decisions:
        if node.lineno in lines:
            index = lines.index(node.lineno)
            truth.append(index + 1 < len(lines) and lines[index + 1] == node.body[0].lineno)
    paths.append({"id": name, "input": [capacity, occupied], "expected": expected, "actual": actual,
                  "executed_lines": lines, "actual_decisions": truth, "expected_decisions": expected_path,
                  "passed": actual == expected and truth == expected_path})

conditions = []
for value in ("2", -1, 1):
    a = type(value) is int
    b = value >= 0 if a else None
    conditions.append({"input": value, "A_type_is_int": a, "B_evaluated": a,
                       "B_nonnegative": b, "actual_helper_result": booking._nonnegative_integer(value)})
report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
          "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "function": "validate_capacity",
          "function_lines": [function.lineno, function.end_lineno], "decision_count": len(decisions),
          "nodes": 11, "edges": 14, "complexity": 14 - 11 + 2, "calculation": "E-N+2P=14-11+2=5; decisions+1=4+1=5",
          "paths": paths, "helper_condition_evaluations": conditions,
          "infeasible_basic_paths": [], "scope": "selected function decision-level graph; helper short circuit analyzed separately"}
folder = ROOT / "evidence/testing/lab02/formal-stage03"
folder.mkdir(parents=True, exist_ok=True)
(folder / "paths-and-conditions.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(0 if all(path["passed"] for path in paths) else 1)
