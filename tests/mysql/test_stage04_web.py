"""真实CSRF/会话/页面/数据库的自底向上Web集成；无伪造登录session。"""
import json
import os
import re
from datetime import timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from sqlalchemy import func, select
from werkzeug.security import check_password_hash

from app import create_app
from app.domain.booking import Contact, Status
from app.extensions import db
from app.models import Announcement, BookingRecord, BookingSlot, Review, ReviewInvitation, ServiceItem, User
from app.persistence import session_factory
from app.services.admin import AdminService
from app.services.booking import BookingService

pytestmark = pytest.mark.mysql


class Web:
    def __init__(self, app, seeded, engine):
        self.app, self.seeded, self.rows = app, seeded, []
        self.client = app.test_client()
        self.sessions = session_factory(engine)

    def get(self, path, headers=None):
        response = self.client.get(path, headers=headers)
        self.log("GET", path, response)
        return response

    def log(self, method, path, response, csrf_supplied=None):
        with self.client.session_transaction() as session:
            authenticated = "_sid" in session
        with self.sessions() as session:
            state = {"user_count": session.scalar(select(func.count()).select_from(User)),
                     "bookings": [dict(row._mapping) for row in session.execute(select(BookingRecord.id, BookingRecord.user_id, BookingRecord.slot_id, BookingRecord.status, BookingRecord.active_user_id))],
                     "invitations": [dict(row._mapping) for row in session.execute(select(ReviewInvitation.id, ReviewInvitation.booking_id))],
                     "reviews": [dict(row._mapping) for row in session.execute(select(Review.id, Review.invitation_id, Review.score))]}
        self.rows.append({"method": method, "path": path, "status": response.status_code, "database_after_response": state,
                          "location": response.headers.get("Location"), "server_session_present": authenticated,
                          "csrf_supplied": csrf_supplied, "csrf_token_recorded": False})

    def raw_post(self, path, data=None):
        response = self.client.post(path, data=data or {})
        self.log("POST", path, response, csrf_supplied=bool((data or {}).get("csrf_token")))
        return response

    def post(self, path, data=None, page=None, headers=None):
        source = self.get(page or path)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', source.text)
        assert token, (page or path, source.status_code)
        response = self.client.post(path, data={"csrf_token": token[1], **(data or {})}, headers=headers)
        self.log("POST", path, response, csrf_supplied=True)
        return response

    def login(self, admin=False, next_value=""):
        path = "/auth/login" + next_value
        response = self.post(path, {"username": "fixture_0" if admin else "fixture_1", "password": "Fixture123"})
        assert response.status_code == 302
        return response

    def logout(self):
        assert self.post("/auth/logout", page="/").status_code == 302

    def booking(self, **changes):
        path = f"/bookings/new?service_id={self.seeded['service']}&slot_id={self.seeded['slot']}"
        data = {"service_id": self.seeded["service"], "slot_id": self.seeded["slot"], "request_key": "web_booking_0001",
                "name": "测试邻里", "phone": "13800138000", "notes": "示例预约", **changes}
        return self.post("/bookings/new", data, page=path, headers={"Accept": "application/json"})


