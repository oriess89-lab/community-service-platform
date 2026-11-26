"""由用户在本机终端输入项目密码，生成被 Git 忽略的 .env。"""

import getpass
import secrets
from pathlib import Path

from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / ".env"
    if target.exists():
        raise SystemExit(".env already exists; refusing to overwrite. Edit it locally instead.")
    urls = {}
    for key, account, database in (
        ("DATABASE_URL", "community_app", "community_dev"),
        ("TEST_DATABASE_URL", "community_test_runner", "community_test"),
        ("PERF_DATABASE_URL", "community_perf_runner", "community_perf"),
    ):
        password = getpass.getpass(f"Password for {account} (hidden): ")
        if not password:
            raise SystemExit("Empty password is not accepted; no file written.")
        urls[key] = URL.create(
            "mysql+pymysql", username=account, password=password,
            host="127.0.0.1", port=3306, database=database,
            query={"charset": "utf8mb4"},
        ).render_as_string(hide_password=False)
    lines = ["APP_ENV=development", f"SECRET_KEY={secrets.token_hex(32)}", "IDLE_TIMEOUT_SECONDS=1800"]
    lines.extend(f"{key}='{value}'" for key, value in urls.items())
    # URL percent-encoding protects quotes/newlines inside passwords in dotenv.
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
    print("Local .env created. Credentials were not printed. Never share or commit this file.")


if __name__ == "__main__":
    main()
