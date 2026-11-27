import secrets
import threading
import time
from functools import wraps
from urllib.parse import unquote, urlsplit

from flask import abort, current_app, flash, jsonify, redirect, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user


class IdleSessions:
    """本地单进程服务的会话活动表；重启即要求重新登录，非Cookie有效期替代。"""
    def __init__(self):
        self._items = {}
        self._lock = threading.Lock()

    def start(self, user_id, now):
        identity = secrets.token_urlsafe(32)
        with self._lock:
            self._items[identity] = (user_id, now)
        return identity

    def touch(self, identity, user_id, now, timeout):
        with self._lock:
            value = self._items.get(identity)
            if not value or value[0] != user_id or now - value[1] >= timeout:
                self._items.pop(identity, None)
                return False
            self._items[identity] = (user_id, now)
            return True

    def remove(self, identity):
        with self._lock:
            self._items.pop(identity, None)


def json_request():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.accept_mimetypes.best == "application/json"


def safe_next(value):
    if not isinstance(value, str):
        return None
    decoded = unquote(value)
    try:
        parsed = urlsplit(decoded)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded or any(ord(char) < 32 for char in decoded):
        return None
    return value


def clock():
    return current_app.config.get("IDLE_CLOCK", time.monotonic)() if current_app.testing else time.monotonic()


def sign_in(user):
    current_app.extensions["idle_sessions"].remove(session.get("_sid"))
    session.clear()
    login_user(user, remember=False, fresh=True)
    session["_sid"] = current_app.extensions["idle_sessions"].start(user.id, clock())


def sign_out():
    current_app.extensions["idle_sessions"].remove(session.get("_sid"))
    logout_user()
    session.clear()


def admin_required(function):
    @wraps(function)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return function(*args, **kwargs)
    return wrapped


def install_security(app):
    if not app.testing and app.config["IDLE_TIMEOUT_SECONDS"] != 1800:
        raise ValueError("Non-testing idle timeout must remain 1800 seconds")
    app.extensions["idle_sessions"] = IdleSessions()

    @app.before_request
    def activity_guard():
        if request.endpoint == "static":
            return
        if current_user.is_authenticated:
            if not app.extensions["idle_sessions"].touch(session.get("_sid"), current_user.id, clock(), app.config["IDLE_TIMEOUT_SECONDS"]):
                sign_out()
                flash("长时间未操作，登录已失效，请重新登录。", "warning")
        elif session.get("_user_id"):
            sign_out()
            flash("账号状态已变更，请重新登录。", "warning")

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    from app.extensions import login_manager
    login_manager.login_view = "auth.login"
    login_manager.login_message = "请先登录，再继续操作。"
    login_manager.login_message_category = "warning"

    @login_manager.unauthorized_handler
    def unauthorized():
        destination = url_for("auth.login", next=request.full_path.rstrip("?"))
        if json_request():
            return jsonify(ok=False, message="请先登录，再继续操作。", redirect=destination), 401
        flash("请先登录，再继续操作。", "warning")
        return redirect(destination)
