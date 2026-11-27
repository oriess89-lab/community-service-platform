"""应用工厂只装配；表结构由明确的schema命令初始化，不在启动时写数据库。"""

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
        from app import models  # 注册映射，不执行DDL或数据写入
        db.init_app(app)
    register_blueprints(app)
    if app.config.get("SQLALCHEMY_DATABASE_URI"):
        from app.web.common import install_web
        from app.web.security import install_security
        install_security(app)
        install_web(app)

    from app.cli import register_commands
    register_commands(app)
    return app
