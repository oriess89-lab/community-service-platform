import click
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db


def register_commands(app):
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