@pytest.fixture
def web(mysql_engine, seeded, request):
    box = {"business": seeded["now"], "idle": 0.0}
    app = create_app({"APP_ENV": "testing", "TESTING": True, "SECRET_KEY": "web-integration-test-only",
                      "SQLALCHEMY_DATABASE_URI": mysql_engine.url, "WTF_CSRF_ENABLED": True,
                      "BUSINESS_CLOCK": lambda: box["business"], "IDLE_CLOCK": lambda: box["idle"], "IDLE_TIMEOUT_SECONDS": 3})
    tester = Web(app, seeded, mysql_engine)
    tester.clock = box
    yield tester
    folder = os.getenv("STAGE04_EVIDENCE_DIR")
    if folder:
        path = Path(folder) / "web-integration"
        path.mkdir(exist_ok=True)
        filename = re.sub(r'[^A-Za-z0-9_.-]', '_', request.node.name)
        (path / f"{filename}.json").write_text(json.dumps(tester.rows, ensure_ascii=False, indent=2), encoding="utf-8")
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_web_ip1_auth_identity_and_ip2_catalog_parameters(web, sessions, seeded):
    response = web.get("/bookings")
    assert response.status_code == 302 and urlsplit(response.location).path == "/auth/login"
    assert web.get("/bookings", headers={"Accept": "application/json"}).status_code == 401
    web.login()
    for path in ("/", "/services", f"/services/{seeded['service']}", "/bookings", "/reviews", "/auth/profile"):
        assert web.get(path).status_code == 200
    assert web.get("/bookings/new").status_code == 400
    assert web.get(f"/bookings/new?service_id=999999&slot_id={seeded['slot']}").status_code == 404
    result = web.booking(actor_id=seeded["admin"], user_id=seeded["users"][1], role="admin")
    assert result.status_code == 200
    with sessions() as session:
        row = session.get(BookingRecord, result.json["booking_id"])
        assert row.user_id == seeded["users"][0] and row.status == "pending"
    assert web.get("/admin").status_code == 403
    assert web.get(f"/bookings/{result.json['booking_id']}").status_code == 200
    assert web.get("/bookings/result?request_key=web_booking_0001").json["found"] is True


def test_web_ip3_ip4_full_state_invitation_review_chain(web, sessions, seeded):
    web.login()
    result = web.booking()
    booking_id = result.json["booking_id"]
    web.logout()
    web.login(admin=True)
    assert f"#{booking_id}" in web.get("/admin/bookings").text
    path = f"/admin/bookings/{booking_id}/status"
    assert web.post(path, {"target": "confirmed"}, "/admin/bookings").status_code == 302
    with sessions() as session:
        assert session.get(BookingRecord, booking_id).status == "confirmed"
    web.clock["business"] = seeded["start"]
    assert web.post(path, {"target": "completed"}, "/admin/bookings").status_code == 302
    with sessions() as session:
        invitation = session.scalar(select(ReviewInvitation).where(ReviewInvitation.booking_id == booking_id))
        invitation_id = invitation.id
        assert session.get(BookingRecord, booking_id).active_user_id == seeded["users"][0]
    web.logout()
    web.login()
    assert "已完成" in web.get(f"/bookings/{booking_id}").text
    assert "待评价" in web.get("/reviews").text
    response = web.post(f"/reviews/{invitation_id}", {"score": 5, "content": "预约服务很贴心"})
    assert response.status_code == 302
    assert "预约服务很贴心" in web.get("/reviews").text
    assert web.post(f"/reviews/{invitation_id}", {"score": 4}).status_code == 409
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Review)) == 1
        assert session.scalar(select(func.count()).select_from(ReviewInvitation)) == 1


def test_csrf_and_post_only_mutations(web, sessions):
    assert web.raw_post("/auth/register", data={"username": "ignored"}).status_code == 400
    web.login()
    assert web.raw_post("/auth/profile", data={"email": "changed@example.com"}).status_code == 400
    assert web.get("/auth/logout").status_code == 405
    assert web.get("/bookings/1/cancel").status_code == 405
    web.logout()
    assert web.get("/auth/profile").status_code == 302


@pytest.mark.parametrize("next_value", ["https://example.com", "//example.com", "/%5Cexample.com", "/%0aLocation:evil", "//[", "//[::1"])
def test_login_rejects_open_redirect(web, next_value):
    from urllib.parse import quote
    assert web.login(next_value="?next=" + quote(next_value, safe="")).location == "/"


def test_safe_login_next_and_real_idle_expiry(web):
    assert web.login(next_value="?next=/bookings").location == "/bookings"
    for value in (2.0, 4.0, 6.0):
        web.clock["idle"] = value
        assert web.get("/auth/profile").status_code == 200  # 活动延续会话，非总寿命。
    web.clock["idle"] = 9.0
    assert web.get("/auth/profile").status_code == 302
    with web.client.session_transaction() as session:
        assert "_user_id" not in session and "_sid" not in session
    assert "长时间未操作" in web.get("/auth/login").text


