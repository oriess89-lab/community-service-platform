"""明确选择环境执行结构初始化，只输出库名与版本，不打印连接串。"""
import argparse
import json

from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError

from app.persistence import checked_engine, verify_identity
from app.schema import initialize_schema


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("environment", choices=["development", "testing", "performance"])
    args = parser.parse_args()
    engine = checked_engine(args.environment)
    try:
        outcome = initialize_schema(engine, args.environment)
        print(json.dumps({"environment": args.environment, **verify_identity(engine, args.environment),
                          "outcome": outcome, "tables": inspect(engine).get_table_names()}, ensure_ascii=False, indent=2))
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except SQLAlchemyError as error:
        raise SystemExit(f"Schema operation failed ({type(error).__name__}); no raw SQL/credentials printed. Review partial DDL before retry.") from None
