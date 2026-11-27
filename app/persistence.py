"""显式环境数据库选择及连接身份防护。不会创建数据库或扩大授权。"""
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

TARGETS = {
    "development": ("DATABASE_URL", "community_dev", "community_app"),
    "testing": ("TEST_DATABASE_URL", "community_test", "community_test_runner"),
    "performance": ("PERF_DATABASE_URL", "community_perf", "community_perf_runner"),
}


def checked_engine(environment, settings=None):
    if environment not in TARGETS:
        raise ValueError("Unknown database environment")
    key, database, account = TARGETS[environment]
    if settings is None:
        settings = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    url = make_url(settings.get(key) or "")
    if (url.drivername, url.host, url.port, url.database, url.username) != (
            "mysql+pymysql", "127.0.0.1", 3306, database, account):
        raise ValueError("Database configuration target mismatch")
    engine = create_engine(url, isolation_level="READ COMMITTED", pool_pre_ping=True,
                           pool_size=8, max_overflow=8, hide_parameters=True, echo=False)
    verify_identity(engine, environment)
    return engine


def verify_identity(bind, environment):
    _key, database, account = TARGETS[environment]
    with bind.connect() as connection:
        current, identity, isolation = connection.execute(text("SELECT DATABASE(), CURRENT_USER(), @@transaction_isolation")).one()
    if current != database or identity != f"{account}@127.0.0.1" or isolation != "READ-COMMITTED":
        raise ValueError("Connected database/account/isolation mismatch")
    return {"database": current, "account": identity, "isolation": isolation}


def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)
