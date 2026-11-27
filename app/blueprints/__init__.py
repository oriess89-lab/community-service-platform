from flask import Blueprint

from app.blueprints.main import main_bp

MODULES = (
    ("auth", "/auth", "用户管理", "注册登录、个人资料与访问控制"),
    ("catalog", "/services", "服务查询", "分类浏览、关键词搜索与服务详情"),
    ("booking", "/bookings", "在线预约", "时段容量、预约记录与状态管理"),
    ("news", "/announcements", "公告资讯", "公告列表、详情与关键词搜索"),
    ("feedback", "/reviews", "反馈评价", "站内评价邀请、提交与历史记录"),
    ("admin", "/admin", "后台管理", "用户、服务、预约、公告与时段管理"),
)


def register_blueprints(app):
    app.register_blueprint(main_bp)
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        # 保留无数据库基础工程的原始回归契约，不将其当完整系统验收。
        for name, prefix, _label, _description in MODULES:
            app.register_blueprint(Blueprint(name, __name__, url_prefix=prefix))
        return
    from app.blueprints.auth import auth_bp
    from app.blueprints.catalog import catalog_bp
    from app.blueprints.booking import booking_bp
    from app.blueprints.news import news_bp
    from app.blueprints.feedback import feedback_bp
    from app.blueprints.admin import admin_bp
    for blueprint in (auth_bp, catalog_bp, booking_bp, news_bp, feedback_bp, admin_bp):
        app.register_blueprint(blueprint)
