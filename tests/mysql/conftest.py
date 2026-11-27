"""真实MySQL测试：显式启用、固定专用库、每例前后只DELETE测试数据。"""
import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import BookingSlot, ServiceCategory, ServiceItem, User
from app.persistence import checked_engine, session_factory
from app.schema import initialize_schema
from scripts.database_guard import validate_cleanup_target

NOW = datetime(2026, 11, 27, 8, tzinfo=timezone.utc)
FIXTURE_HASH = generate_password_hash("Fixture123")


@pytest.fixture(scope="session")
def mysql_engine():
    if os.getenv("COMMUNITY_MYSQL_TESTS") != "1":
        pytest.skip("Real MySQL tests require COMMUNITY_MYSQL_TESTS=1; never substitute SQLite")
    engine = checked_engine("testing")
    validate_cleanup_target(engine.url, "testing", "community_test")
    initialize_schema(engine, "testing")
    yield engine
    engine.dispose()


def clean_test_only(engine):
    validate_cleanup_target(engine.url, "testing", "community_test")
    with engine.begin() as connection:
        database, identity = connection.execute(text("SELECT DATABASE(),CURRENT_USER()")).one()
        if database != "community_test" or identity != "community_test_runner@127.0.0.1":
            raise ValueError("Cleanup refused: actual database identity mismatch")
        for table in reversed(db.metadata.sorted_tables):
            if table.name != "schema_versions":
                connection.execute(table.delete())


@pytest.fixture
def sessions(mysql_engine):
    clean_test_only(mysql_engine)
    factory = session_factory(mysql_engine)
    yield factory
    clean_test_only(mysql_engine)


@pytest.fixture
def seeded(sessions):
    with sessions.begin() as session:
        users = [User(username=f"fixture_{i}", email=f"fixture{i}@example.com", phone=f"1390000{i:04d}",
                      password_hash=FIXTURE_HASH, role="admin" if i == 0 else "user") for i in range(5)]
        session.add_all(users)
        category = ServiceCategory(name="测试类别")
        session.add(category)
        session.flush()
        service = ServiceItem(category_id=category.id, name="测试服务", description="可复现测试输入")
        session.add(service)
        session.flush()
        slot = BookingSlot(service_id=service.id, starts_at=(NOW + timedelta(hours=1)).replace(tzinfo=None),
                           ends_at=(NOW + timedelta(hours=2)).replace(tzinfo=None), capacity=2)
        session.add(slot)
        session.flush()
        return {"users": [user.id for user in users[1:]], "admin": users[0].id, "service": service.id,
                "slot": slot.id, "start": NOW + timedelta(hours=1), "now": NOW}
