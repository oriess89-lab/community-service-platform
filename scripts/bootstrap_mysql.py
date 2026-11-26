"""交互式创建三个新数据库及隔离账号。没有删除、清理或覆盖操作。"""

import getpass

import pymysql

TARGETS = (
    ("community_dev", "community_app", False),
    ("community_test", "community_test_runner", True),
    ("community_perf", "community_perf_runner", True),
)


def main():
    admin = input("MySQL administrative username [root]: ").strip() or "root"
    password = getpass.getpass("Administrative password (hidden, never saved): ")
    connection = pymysql.connect(
        host="127.0.0.1", port=3306, user=admin, password=password,
        charset="utf8mb4", connect_timeout=5, autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT VERSION()")
            print("Connected. MySQL server:", cursor.fetchone()[0])
            # 在任何写入前检查所有目标，遇到已有库/账号即停止，不覆盖。
            for database, account, _allow_drop in TARGETS:
                cursor.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s", (database,))
                if cursor.fetchone():
                    raise SystemExit(f"STOP: {database} already exists. No changes made; request a review.")
                cursor.execute("SELECT User FROM mysql.user WHERE User=%s", (account,))
                if cursor.fetchone():
                    raise SystemExit(f"STOP: account {account} already exists. No changes made; request a review.")
            passwords = {}
            for _database, account, _allow_drop in TARGETS:
                first = getpass.getpass(f"New password for {account} (16+ characters, hidden): ")
                second = getpass.getpass("Repeat password (hidden): ")
                if len(first) < 16 or first != second:
                    raise SystemExit("Password mismatch/too short. No changes made.")
                passwords[account] = first
            if input("Type CREATE COMMUNITY DATABASES to continue: ") != "CREATE COMMUNITY DATABASES":
                raise SystemExit("Cancelled. No changes made.")
            for database, account, allow_drop in TARGETS:
                cursor.execute(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
                cursor.execute("CREATE USER %s@%s IDENTIFIED BY %s", (account, "127.0.0.1", passwords[account]))
                permissions = "SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES"
                if allow_drop:
                    permissions += ", DROP"
                cursor.execute(f"GRANT {permissions} ON `{database}`.* TO %s@%s", (account, "127.0.0.1"))
                print(f"Created {database} and scoped account {account}@127.0.0.1")
            print("Done. Run scripts/configure_local.py to enter project passwords locally.")
    finally:
        connection.close()


if __name__ == "__main__":
    try:
        main()
    except pymysql.MySQLError as error:
        # 不输出驱动原始异常或 SQL，避免密码出现在错误日志中。
        code = error.args[0] if error.args and isinstance(error.args[0], int) else "unknown"
        raise SystemExit(f"MySQL operation failed (code {code}). DDL may be partial; do not delete anything. Request a review.") from None
