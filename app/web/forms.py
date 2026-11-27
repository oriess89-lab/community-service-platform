import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, DateTimeLocalField, HiddenField, IntegerField, PasswordField, SelectField, StringField, TextAreaField
from wtforms.validators import Email, EqualTo, InputRequired, Length, NumberRange, Regexp, ValidationError


def strip(value):
    return value.strip() if isinstance(value, str) else value


def password_strength(_form, field):
    if re.search(r"[A-Za-z]", field.data or "") is None or re.search(r"[0-9]", field.data or "") is None:
        raise ValidationError("密码至少包含一个字母和一个数字。")


required = InputRequired(message="此项不能为空。")
phone_rule = Regexp(r"^1[3-9][0-9]{9}$", message="请输入有效的中国大陆11位手机号。")


class RegisterForm(FlaskForm):
    username = StringField("用户名", filters=[strip], validators=[required, Length(min=3, max=20, message="用户名长度为3—20个字符。"), Regexp(r"^[A-Za-z0-9_]+$", message="用户名只允许英文字母、数字和下划线。")])
    password = PasswordField("密码", validators=[required, Length(min=8, max=32, message="密码长度为8—32个字符。"), password_strength])
    confirm_password = PasswordField("确认密码", validators=[required, EqualTo("password", message="两次输入的密码不一致。")])
    email = StringField("邮箱", filters=[strip], validators=[required, Email(message="请输入有效的邮箱地址。"), Length(max=254)])
    phone = StringField("手机号", filters=[strip], validators=[required, phone_rule])


class LoginForm(FlaskForm):
    username = StringField("用户名", filters=[strip], validators=[required, Length(max=20)])
    password = PasswordField("密码", validators=[required, Length(max=32)])


class ProfileForm(FlaskForm):
    email = StringField("邮箱", filters=[strip], validators=[required, Email(message="请输入有效的邮箱地址。"), Length(max=254)])
    phone = StringField("手机号", filters=[strip], validators=[required, phone_rule])


class SearchForm(FlaskForm):
    q = StringField("关键词", filters=[strip], validators=[Length(max=50, message="关键词最多50个字符。")])


class BookingForm(FlaskForm):
    service_id = HiddenField(validators=[required, Regexp(r"^[1-9][0-9]*$")])
    slot_id = HiddenField(validators=[required, Regexp(r"^[1-9][0-9]*$")])
    request_key = HiddenField(validators=[required, Regexp(r"^[A-Za-z0-9_-]{8,64}$")])
    name = StringField("联系人", filters=[strip], validators=[required, Length(max=255, message="联系人最多255个字符。")])
    phone = StringField("联系电话", filters=[strip], validators=[required, phone_rule])
    notes = TextAreaField("备注（选填）", filters=[strip], validators=[Length(max=500, message="备注最多500个字符。")])


class ActionForm(FlaskForm):
    pass


class ReviewForm(FlaskForm):
    score = SelectField("服务评分", choices=[(5, "5分 · 非常满意"), (4, "4分 · 满意"), (3, "3分 · 一般"), (2, "2分 · 待改进"), (1, "1分 · 不满意")], coerce=int, validators=[required, NumberRange(min=1, max=5)])
    content = TextAreaField("评价内容（选填）", filters=[strip], validators=[Length(max=500, message="评价内容最多500个字符。")])


class CategoryForm(FlaskForm):
    name = StringField("分类名称", filters=[strip], validators=[required, Length(max=80)])


class ServiceForm(FlaskForm):
    category_id = SelectField("所属分类", coerce=int, validators=[required])
    name = StringField("服务名称", filters=[strip], validators=[required, Length(max=100)])
    description = TextAreaField("服务说明", filters=[strip], validators=[Length(max=10000)])
    active = BooleanField("开放服务", default=True)


class SlotForm(FlaskForm):
    service_id = SelectField("所属服务", coerce=int, validators=[required])
    starts_at = DateTimeLocalField("开始时间（北京时间）", format="%Y-%m-%dT%H:%M", validators=[required])
    ends_at = DateTimeLocalField("结束时间（北京时间）", format="%Y-%m-%dT%H:%M", validators=[required])
    capacity = IntegerField("时段总名额", validators=[required, NumberRange(min=0, max=1000000)])
    active = BooleanField("开放时段", default=True)


class AnnouncementForm(FlaskForm):
    title = StringField("公告标题", filters=[strip], validators=[required, Length(max=160)])
    content = TextAreaField("公告正文", filters=[strip], validators=[required, Length(max=20000)])
    published = BooleanField("发布公告", default=True)
