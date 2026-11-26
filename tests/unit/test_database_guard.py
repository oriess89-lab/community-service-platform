import pytest

from scripts.database_guard import validate_cleanup_target


@pytest.mark.parametrize("environment,database,user", [
    ("testing", "community_test", "community_test_runner"),
    ("performance", "community_perf", "community_perf_runner"),
])
def test_only_exact_isolated_target_is_allowed(environment, database, user):
    url = f"mysql+pymysql://{user}:unused@127.0.0.1:3306/{database}"
    assert validate_cleanup_target(url, environment, database) == database


@pytest.mark.parametrize("url,environment,confirmation", [
    ("mysql+pymysql://community_app@127.0.0.1:3306/community_dev", "development", "community_dev"),
    ("mysql+pymysql://community_app@127.0.0.1:3306/community_dev", "testing", "community_test"),
    ("mysql+pymysql://root@127.0.0.1:3306/community_test", "testing", "community_test"),
    ("mysql+pymysql://community_test_runner@remote:3306/community_test", "testing", "community_test"),
    ("mysql+pymysql://community_test_runner@127.0.0.1:3306/community_test", "testing", "community_dev"),
    ("mysql+pymysql://community_test_runner@127.0.0.1:3307/community_test", "testing", "community_test"),
    ("sqlite:///community_test", "testing", "community_test"),
])
def test_development_root_remote_and_mismatched_targets_are_rejected(url, environment, confirmation):
    with pytest.raises(ValueError):
        validate_cleanup_target(url, environment, confirmation)
