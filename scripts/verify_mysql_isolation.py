"""只读验证现有三库三账号；不建库、不改密码、不读取业务内容。"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pymysql
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    ("development", "DATABASE_URL", "community_dev", "community_app"),
    ("testing", "TEST_DATABASE_URL", "community_test", "community_test_runner"),
    ("performance", "PERF_DATABASE_URL", "community_perf", "community_perf_runner"),
)


def main():
    settings = dotenv_values(ROOT / ".env")
    report = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "mode": "read_only", "databases": []}
    for environment, key, database, account in TARGETS:
        result = {"environment": environment, "expected_database": database, "expected_account": account, "cross_database": []}
        connection = None
        try:
            url = make_url(settings[key])
            if (url.drivername, url.host, url.port, url.database, url.username) != (
                    "mysql+pymysql", "127.0.0.1", 3306, database, account):
                raise ValueError("Unexpected configuration target")
            connection = pymysql.connect(host=url.host, port=url.port, user=url.username, password=url.password,
                                         database=url.database, charset="utf8mb4", connect_timeout=5)
            with connection.cursor() as cursor:
                cursor.execute("SELECT DATABASE(), CURRENT_USER(), VERSION(), @@character_set_database, @@collation_database")
                actual_database, identity, version, charset, collation = cursor.fetchone()
                result.update(actual_database=actual_database, identity=identity, version=version, charset=charset, collation=collation)
                cursor.execute("SHOW GRANTS FOR CURRENT_USER")
                grants = [row[0] for row in cursor.fetchall()]
                result["grants"] = grants
                allowed = set()
                violations = []
                for grant in grants:
                    match = re.match(r"GRANT (.*?) ON (.*?) TO ", grant)
                    if not match or "WITH GRANT OPTION" in grant:
                        violations.append("unrecognized grant or grant option")
                        continue
                    permissions, scope = match.groups()
                    if permissions == "USAGE" and scope == "*.*":
                        continue
                    if scope != f"`{database}`.*":
                        violations.append("permission outside expected database")
                    allowed.update(item.strip() for item in permissions.split(","))
                required = {"SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "INDEX", "REFERENCES"}
                if environment != "development":
                    required.add("DROP")
                result["permission_set_matches"] = allowed == required and not violations
                result["grant_violations"] = violations
                cursor.execute("SELECT 1")
                result["select_1"] = cursor.fetchone()[0]
            for _env, _key, other, _account in TARGETS:
                if other == database:
                    continue
                try:
                    connection.select_db(other)
                    result["cross_database"].append({"database": other, "denied": False})
                    connection.select_db(database)
                except pymysql.MySQLError as error:
                    code = error.args[0]
                    result["cross_database"].append({"database": other, "denied": code == 1044, "mysql_error_code": code})
            result["status"] = "passed" if (
                actual_database == database and identity == f"{account}@127.0.0.1" and charset == "utf8mb4"
                and result["permission_set_matches"] and all(item["denied"] for item in result["cross_database"])
            ) else "failed"
        except Exception as error:
            result.update(status="failed", error_type=type(error).__name__)
            if isinstance(error, pymysql.MySQLError) and error.args and isinstance(error.args[0], int):
                result["mysql_error_code"] = error.args[0]
        finally:
            if connection:
                connection.close()
            report["databases"].append(result)
    target = ROOT / "evidence/environment/mysql-isolation.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if all(item["status"] == "passed" for item in report["databases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
