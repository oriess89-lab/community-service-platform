"""结构版本001：只对新空库执行create_all，无DROP、隐式ALTER或全局设置。"""
from sqlalchemy import inspect, select

from app.extensions import db
from app.models import SchemaVersion
from app.persistence import session_factory, verify_identity

SCHEMA_VERSION = 1


def initialize_schema(engine, environment):
    verify_identity(engine, environment)
    existing = set(inspect(engine).get_table_names())
    expected = set(db.metadata.tables)
    if existing:
        if existing != expected:
            raise ValueError("Existing/partial schema requires review; no tables changed")
        with session_factory(engine).begin() as session:
            if session.scalars(select(SchemaVersion.version)).all() != [SCHEMA_VERSION]:
                raise ValueError("Unknown schema version; no tables changed")
        return "already_current"
    db.metadata.create_all(engine)
    with session_factory(engine).begin() as session:
        session.add(SchemaVersion(version=SCHEMA_VERSION))
    return "initialized_v001"
