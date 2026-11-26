from flask import Blueprint, current_app, jsonify, render_template

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    from app.blueprints import MODULES
    return render_template("index.html", modules=MODULES)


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
