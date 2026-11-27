from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id):
    from flask import current_app
    if not current_app.config.get("SQLALCHEMY_DATABASE_URI"):
        return None
    try:
        identity = int(user_id)
    except (TypeError, ValueError):
        return None
    from app.models import User
    user = db.session.get(User, identity)
    return user if user and user.active else None
