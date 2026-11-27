import re
import uuid

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.domain.booking import Contact, RuleViolation, Status
from app.extensions import db
from app.models import BookingRecord, BookingSlot, ServiceItem
from app.services.booking import BookingService
from app.web.common import business_status, message, now_utc, sessions
from app.web.forms import ActionForm, BookingForm
from app.web.security import json_request

booking_bp = Blueprint("booking", __name__, url_prefix="/bookings")


@booking_bp.get("")
@login_required
def listing():
    rows = db.session.scalars(select(BookingRecord).where(BookingRecord.user_id == current_user.id).order_by(BookingRecord.created_at.desc())).all()
    return render_template("booking/list.html", records=rows, now=now_utc().replace(tzinfo=None))


@booking_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form, status = BookingForm(), 200
    if request.method == "GET":
        service_id, slot_id = request.args.get("service_id", type=int), request.args.get("slot_id", type=int)
        if not service_id or not slot_id:
            abort(400)
        form.service_id.data, form.slot_id.data = str(service_id), str(slot_id)
        form.request_key.data = uuid.uuid4().hex
        form.name.data, form.phone.data = current_user.username, current_user.phone
    service_id = int(form.service_id.data) if (form.service_id.data or "").isdigit() else None
    slot_id = int(form.slot_id.data) if (form.slot_id.data or "").isdigit() else None
    service, slot = db.session.get(ServiceItem, service_id) if service_id else None, db.session.get(BookingSlot, slot_id) if slot_id else None
    if request.method == "GET":
        if not service or not service.active or not slot or not slot.active:
            abort(404)
        if slot.service_id != service.id:
            abort(400)
    if form.validate_on_submit():
        try:
            result = BookingService(sessions()).create(current_user.id, service_id, slot_id, Contact(form.name.data, form.phone.data, form.notes.data or ""), form.request_key.data, now_utc())
            flash("预约已提交，请在我的预约中查看进度。" if not result.replayed else "已找到这次提交的预约结果，没有重复预约。", "success")
            destination = url_for("booking.detail", booking_id=result.booking_id)
            if json_request():
                return jsonify(ok=True, booking_id=result.booking_id, replayed=result.replayed, redirect=destination)
            return redirect(destination)
        except RuleViolation as error:
            status = business_status(error)
            if json_request():
                return jsonify(ok=False, message=message(error), code=error.code), status
            flash(message(error), "danger")
    elif request.method == "POST":
        status = 400
        if json_request():
            return jsonify(ok=False, message="请检查表单中的错误提示。", errors=form.errors), 400
    return render_template("booking/form.html", form=form, service=service, slot=slot), status


@booking_bp.get("/result")
@login_required
def lookup():
    key = request.args.get("request_key", "")
    if re.fullmatch(r"[A-Za-z0-9_-]{8,64}", key) is None:
        abort(400)
    row = db.session.scalar(select(BookingRecord).where(BookingRecord.user_id == current_user.id, BookingRecord.request_key == key))
    return jsonify(found=bool(row), booking_id=row.id if row else None, status=row.status if row else None,
                   url=url_for("booking.detail", booking_id=row.id) if row else None)


@booking_bp.get("/<int:booking_id>")
@login_required
def detail(booking_id):
    try:
        BookingService(sessions()).get(current_user.id, booking_id)
    except RuleViolation as error:
        abort(business_status(error))
    record = db.session.get(BookingRecord, booking_id)
    return render_template("booking/detail.html", record=record, action_form=ActionForm(), now=now_utc().replace(tzinfo=None))


@booking_bp.post("/<int:booking_id>/cancel")
@login_required
def cancel(booking_id):
    if not ActionForm().validate_on_submit():
        abort(400)
    try:
        BookingService(sessions()).transition(current_user.id, booking_id, Status.CANCELLED, now_utc())
        flash("预约已取消，名额已释放。", "success")
    except RuleViolation as error:
        if error.code in {"FORBIDDEN", "BOOKING_NOT_FOUND"}:
            abort(business_status(error))
        flash(message(error), "danger")
    return redirect(url_for("booking.detail", booking_id=booking_id))
