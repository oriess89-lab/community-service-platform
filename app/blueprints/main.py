from flask import Blueprint, current_app, jsonify, render_template

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    from app.blueprints import MODULES
    if not current_app.config.get("SQLALCHEMY_DATABASE_URI"):
        return render_template("foundation.html", modules=MODULES)
    from sqlalchemy import select
    from app.extensions import db
    from app.models import Announcement, ServiceCategory, ServiceItem
    services = db.session.scalars(select(ServiceItem).where(ServiceItem.active.is_(True)).order_by(ServiceItem.id).limit(3)).all()
    announcements = db.session.scalars(select(Announcement).where(Announcement.published.is_(True)).order_by(Announcement.created_at.desc()).limit(3)).all()
    categories = db.session.scalars(select(ServiceCategory).order_by(ServiceCategory.id)).all()
    return render_template("index.html", modules=MODULES, services=services, announcements=announcements, categories=categories)


@main_bp.get("/health")
def health():
    # 这是存活检查，不发送 SQL，也不声称数据库已经连接成功。
    return jsonify(
        status="ok",
        scope="application_liveness_only",
        stage="construction-lab-01",
        database="configured_not_verified"
        if current_app.config.get("SQLALCHEMY_DATABASE_URI")
        else "not_configured",
    )
