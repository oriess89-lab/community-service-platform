import pytest
from sqlalchemy import text

from app import create_app
from app.extensions import db
from app.models import User
from app.persistence import checked_engine, verify_identity

pytestmark = pytest.mark.mysql


def test_test_configuration_and_cli_do_not_select_development(sessions, mysql_engine):
    app = create_app({"APP_ENV": "testing", "TESTING": True, "SECRET_KEY": "cli-test-only-key",
                      "SQLALCHEMY_DATABASE_URI": mysql_engine.url})
    with app.app_context():
        assert db.session.scalar(text("SELECT DATABASE()")) == "community_test"
        assert db.session.scalar(text("SELECT CURRENT_USER()")) == "community_test_runner@127.0.0.1"
    runner = app.test_cli_runner()
    check = runner.invoke(args=["db-check"])
    assert check.exit_code == 0 and "database=community_test" in check.output
    schema = runner.invoke(args=["schema-init"])
    assert schema.exit_code == 0 and "already_current" in schema.output
    seed = runner.invoke(args=["seed-demo", "--base-date", "2026-11-28", "--days", "1"])
    assert seed.exit_code == 0
    admin = runner.invoke(args=["create-admin", "--username", "cli_admin", "--email", "cli@example.com", "--phone", "13800138000"],
                          input="Test12345\nTest12345\n")
    assert admin.exit_code == 0 and "Administrator created" in admin.output
    with sessions.begin() as session:
        assert session.scalar(db.select(User).where(User.username == "cli_admin")).role == "admin"
    with app.app_context():
        db.engine.dispose()


def test_environment_and_connected_identity_guards(mysql_engine):
    with pytest.raises(ValueError):
        checked_engine("unknown", {})
    with pytest.raises(ValueError):
        checked_engine("testing", {"TEST_DATABASE_URL": "mysql+pymysql://community_app:unused@127.0.0.1:3306/community_dev"})
    with pytest.raises(ValueError):
        verify_identity(mysql_engine, "development")
