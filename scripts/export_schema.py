"""从实际ORM元数据导出MySQL DDL和完整字段/约束字典。"""
import json
from pathlib import Path

from sqlalchemy import Integer
from sqlalchemy.dialects.mysql import dialect
from sqlalchemy.schema import CreateIndex, CreateTable

from app.extensions import db
from app import models

ROOT = Path(__file__).resolve().parents[1]
sql = ["-- Schema v001 generated from ORM metadata. Run only in an explicitly selected existing database.",
       "-- No DROP, CREATE DATABASE, account changes, or global settings."]
dictionary = []
for table in db.metadata.sorted_tables:
    sql.append(str(CreateTable(table).compile(dialect=dialect())).strip() + ";")
    for index in sorted(table.indexes, key=lambda item: item.name):
        sql.append(str(CreateIndex(index).compile(dialect=dialect())).strip() + ";")
    dictionary.append({"table": table.name,
                       "columns": [{"name": column.name, "type": str(column.type.compile(dialect=dialect())),
                                    "nullable": column.nullable, "primary_key": column.primary_key,
                                    "autoincrement": bool(column.primary_key and isinstance(column.type, Integer) and column.autoincrement is not False),
                                    "default": str(column.server_default.arg) if column.server_default is not None and hasattr(column.server_default, "arg") else None,
                                    "application_default": (getattr(column.default.arg, "__name__", str(column.default.arg)) if column.default is not None else None),
                                    "computed": str(column.computed.sqltext) if column.computed is not None else None,
                                    "foreign_keys": [foreign.target_fullname for foreign in column.foreign_keys]}
                                   for column in table.columns],
                       "constraints": [{"type": type(constraint).__name__, "name": constraint.name,
                                        "columns": [column.name for column in constraint.columns],
                                        "expression": str(constraint.sqltext) if hasattr(constraint, "sqltext") else None}
                                       for constraint in sorted(table.constraints, key=lambda item: (type(item).__name__, item.name or "", str(item)))],
                       "indexes": [{"name": index.name, "columns": [column.name for column in index.columns], "unique": index.unique} for index in table.indexes]})
sql.append("INSERT INTO schema_versions (version, applied_at) VALUES (1, UTC_TIMESTAMP(6));")
(ROOT / "database/schema_v001.sql").write_text("\n".join(line.rstrip() for line in "\n\n".join(sql).splitlines()) + "\n", encoding="utf-8")
(ROOT / "database/data-dictionary.json").write_text(json.dumps(dictionary, ensure_ascii=False, indent=2), encoding="utf-8")
markdown = ["# 数据字典 结构版本001", "", "自动从实际ORM元数据生成；业务含义、第三范式和约束分工见docs/lab03-database-design.md。", ""]
for table in dictionary:
    markdown += [f"## {table['table']}", "", "| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |", "| --- | --- | --- | --- | --- |"]
    for column in table["columns"]:
        default = "AUTO_INCREMENT" if column["autoincrement"] else column["default"] if column["default"] is not None else column["application_default"] if column["application_default"] is not None else "调用方赋值"
        if default == "":
            default = "空字符串"
        extra = "; ".join(column["foreign_keys"]) or column["computed"] or str(default)
        markdown.append(f"| {column['name']} | {column['type']} | {column['nullable']} | {column['primary_key']} | {extra} |")
    markdown += ["", "| 约束/索引类型 | 名称 | 字段或条件 |", "| --- | --- | --- |"]
    for constraint in table["constraints"]:
        markdown.append(f"| {constraint['type']} | {constraint['name'] or '数据库自动命名'} | {constraint['expression'] or ', '.join(constraint['columns'])} |")
    for index in table["indexes"]:
        markdown.append(f"| Index | {index['name']} | {', '.join(index['columns'])} |")
    markdown.append("")
(ROOT / "database/data-dictionary.md").write_text("\n".join(markdown), encoding="utf-8")
print(f"Exported {len(dictionary)} tables, complete MySQL DDL and data dictionary")
