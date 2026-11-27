from flask import Blueprint, abort, render_template, request
from sqlalchemy import func, select

from app.extensions import db
from app.models import BookingRecord, BookingSlot, ServiceCategory, ServiceItem
from app.web.common import now_utc
from app.web.forms import SearchForm

catalog_bp = Blueprint("catalog", __name__, url_prefix="/services")


@catalog_bp.get("")
def listing():
    form = SearchForm(request.args, meta={"csrf": False})
    valid = form.validate()
    query = select(ServiceItem).where(ServiceItem.active.is_(True))
    category_id = request.args.get("category", type=int)
    if category_id:
        query = query.where(ServiceItem.category_id == category_id)
    if valid and form.q.data:
        query = query.where(ServiceItem.name.contains(form.q.data, autoescape=True) | ServiceItem.description.contains(form.q.data, autoescape=True))
    rows = db.session.scalars(query.order_by(ServiceItem.id)).all() if valid else []
    categories = db.session.scalars(select(ServiceCategory).order_by(ServiceCategory.id)).all()
    return render_template("catalog/list.html", form=form, services=rows, categories=categories, selected_category=category_id), 200 if valid else 400


@catalog_bp.get("/<int:service_id>")
def detail(service_id):
    service = db.session.get(ServiceItem, service_id)
    if not service or not service.active:
        abort(404)
    slots = db.session.scalars(select(BookingSlot).where(BookingSlot.service_id == service_id).order_by(BookingSlot.starts_at)).all()
    occupied = dict(db.session.execute(select(BookingRecord.slot_id, func.count()).where(BookingRecord.slot_id.in_([slot.id for slot in slots]), BookingRecord.active_user_id.is_not(None)).group_by(BookingRecord.slot_id)).all()) if slots else {}
    return render_template("catalog/detail.html", service=service, slots=slots, occupied=occupied, now=now_utc().replace(tzinfo=None))
