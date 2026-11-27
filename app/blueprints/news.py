from flask import Blueprint, abort, render_template, request
from sqlalchemy import select

from app.extensions import db
from app.models import Announcement
from app.web.forms import SearchForm

news_bp = Blueprint("news", __name__, url_prefix="/announcements")


@news_bp.get("")
def listing():
    form = SearchForm(request.args, meta={"csrf": False})
    valid = form.validate()
    query = select(Announcement).where(Announcement.published.is_(True))
    if valid and form.q.data:
        query = query.where(Announcement.title.contains(form.q.data, autoescape=True) | Announcement.content.contains(form.q.data, autoescape=True))
    rows = db.session.scalars(query.order_by(Announcement.created_at.desc())).all() if valid else []
    return render_template("news/list.html", announcements=rows, form=form), 200 if valid else 400


@news_bp.get("/<int:announcement_id>")
def detail(announcement_id):
    row = db.session.get(Announcement, announcement_id)
    if not row or not row.published:
        abort(404)
    return render_template("news/detail.html", item=row)
