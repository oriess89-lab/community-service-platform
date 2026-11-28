from datetime import timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select

from app.domain.booking import RuleViolation, Status
from app.extensions import db
from app.models import Announcement, BookingRecord, BookingSlot, ServiceCategory, ServiceItem, User
from app.services.admin import AdminService
from app.services.booking import BookingService
from app.web.common import SHANGHAI, business_status, message, now_utc, sessions
from app.web.forms import ActionForm, AnnouncementForm, CategoryForm, ServiceForm, SlotForm
from app.web.security import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def failed(error):
    flash(message(error), "danger")
    return business_status(error)


@admin_bp.get("")
@admin_required
def index():
    metrics = {"用户": db.session.scalar(select(func.count()).select_from(User)), "开放服务": db.session.scalar(select(func.count()).select_from(ServiceItem).where(ServiceItem.active.is_(True))),
               "待处理预约": db.session.scalar(select(func.count()).select_from(BookingRecord).where(BookingRecord.status == "pending")),
               "已完成预约": db.session.scalar(select(func.count()).select_from(BookingRecord).where(BookingRecord.status == "completed"))}
    latest = db.session.scalars(select(BookingRecord).order_by(BookingRecord.created_at.desc()).limit(6)).all()
    return render_template("admin/index.html", metrics=metrics, records=latest)


@admin_bp.get("/users")
@admin_required
def users():
    return render_template("admin/users.html", users=db.session.scalars(select(User).order_by(User.id)).all())


@admin_bp.post("/users/<int:user_id>/active")
@admin_required
def user_active(user_id):
    if not ActionForm().validate_on_submit() or request.form.get("active") not in {"0", "1"}:
        abort(400)
    try:
        AdminService(sessions()).set_user_active(current_user.id, user_id, request.form["active"] == "1")
        flash("用户状态已更新。", "success")
    except RuleViolation as error:
        if error.code == "USER_NOT_FOUND":
            abort(404)
        failed(error)
    return redirect(url_for("admin.users"))


@admin_bp.get("/services")
@admin_required
def services():
    return render_template("admin/services.html", services=db.session.scalars(select(ServiceItem).order_by(ServiceItem.id)).all(),
                           categories=db.session.scalars(select(ServiceCategory).order_by(ServiceCategory.id)).all())


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def category_edit(category_id=None):
    row = db.session.get(ServiceCategory, category_id) if category_id else None
    if category_id and not row:
        abort(404)
    form, status = CategoryForm(obj=row), 200
    if form.validate_on_submit():
        try:
            AdminService(sessions()).save_category(current_user.id, form.name.data, category_id)
            flash("服务分类已保存。", "success")
            return redirect(url_for("admin.services"))
        except RuleViolation as error:
            status = failed(error)
    elif request.method == "POST":
        status = 400
    return render_template("admin/edit.html", title="编辑分类" if row else "新增分类", form=form, back=url_for("admin.services")), status


@admin_bp.route("/services/new", methods=["GET", "POST"])
@admin_bp.route("/services/<int:service_id>/edit", methods=["GET", "POST"])
@admin_required
def service_edit(service_id=None):
    row = db.session.get(ServiceItem, service_id) if service_id else None
    if service_id and not row:
        abort(404)
    form, status = ServiceForm(obj=row), 200
    form.category_id.choices = [(item.id, item.name) for item in db.session.scalars(select(ServiceCategory).order_by(ServiceCategory.id))]
    if form.validate_on_submit():
        try:
            AdminService(sessions()).save_service(current_user.id, form.category_id.data, form.name.data, form.description.data or "", form.active.data, service_id)
            flash("服务信息已保存。历史预约保持不变。", "success")
            return redirect(url_for("admin.services"))
        except RuleViolation as error:
            status = failed(error)
    elif request.method == "POST":
        status = 400
    return render_template("admin/edit.html", title="编辑服务" if row else "新增服务", form=form, back=url_for("admin.services")), status


@admin_bp.get("/slots")
@admin_required
def slots():
    order = request.args.get("sort", "asc")
    if order not in {"asc", "desc"}:
        abort(400)
    keys = (BookingSlot.starts_at.asc(), BookingSlot.id.asc()) if order == "asc" else (BookingSlot.starts_at.desc(), BookingSlot.id.desc())
    rows = db.session.scalars(select(BookingSlot).order_by(*keys)).all()
    occupied = dict(db.session.execute(select(BookingRecord.slot_id, func.count()).where(BookingRecord.active_user_id.is_not(None)).group_by(BookingRecord.slot_id)).all())
    return render_template("admin/slots.html", slots=rows, occupied=occupied, selected_sort=order)


