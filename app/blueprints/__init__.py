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
    # 空 Blueprint 只标明边界；后续实验按增量添加各自路由与页面。
    for name, prefix, _label, _description in MODULES:
        app.register_blueprint(Blueprint(name, __name__, url_prefix=prefix))