def test_disabled_account_revoked_and_restored(web, sessions, seeded):
    web.login()
    AdminService(sessions).set_user_active(seeded["admin"], seeded["users"][0], False)
    assert web.get("/bookings").status_code == 302
    assert web.post("/auth/login", {"username": "fixture_1", "password": "Fixture123"}).status_code == 400
    AdminService(sessions).set_user_active(seeded["admin"], seeded["users"][0], True)
    web.login()
    assert web.get("/bookings").status_code == 200


def test_ownership_booking_invitation_lookup(web, sessions, seeded):
    other = BookingService(sessions).create(seeded["users"][1], seeded["service"], seeded["slot"], Contact("他人", "13800138000"), "other_request_0001", seeded["now"])
    BookingService(sessions).transition(seeded["admin"], other.booking_id, Status.CONFIRMED, seeded["now"])
    BookingService(sessions).transition(seeded["admin"], other.booking_id, Status.COMPLETED, seeded["start"])
    with sessions() as session:
        invitation_id = session.scalar(select(ReviewInvitation.id))
    web.login()
    assert web.get(f"/bookings/{other.booking_id}").status_code == 403
    assert web.post(f"/bookings/{other.booking_id}/cancel", page="/").status_code == 403
    assert web.get(f"/reviews/{invitation_id}").status_code == 403
    assert web.post(f"/reviews/{invitation_id}", {"score": 5}, page="/").status_code == 403
    assert web.get("/bookings/result?request_key=other_request_0001").json["found"] is False
    assert web.get("/reviews/999999").status_code == 404


def test_booking_validation_replay_conflict_cancel_and_rebook(web, sessions, seeded):
    web.login()
    invalid = web.booking(name="", phone="bad")
    assert invalid.status_code == 400 and {"name", "phone"} <= set(invalid.json["errors"])
    first = web.booking()
    repeat = web.booking()
    assert first.json["booking_id"] == repeat.json["booking_id"] and repeat.json["replayed"]
    assert web.booking(notes="变化参数").status_code == 409
    assert web.booking(request_key="another_request01").json["code"] == "DUPLICATE_BOOKING"
    assert web.post(f"/bookings/{first.json['booking_id']}/cancel", page="/").status_code == 302
    assert web.booking(request_key="rebooking_request01").status_code == 200
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(BookingRecord)) == 2


def test_registration_profile_hash_duplicate_and_field_errors(web, sessions, seeded):
    data = {"username": "new_user", "password": "Abcdef12", "confirm_password": "Abcdef12", "email": "new@example.com", "phone": "13800138000"}
    assert web.post("/auth/register", data).status_code == 302
    with sessions() as session:
        row = session.scalar(select(User).where(User.username == "new_user"))
        assert row.password_hash != data["password"] and check_password_hash(row.password_hash, data["password"])
    assert web.post("/auth/register", data).status_code == 409
    invalid = web.post("/auth/register", {**data, "username": "中文", "confirm_password": "different"})
    assert invalid.status_code == 400 and "两次输入" in invalid.text and "只允许" in invalid.text
    web.login()
    assert web.post("/auth/profile", {"email": "updated@example.com", "phone": "13700137000", "role": "admin"}).status_code == 302
    with sessions() as session:
        row = session.get(User, seeded["users"][0])
        assert row.role == "user" and row.email == "updated@example.com"


