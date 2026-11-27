"""只读核对模型与现有MySQL结构，记录实际列、唯一键、外键和CHECK。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import inspect, select, text

from app.extensions import db
from app import models
from app.persistence import checked_engine, verify_identity

ROOT = Path(__file__).resolve().parents[1]
report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "environments": []}
for environment in ("development", "testing"):
    engine = checked_engine(environment)
    try:
        inspector = inspect(engine)
        tables, violations = {}, []
        if set(inspector.get_table_names()) != set(db.metadata.tables):
            violations.append("table names differ from metadata")
        with engine.connect() as connection:
            for name, expected in db.metadata.tables.items():
                columns = inspector.get_columns(name)
                unique = inspector.get_unique_constraints(name)
                foreign = inspector.get_foreign_keys(name)
                checks = inspector.get_check_constraints(name)
                actual_names = {column["name"] for column in columns}
                if actual_names != set(expected.columns.keys()):
                    violations.append(f"{name}: columns differ")
                expected_unique = {tuple(column.name for column in constraint.columns) for constraint in expected.constraints if constraint.__class__.__name__ == "UniqueConstraint"}
                if expected_unique != {tuple(item["column_names"]) for item in unique}:
                    violations.append(f"{name}: unique constraints differ")
                expected_checks = {constraint.name for constraint in expected.constraints if constraint.__class__.__name__ == "CheckConstraint"}
                if expected_checks != {item["name"] for item in checks}:
                    violations.append(f"{name}: check constraints differ")
                expected_foreign = {(foreign_key.parent.name, foreign_key.column.table.name, foreign_key.column.name) for foreign_key in expected.foreign_keys}
                actual_foreign = {(column, item["referred_table"], referred) for item in foreign for column, referred in zip(item["constrained_columns"], item["referred_columns"])}
                if expected_foreign != actual_foreign:
                    violations.append(f"{name}: foreign keys differ")
                tables[name] = {"columns": [{**column, "type": str(column["type"])} for column in columns],
                                "unique": unique, "foreign_keys": foreign, "checks": checks,
                                "indexes": inspector.get_indexes(name), "options": inspector.get_table_options(name),
                                "row_count": connection.scalar(select(__import__('sqlalchemy').func.count()).select_from(expected))}
            version = connection.execute(text("SELECT version, applied_at FROM schema_versions")).all()
        report["environments"].append({"environment": environment, **verify_identity(engine, environment),
                                       "tables": tables, "version": [list(row) for row in version],
                                       "violations": violations, "status": "passed" if not violations else "failed"})
    finally:
        engine.dispose()
folder = ROOT / "evidence/construction/lab03/schema"
folder.mkdir(parents=True, exist_ok=True)
(folder / "actual-structure.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(json.dumps({"environments": [{"environment": item["environment"], "status": item["status"], "table_count": len(item["tables"]), "violations": item["violations"]} for item in report["environments"]]}, ensure_ascii=False, indent=2))
raise SystemExit(0 if all(item["status"] == "passed" for item in report["environments"]) else 1)
