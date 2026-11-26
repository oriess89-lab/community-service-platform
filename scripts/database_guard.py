"""后续测试清理命令必须调用的前置防护。阶段一不提供删除命令。"""

from sqlalchemy.engine import make_url

EXPECTED = {
    "testing": ("community_test", "community_test_runner"),
    "performance": ("community_perf", "community_perf_runner"),
}


def validate_cleanup_target(database_url, environment, confirmed_database):
    if environment not in EXPECTED:
        raise ValueError("Cleanup is permitted only in testing/performance environments")
    url = make_url(database_url)
    expected_database, expected_user = EXPECTED[environment]
    if (url.drivername != "mysql+pymysql" or url.host != "127.0.0.1"
            or url.port != 3306 or url.database != expected_database
            or url.username != expected_user or confirmed_database != expected_database):
        raise ValueError("Cleanup target/environment/account/confirmation mismatch")
    return expected_database
