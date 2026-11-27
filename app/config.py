"""环境配置。密码通过本地环境变量注入，不输出连接串。"""

import os
import secrets
from datetime import timedelta


def build_config():
    environment = os.getenv("APP_ENV", "development")
    secret = os.getenv("SECRET_KEY")
    if environment in {"production", "performance"} and not secret:
        raise ValueError("SECRET_KEY is required outside development/testing")
    idle_seconds = int(os.getenv("IDLE_TIMEOUT_SECONDS", "1800"))
    if idle_seconds <= 0:
        raise ValueError("IDLE_TIMEOUT_SECONDS must be positive")
    if environment not in {"testing"} and idle_seconds != 1800:
        raise ValueError("Only testing may shorten the 1800-second idle timeout")
    database_key = {"testing": "TEST_DATABASE_URL", "performance": "PERF_DATABASE_URL"}.get(
        environment, "DATABASE_URL"
    )
    return {
        "APP_ENV": environment,
        "SECRET_KEY": secret or secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": os.getenv(database_key) or None,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True, "isolation_level": "READ COMMITTED", "hide_parameters": True},
        "WTF_CSRF_ENABLED": True,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": environment == "production",
        "PERMANENT_SESSION_LIFETIME": timedelta(minutes=30),
        # Cookie lifetime is NOT the idle-timeout implementation; actual activity
        # tracking and tests are scheduled for construction lab 4.
        "IDLE_TIMEOUT_SECONDS": idle_seconds,
        "MAX_CONTENT_LENGTH": 1024 * 1024,
        "TESTING": environment == "testing",
    }
