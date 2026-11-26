import pytest

from app import create_app
from app.config import build_config


def test_home_contains_six_planned_modules_and_local_assets(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('class="module-card h-100"') == 6
    assert "平台建设中" in html
    assert "https://" not in html
    assert client.get("/static/css/site.css").status_code == 200
    assert client.get("/static/vendor/bootstrap.min.css").status_code == 200


def test_health_is_not_a_fake_database_readiness_check(client):
    data = client.get("/health").get_json()
    assert data["status"] == "ok"
    assert data["scope"] == "application_liveness_only"
    assert data["database"] == "not_configured"


def test_unimplemented_business_routes_remain_unimplemented(client):
    assert client.get("/bookings").status_code == 404
    assert client.post("/bookings").status_code == 404


def test_csrf_is_enforced_on_a_real_post_endpoint(app):
    @app.post("/test-only-csrf")
    def test_only_endpoint():
        return "should require csrf"

    assert app.test_client().post("/test-only-csrf").status_code == 400


def test_db_check_does_not_claim_success_without_configuration(app):
    result = app.test_cli_runner().invoke(args=["db-check"])
    assert result.exit_code != 0
    assert "not configured" in result.output


def test_independent_app_factories_do_not_share_config(app):
    second = create_app({"TESTING": True, "SECRET_KEY": "another-test-only-key"})
    assert app.config["SECRET_KEY"] != second.config["SECRET_KEY"]
    assert app.config["WTF_CSRF_ENABLED"] is True


@pytest.mark.parametrize("environment,key,name", [
    ("development", "DATABASE_URL", "community_dev"),
    ("testing", "TEST_DATABASE_URL", "community_test"),
    ("performance", "PERF_DATABASE_URL", "community_perf"),
])
def test_environment_selects_separate_database(monkeypatch, environment, key, name):
    monkeypatch.setenv("APP_ENV", environment)
    monkeypatch.setenv("SECRET_KEY", "test-config-only")
    monkeypatch.setenv("IDLE_TIMEOUT_SECONDS", "1800")
    monkeypatch.setenv(key, f"mysql+pymysql://unused@127.0.0.1/{name}")
    assert build_config()["SQLALCHEMY_DATABASE_URI"].endswith(name)


def test_production_rejects_missing_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValueError, match="SECRET_KEY"):
        build_config()


def test_short_idle_timeout_is_testing_only(monkeypatch):
    monkeypatch.setenv("IDLE_TIMEOUT_SECONDS", "2")
    monkeypatch.setenv("APP_ENV", "development")
    with pytest.raises(ValueError, match="Only testing"):
        build_config()
    monkeypatch.setenv("APP_ENV", "testing")
    assert build_config()["IDLE_TIMEOUT_SECONDS"] == 2
