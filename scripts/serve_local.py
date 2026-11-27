"""现有本地配置的单进程Waitress启动器；不初始化、不清理数据库。"""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from waitress import serve

from app import create_app
from app.persistence import checked_engine, verify_identity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=5000, type=int)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env", override=False)
    environment = os.getenv("APP_ENV", "development")
    if environment not in {"development", "testing"}:
        raise SystemExit("This local launcher supports development/testing only")
    engine = checked_engine(environment)
    try:
        identity = verify_identity(engine, environment)
    finally:
        engine.dispose()
    app = create_app()
    print(f"environment={environment} database={identity['database']} account={identity['account']}", flush=True)
    print(f"Open http://127.0.0.1:{args.port}/ (Ctrl+C to stop; one process, six threads)", flush=True)
    serve(app, host="127.0.0.1", port=args.port, threads=6)


if __name__ == "__main__":
    main()