@admin_bp.route("/slots/new", methods=["GET", "POST"])
@admin_bp.route("/slots/<int:slot_id>/edit", methods=["GET", "POST"])
@admin_required
def slot_edit(slot_id=None):
    row = db.session.get(BookingSlot, slot_id) if slot_id else None
    if slot_id and not row:
        abort(404)
    form, status = SlotForm(obj=row), 200
    form.service_id.choices = [(item.id, item.name + ("（已下架）" if not item.active else "")) for item in db.session.scalars(select(ServiceItem).order_by(ServiceItem.id))]
    history = bool(row and db.session.scalar(select(func.count()).select_from(BookingRecord).where(BookingRecord.slot_id == row.id)))
    if request.method == "GET" and row:
        form.starts_at.data = row.starts_at.replace(tzinfo=timezone.utc).astimezone(SHANGHAI).replace(tzinfo=None)
        form.ends_at.data = row.ends_at.replace(tzinfo=timezone.utc).astimezone(SHANGHAI).replace(tzinfo=None)
    if form.validate_on_submit():
        try:
            start, end = form.starts_at.data.replace(tzinfo=SHANGHAI), form.ends_at.data.replace(tzinfo=SHANGHAI)
            if history:
                old_start, old_end = row.starts_at.replace(tzinfo=timezone.utc).astimezone(SHANGHAI), row.ends_at.replace(tzinfo=timezone.utc).astimezone(SHANGHAI)
                if form.service_id.data != row.service_id or start != old_start.replace(second=0, microsecond=0) or end != old_end.replace(second=0, microsecond=0):
                    raise RuleViolation("SLOT_HAS_HISTORY")
                start, end = old_start, old_end
            AdminService(sessions()).save_slot(current_user.id, form.service_id.data, start, end, form.capacity.data, form.active.data, slot_id)
            flash("时段已保存，容量及历史记录校验通过。", "success")
            return redirect(url_for("admin.slots"))
        except RuleViolation as error:
            status = failed(error)
    elif request.method == "POST":
        status = 400
    return render_template("admin/edit.html", title="编辑预约时段" if row else "新增预约时段", form=form, back=url_for("admin.slots"), history=history), status


@admin_bp.get("/bookings")
@admin_required
def bookings():
    query = select(BookingRecord)
    state = request.args.get("status", "")
    if state in {value.value for value in Status}:
        query = query.where(BookingRecord.status == state)
    return render_template("admin/bookings.html", records=db.session.scalars(query.order_by(BookingRecord.created_at.desc())).all(), selected_status=state, now=now_utc().replace(tzinfo=None))


@admin_bp.post("/bookings/<int:booking_id>/status")
@admin_required
def booking_status(booking_id):
    if not ActionForm().validate_on_submit():
        abort(400)
    try:
        target = Status(request.form.get("target"))
    except ValueError:
        abort(400)
    try:
        BookingService(sessions()).transition(current_user.id, booking_id, target, now_utc())
        flash("预约状态已更新。" + ("站内评价邀请已同时生成。" if target == Status.COMPLETED else ""), "success")
    except RuleViolation as error:
        if error.code == "BOOKING_NOT_FOUND":
            abort(404)
        failed(error)
    return redirect(url_for("admin.bookings"))


@admin_bp.get("/announcements")
@admin_required
def announcements():
    return render_template("admin/announcements.html", announcements=db.session.scalars(select(Announcement).order_by(Announcement.created_at.desc())).all())


@admin_bp.route("/announcements/new", methods=["GET", "POST"])
@admin_bp.route("/announcements/<int:announcement_id>/edit", methods=["GET", "POST"])
@admin_required
def announcement_edit(announcement_id=None):
    row = db.session.get(Announcement, announcement_id) if announcement_id else None
    if announcement_id and not row:
        abort(404)
    form, status = AnnouncementForm(obj=row), 200
    if form.validate_on_submit():
        try:
            AdminService(sessions()).save_announcement(current_user.id, form.title.data, form.content.data, form.published.data, announcement_id)
            flash("公告已保存。", "success")
            return redirect(url_for("admin.announcements"))
        except RuleViolation as error:
            status = failed(error)
    elif request.method == "POST":
        status = 400
    return render_template("admin/edit.html", title="编辑公告" if row else "新增公告", form=form, back=url_for("admin.announcements")), status