def test_search_escaping_news_visibility_and_friendly_errors(web, sessions):
    with sessions.begin() as session:
        item = Announcement(title="社区<script>安全通知", content="<script>alert(1)</script>", published=True)
        hidden = Announcement(title="未发布公告", content="隐藏内容", published=False)
        session.add_all([item, hidden]); session.flush()
        visible_id, hidden_id = item.id, hidden.id
    assert web.get("/services?q=" + "a" * 50).status_code == 200
    assert web.get("/services?q=" + "a" * 51).status_code == 400
    assert web.get("/services?q=%25_").status_code == 200
    assert "&lt;script&gt;" in web.get(f"/announcements/{visible_id}").text
    assert "<script>alert(1)</script>" not in web.get(f"/announcements/{visible_id}").text
    assert web.get(f"/announcements/{hidden_id}").status_code == 404
    assert web.get("/announcements?q=社区").status_code == 200
    assert web.get("/announcements?q=" + "a" * 51).status_code == 400
    assert "没有找到" in web.get("/services/999999").text


def test_admin_pages_and_conservative_slot_edit(web, sessions, seeded):
    web.login(admin=True)
    for path in ("/admin", "/admin/users", "/admin/services", "/admin/slots", "/admin/bookings", "/admin/announcements", "/admin/services/new", "/admin/slots/new", "/admin/categories/new", "/admin/announcements/new"):
        assert web.get(path).status_code == 200
    result = BookingService(sessions).create(seeded["users"][0], seeded["service"], seeded["slot"], Contact("测试", "13800138000"), "admin_slot_history01", seeded["now"])
    start = seeded["start"].astimezone(timezone(timedelta(hours=8)))
    data = {"service_id": seeded["service"], "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "ends_at": (start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"), "capacity": 0, "active": "y"}
    path = f"/admin/slots/{seeded['slot']}/edit"
    assert web.post(path, data).status_code == 409
    assert web.post(path, {**data, "capacity": 3}).status_code == 302
    assert web.post(path, {**data, "capacity": 3, "starts_at": (start + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M")}).status_code == 409
    assert web.post("/admin/users/%s/active" % seeded["users"][1], {"active": "0"}, "/admin/users").status_code == 302
    assert web.post("/admin/users/%s/active" % seeded["users"][1], {"active": "1"}, "/admin/users").status_code == 302
    assert web.post("/admin/categories/new", {"name": "页面新增分类"}).status_code == 302
    assert web.post("/admin/announcements/new", {"title": "页面新增公告", "content": "真实提交", "published": "y"}).status_code == 302


@pytest.mark.parametrize("scenario,code", [("missing_service", "SERVICE_UNAVAILABLE"), ("missing_slot", "SLOT_UNAVAILABLE"),
                                         ("down_service", "SERVICE_UNAVAILABLE"), ("disabled_slot", "SLOT_UNAVAILABLE"),
                                         ("mismatch", "SLOT_SERVICE_MISMATCH"), ("started", "SLOT_STARTED"), ("full", "SLOT_FULL")])
def test_web_ip2_catalog_conflicts_do_not_write(web, sessions, seeded, scenario, code):
    web.login()
    data = {"service_id": seeded["service"], "slot_id": seeded["slot"], "request_key": "catalog_conflict01", "name": "测试住户", "phone": "13800138000"}
    with sessions.begin() as session:
        if scenario == "down_service":
            session.get(ServiceItem, seeded["service"]).active = False
        elif scenario == "disabled_slot":
            session.get(BookingSlot, seeded["slot"]).active = False
        elif scenario == "full":
            session.get(BookingSlot, seeded["slot"]).capacity = 0
        elif scenario == "mismatch":
            service = session.get(ServiceItem, seeded["service"])
            other = ServiceItem(category_id=service.category_id, name="其他服务", description="不匹配前置")
            session.add(other); session.flush()
            data["service_id"] = other.id
    if scenario == "missing_service":
        data["service_id"] = 99999999
    elif scenario == "missing_slot":
        data["slot_id"] = 99999999
    elif scenario == "started":
        web.clock["business"] = seeded["start"]
    response = web.post("/bookings/new", data, page="/", headers={"Accept": "application/json"})
    assert response.status_code == 409 and response.json["code"] == code
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(BookingRecord)) == 0
