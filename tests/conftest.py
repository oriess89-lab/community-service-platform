import pytest

from app import create_app


@pytest.fixture
def app(monkeypatch):
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL", "SECRET_KEY", "IDLE_TIMEOUT_SECONDS"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("APP_ENV", "testing")
    return create_app({"TESTING": True, "SECRET_KEY": "test-only-not-a-real-secret"})


@pytest.fixture
def client(app):
    return app.test_client()
