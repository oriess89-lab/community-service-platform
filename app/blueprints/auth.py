from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.domain.booking import RuleViolation
from app.extensions import db
from app.models import User
from app.services.users import UserService
from app.web.common import form_failure, sessions
from app.web.forms import ActionForm, LoginForm, ProfileForm, RegisterForm
from app.web.security import safe_next, sign_in, sign_out

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    form, status = RegisterForm(), 200
    if form.validate_on_submit():
        try:
            UserService(sessions()).register(form.username.data, form.password.data, form.email.data, form.phone.data)
            flash("注册成功，请使用新账号登录。", "success")
            return redirect(url_for("auth.login"))
        except RuleViolation as error:
            status = form_failure(form, error)
    elif request.method == "POST":
        status = 400
    return render_template("auth/register.html", form=form), status


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.index") if current_user.role == "admin" else url_for("main.index"))
    form, status = LoginForm(), 200
    if form.validate_on_submit():
        identity = UserService(sessions()).authenticate(form.username.data, form.password.data)
        if identity:
            sign_in(db.session.get(User, identity))
            flash("登录成功，欢迎回来。", "success")
            destination = safe_next(request.args.get("next"))
            return redirect(destination or (url_for("admin.index") if current_user.role == "admin" else url_for("main.index")))
        flash("用户名或密码不正确，或账号已停用。", "danger")
        status = 400
    elif request.method == "POST":
        status = 400
    return render_template("auth/login.html", form=form), status


@auth_bp.post("/logout")
@login_required
def logout():
    form = ActionForm()
    if not form.validate_on_submit():
        from flask import abort
        abort(400)
    sign_out()
    flash("已安全退出登录。", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    status = 200
    if form.validate_on_submit():
        try:
            UserService(sessions()).update_profile(current_user.id, current_user.id, form.email.data, form.phone.data)
            flash("个人资料已更新。", "success")
            return redirect(url_for("auth.profile"))
        except RuleViolation as error:
            status = form_failure(form, error)
    elif request.method == "POST":
        status = 400
    return render_template("auth/profile.html", form=form), status
