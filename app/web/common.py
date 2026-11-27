from datetime import datetime, timedelta, timezone

from flask import abort, current_app, flash, jsonify, render_template
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.persistence import session_factory
from app.web.security import json_request

SHANGHAI = timezone(timedelta(hours=8))
STATUS_LABELS = {"pending": "待处理", "confirmed": "已确认", "completed": "已完成", "cancelled": "已取消", "rejected": "已拒绝"}
MESSAGES = {
    "LOGIN_REQUIRED": "请先登录。", "INVALID_ACTOR": "登录身份无效，请重新登录。", "USER_NOT_FOUND": "用户不存在。",
    "ACCOUNT_DISABLED": "账号已停用，请联系管理员。", "FORBIDDEN": "你没有权限执行此操作。",
    "SERVICE_UNAVAILABLE": "服务不存在或暂未开放。", "SLOT_UNAVAILABLE": "预约时段不存在或暂未开放。",
    "SLOT_SERVICE_MISMATCH": "预约时段与服务不匹配，请重新选择。", "SLOT_STARTED": "该时段已经开始，不能再预约。",
    "SLOT_FULL": "该时段名额已满，请选择其他时段。", "DUPLICATE_BOOKING": "你已预约该时段，请查看已有预约。",
    "IDEMPOTENCY_CONFLICT": "该提交标识对应的信息已改变，请确认原预约结果或重新发起。",
    "INVALID_REQUEST_KEY": "提交标识无效，请重新打开预约页面。", "CONTACT_REQUIRED": "请填写联系人。",
    "INVALID_PHONE": "请输入有效的中国大陆11位手机号。", "INVALID_TEXT": "输入包含不允许的控制字符。",
    "NOTES_TOO_LONG": "备注最多500个字符。", "INVALID_USERNAME": "用户名须为3—20位英文字母、数字或下划线。",
    "INVALID_PASSWORD": "密码须为8—32位，且包含字母和数字。", "INVALID_EMAIL": "请输入有效的邮箱地址。",
    "DUPLICATE_USER_DATA": "用户名、邮箱或手机号已被使用，请检查。", "BOOKING_NOT_FOUND": "预约记录不存在。",
    "INVALID_TRANSITION": "当前预约状态不允许此操作。", "CANCELLATION_CLOSED": "时段已开始，不能取消预约。",
    "TOO_EARLY_TO_COMPLETE": "预约时段尚未开始，暂不能标记完成。", "ALREADY_REVIEWED": "该预约已评价，请查看历史评价。",
    "INVALID_SCORE": "评分须为1—5分整数。", "INVALID_REVIEW_TEXT": "评价内容最多500字，且不能包含控制字符。",
    "INVITATION_NOT_FOUND": "评价邀请不存在。", "BOOKING_NOT_COMPLETED": "预约尚未完成，暂不能评价。",
    "RESOURCE_NOT_FOUND": "记录不存在。", "INVALID_INPUT": "输入不完整或格式不正确。", "INVALID_CAPACITY": "容量须为非负整数。",
    "CAPACITY_BELOW_OCCUPIED": "容量不能低于当前已消耗名额（含已完成预约）。", "SLOT_HAS_HISTORY": "已有预约记录的时段不能修改服务归属或起止时间。",
    "INVALID_TIME": "时间格式或时区无效。", "INVALID_TIME_RANGE": "结束时间必须晚于开始时间。",
    "DUPLICATE_SLOT": "该服务已存在相同时间段。", "DUPLICATE_CATEGORY": "分类名称已存在。",
    "CANNOT_DISABLE_SELF": "不能停用当前管理员自己的账号。", "CONCURRENT_UPDATE": "记录已被其他操作更新，请刷新后重试。",
}


def now_utc():
    value = current_app.config["BUSINESS_CLOCK"]() if current_app.testing and current_app.config.get("BUSINESS_CLOCK") else datetime.now(timezone.utc)
    return value.astimezone(timezone.utc)


def local_time(value, format_string="%Y-%m-%d %H:%M"):
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(SHANGHAI).strftime(format_string)


def sessions():
    return session_factory(db.engine)


def message(error):
    return MESSAGES.get(error.code, "操作未完成，请检查信息后重试。")


def business_status(error):
    if error.code == "FORBIDDEN":
        return 403
    if error.code.endswith("NOT_FOUND"):
        return 404
    if error.code.startswith("INVALID_") or error.code in {"CONTACT_REQUIRED", "NOTES_TOO_LONG"}:
        return 400
    return 409


def form_failure(form, error):
    flash(message(error), "danger")
    return business_status(error)


def install_web(app):
    from flask_wtf.csrf import CSRFError
    app.jinja_env.filters["localtime"] = local_time
    app.jinja_env.globals.update(status_labels=STATUS_LABELS)

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        text = "表单安全校验未通过，请刷新页面后重试。"
        return (jsonify(ok=False, message=text), 400) if json_request() else (render_template("error.html", code=400, title="请刷新页面重试", message=text), 400)

    for code, title, text in ((400, "输入有误", "请检查提交的信息。"), (403, "没有访问权限", "这项操作仅对有权限的用户开放。"),
                              (404, "没有找到这条信息", "记录可能不存在或暂未开放。"), (405, "操作方式不正确", "请通过页面按钮提交操作。")):
        def handler(_error, status=code, heading=title, description=text):
            return (jsonify(ok=False, message=description), status) if json_request() else (render_template("error.html", code=status, title=heading, message=description), status)
        app.register_error_handler(code, handler)

    @app.errorhandler(SQLAlchemyError)
    def storage_error(error):
        db.session.rollback()
        app.logger.error("Database operation failed: %s", type(error).__name__)
        text = "系统暂时未能完成操作，请稍后重试；若已提交预约，请先查询结果。"
        return (jsonify(ok=False, message=text), 500) if json_request() else (render_template("error.html", code=500, title="操作暂未完成", message=text), 500)
