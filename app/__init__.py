"""应用工厂：阶段一只装配基础设施，不创建业务表或数据。"""

from flask import Flask

from app.blueprints import register_blueprints
from app.config import build_config
from app.extensions import csrf, db, login_manager


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(build_config())
    if test_config:
        app.config.update(test_config)

    csrf.init_app(app)
    login_manager.init_app(app)
    # 未配置数据库时仍能审查基础工程；这里不使用 SQLite 冒充 MySQL。
    if app.config.get("SQLALCHEMY_DATABASE_URI"):
        db.init_app(app)
    register_blueprints(app)

    from app.cli import register_commands
    register_commands(app)
    return app
