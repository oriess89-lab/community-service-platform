import click
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db


def register_commands(app):
    @app.cli.command("schema-init")
    def schema_init():
        """初始化当前明确配置环境的结构版本，不删除或修改已有表。"""
        from app.persistence import checked_engine
        from app.schema import initialize_schema
        engine = checked_engine(app.config["APP_ENV"])
        try:
            click.echo(initialize_schema(engine, app.config["APP_ENV"]))
        finally:
            engine.dispose()

    @app.cli.command("seed-demo")
    @click.option("--base-date", required=True, type=click.DateTime(formats=["%Y-%m-%d"]))
    @click.option("--days", default=2, type=click.IntRange(1, 7))
    def seed_demo(base_date, days):
        """添加公开示例服务和时段，不创建默认密码账号。"""
        import json
        from app.persistence import checked_engine
        from app.seed import seed_catalog
        engine = checked_engine(app.config["APP_ENV"])
        try:
            click.echo(json.dumps(seed_catalog(engine, app.config["APP_ENV"], base_date.date(), days), ensure_ascii=False))
        finally:
            engine.dispose()

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--phone", prompt=True)
    @click.password_option()
    def create_admin(username, email, phone, password):
        """用户在本机隐藏输入密码创建管理员，密码不写日志或仓库。"""
        from app.persistence import checked_engine, session_factory
        from app.services.users import UserService
        engine = checked_engine(app.config["APP_ENV"])
        try:
            user_id = UserService(session_factory(engine)).create_admin(username, password, email, phone)
            click.echo(f"Administrator created: id={user_id}")
        finally:
            engine.dispose()

    @app.cli.command("db-check")
    def db_check():
        """只读检查当前环境数据库，不打印密码或完整连接串。"""
        if not app.config.get("SQLALCHEMY_DATABASE_URI"):
            raise click.ClickException("Database is not configured; run scripts/configure_local.py locally.")
        try:
            with db.engine.connect() as connection:
                row = connection.execute(text("SELECT DATABASE(), VERSION(), 1")).one()
        except SQLAlchemyError as error:
            raise click.ClickException(
                f"Database connection failed ({type(error).__name__}); check local configuration."
            ) from None
        click.echo(f"database={row[0]} server={row[1]} SELECT_1={row[2]}")
