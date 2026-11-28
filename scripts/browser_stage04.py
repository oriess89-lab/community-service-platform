"""原56例真实Chrome执行器；故障代理仅存在于受控本机测试进程。"""
import argparse
import base64
import csv
import hashlib
import http.client
import json
import logging
import os
import socket
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from sqlalchemy import func, select, text
from waitress import create_server
from werkzeug.security import check_password_hash, generate_password_hash

from app import create_app
from app.domain.booking import Contact, Status
from app.extensions import db
from app.models import Announcement, BookingRecord, BookingSlot, Review, ReviewInvitation, ServiceCategory, ServiceItem, User
from app.persistence import checked_engine, session_factory, verify_identity
from app.services.booking import BookingService
from scripts.database_guard import validate_cleanup_target
from scripts.run_stage04 import development_counts
from tests.mysql.conftest import clean_test_only

ROOT = Path(__file__).resolve().parents[1]
SH = timezone(timedelta(hours=8))
NOW = datetime(2026, 11, 28, 0, tzinfo=timezone.utc)
TEST_PASSWORD = "Browser1234"  # 合成测试账号专用，不是开发或管理员演示密码。
FIXTURE_HASH = generate_password_hash(TEST_PASSWORD)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class FaultProxy:
    """不暴露故障URL。Python调用方选择丢响应键；仅测试库服务器可装配。"""
    def __init__(self, upstream_port, app):
        if not app.testing or app.config["APP_ENV"] != "testing":
            raise ValueError("Fault proxy is test-only")
        self.upstream_port, self.records, self.drop_key = upstream_port, [], None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *_args):
                pass

            def forward(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                # Multipart body is forwarded verbatim, never written to evidence/logs.
                is_booking = self.command == "POST" and urlsplit(self.path).path == "/bookings/new"
                drop = bool(is_booking and owner.drop_key and owner.drop_key.encode() in body)
                headers = {key: value for key, value in self.headers.items() if key.lower() not in {"connection", "proxy-connection", "transfer-encoding"}}
                connection = http.client.HTTPConnection("127.0.0.1", owner.upstream_port, timeout=25)
                try:
                    connection.request(self.command, self.path, body=body, headers=headers)
                    response = connection.getresponse()
                    payload = response.read()  # Waitress获得响应前业务服务已退出事务context并提交。
                    row = {"method": self.command, "path": urlsplit(self.path).path, "upstream_status": response.status,
                           "response_bytes": len(payload), "response_dropped": drop, "at": time.monotonic()}
                    owner.records.append(row)
                    if drop:
                        self.close_connection = True
                        self.connection.shutdown(socket.SHUT_RDWR)
                        self.connection.close()
                        return
                    self.send_response(response.status)
                    for key, value in response.getheaders():
                        if key.lower() not in {"connection", "transfer-encoding", "content-length", "server", "date"}:
                            self.send_header(key, value)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                finally:
                    connection.close()

            do_GET = do_POST = forward

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)


class BrowserRun:
    def __init__(self, folder):
        self.folder = folder
        self.shots = folder / "screenshots"
        self.shots.mkdir()
        self.engine = checked_engine("testing")
        validate_cleanup_target(self.engine.url, "testing", "community_test")
        self.identity = verify_identity(self.engine, "testing")
        self.sessions = session_factory(self.engine)
        self.clock = NOW
        self.app = create_app({"APP_ENV": "testing", "TESTING": True, "SECRET_KEY": "controlled-browser-run-only",
                               "SQLALCHEMY_DATABASE_URI": self.engine.url, "WTF_CSRF_ENABLED": True,
                               "BUSINESS_CLOCK": lambda: self.clock, "IDLE_TIMEOUT_SECONDS": 1800})
        self.server = create_server(self.app, host="127.0.0.1", port=0, threads=6)
        self.server_thread = threading.Thread(target=self.server.run, daemon=True)
        self.server_thread.start()
        self.proxy = FaultProxy(int(self.server.effective_port), self.app)
        self.base = f"http://127.0.0.1:{self.proxy.port}"
        os.environ.update(SE_CACHE_PATH=str(ROOT / ".tools/selenium"), SE_AVOID_STATS="true", SE_OFFLINE="true", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--disable-notifications")
        options.set_capability("goog:loggingPrefs", {"performance": "ALL", "browser": "ALL"})
        drivers = list((ROOT / ".tools/selenium/chromedriver").rglob("chromedriver.exe"))
        self.driver = webdriver.Chrome(service=ChromeService(str(sorted(drivers)[-1])) if drivers else ChromeService(), options=options)
        self.driver.set_page_load_timeout(25)
        self.driver.set_window_size(1920, 1200)
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 1366, "height": 768, "deviceScaleFactor": 1, "mobile": False})
        self.driver.execute_cdp_cmd("Network.enable", {})
        self.wait = WebDriverWait(self.driver, 15)
        self.requests = {}
        self.gallery = []

    def close(self):
        self.driver.quit()
        self.proxy.close()
        self.server.close()
        self.server_thread.join(timeout=3)
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        clean_test_only(self.engine)
        self.engine.dispose()

    def get(self, path):
        self.driver.get(self.base + path)
        self.wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    def fill(self, data):
        # Browser native constraints are bypassed only in invalid-input cases so the
        # actual HTTP server validator is tested too. No server validation disabled.
        self.driver.execute_script("""const data=arguments[0]; for (const [name,value] of Object.entries(data)) {
          const item=document.querySelector(`[name="${name}"]`); if (!item) throw Error(name);
          if (item.type==='checkbox') item.checked=Boolean(value); else item.value=String(value);
          item.dispatchEvent(new Event('input',{bubbles:true})); }
          const f=document.querySelector('main form'); if(f) f.noValidate=true;""", data)

    def click_submit(self, selector="main form button[type=submit]"):
        element = self.driver.find_element(By.CSS_SELECTOR, selector)
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center',behavior:'instant'})", element)
        element.click()

    def login(self, admin=False):
        self.get("/auth/login")
        self.fill({"username": "admin_demo" if admin else "resident_demo", "password": TEST_PASSWORD})
        self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path != "/auth/login")

    def logout(self):
        self.driver.find_element(By.CSS_SELECTOR, "[data-logout] button").click()
        self.wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, "[data-logout]"))

    def reset(self, case_id=""):
        self.proxy.drop_key = None
        if self.driver.capabilities.get('browserName','').lower() != 'firefox':
            self.driver.execute_cdp_cmd("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
        # Firefox JSON viewer uses a privileged origin; storage reset needs HTML.
        self.get("/")
        self.driver.delete_all_cookies()
        self.driver.execute_script("sessionStorage.clear(); localStorage.clear()")
        clean_test_only(self.engine)
        self.clock = NOW
        with self.sessions.begin() as session:
            users = [User(username=name, email=f"{name}@example.com", phone=f"1390000000{i}", password_hash=FIXTURE_HASH, role="admin" if i == 0 else "user")
                     for i, name in enumerate(("admin_demo", "resident_demo", "other_demo"))]
            session.add_all(users)
            category = ServiceCategory(name="生活照料")
            health = ServiceCategory(name="健康关怀")
            session.add_all([category, health]); session.flush()
            services = [ServiceItem(category_id=category.id, name="家政清洁服务", description="让日常轻松一点。\n提供居家清洁与整理服务，请提前预约并说明需求。"),
                        ServiceItem(category_id=category.id, name="家电便民维修", description="为社区家庭提供基础家电检查与维修咨询。"),
                        ServiceItem(category_id=health.id, name="社区健康咨询", description="面对面的健康知识咨询与生活建议。"),
                        ServiceItem(category_id=category.id, name="家政%_专享服务", description="用于字面特殊字符检索的合成示例。")]
            session.add_all(services); session.flush()
            slots = [BookingSlot(service_id=service.id, starts_at=(NOW+timedelta(hours=i+1)).replace(tzinfo=None),
                                 ends_at=(NOW+timedelta(hours=i+2)).replace(tzinfo=None), capacity=3) for i, service in enumerate(services)]
            session.add_all(slots)
            session.add_all([Announcement(title="周末便民服务开放预约", content="邻里朋友们：\n本周末社区提供家政、维修与健康咨询服务。请选择合适的时段，提前安排生活。\n如需取消，请在时段开始前操作。", published=True),
                             Announcement(title="把你的体验，变成更好的服务", content="服务完成后可在站内提交评价。每一条真实反馈，都会帮助社区服务继续改进。", published=True)])
            if case_id == "WEB-REG-U10":
                session.add(User(username="resident_01", email="existing@example.com", phone="13600000000", password_hash=FIXTURE_HASH))
            elif case_id in {"WEB-REG-E06", "WEB-REG-E07", "WEB-REG-M08"}:
                session.add(User(username="existing_user", email="resident01@example.com", phone="13800138000", password_hash=FIXTURE_HASH))
            session.flush()
            self.ids = {"admin": users[0].id, "user": users[1].id, "other": users[2].id,
                        "service": services[0].id, "slot": slots[0].id, "category": category.id,
                        "start": NOW+timedelta(hours=1), "end": NOW+timedelta(hours=2)}
        if self.driver.capabilities.get('browserName','').lower() != 'firefox':
            self.driver.get_log("performance")
        self.proxy.records.clear()

    def snapshot(self):
        with self.sessions() as session:
            return {"users": session.scalar(select(func.count()).select_from(User)),
                    "bookings": session.scalar(select(func.count()).select_from(BookingRecord)),
                    "occupied": session.scalar(select(func.count()).select_from(BookingRecord).where(BookingRecord.active_user_id.is_not(None))),
                    "capacity": session.get(BookingSlot, self.ids["slot"]).capacity,
                    "invitations": session.scalar(select(func.count()).select_from(ReviewInvitation)),
                    "reviews": session.scalar(select(func.count()).select_from(Review))}

    def network(self):
        result = []
        for entry in self.driver.get_log("performance"):
            message = json.loads(entry["message"])["message"]
            method, params = message["method"], message["params"]
            if method == "Network.requestWillBeSent":
                request = params["request"]
                if request["url"].startswith(self.base):
                    self.requests[params["requestId"]] = {"path": urlsplit(request["url"]).path, "method": request["method"]}
            elif method in {"Network.responseReceived", "Network.loadingFailed"}:
                original = self.requests.get(params["requestId"])
                if original:
                    item = {**original, "event": method}
                    if method.endswith("responseReceived"):
                        item["status"] = int(params["response"]["status"])
                    else:
                        item["error"] = params["errorText"]
                    result.append(item)
        return result

    def screenshot(self, name, gallery=False):
        if gallery:
            self.driver.execute_script("window.scrollTo(0,0)")
        self.driver.save_screenshot(str(self.shots / f"{name}.png"))
        if gallery:
            self.gallery.append({"name": name, "path": f"screenshots/{name}.png", "page": urlsplit(self.driver.current_url).path,
                                 "viewport": self.driver.execute_script("return {width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth}")})
        return f"screenshots/{name}.png"

    def registration(self, case):
        self.get("/auth/register")
        values = {"username": "new_resident", "password": "A1bcdefg", "confirm_password": "A1bcdefg", "email": "new_resident@example.com", "phone": "13700137000", **json.loads(case["input"])}
        before = self.snapshot()
        self.fill(values)
        self.click_submit()
        self.wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "[data-flash]") or any(node.text for node in d.find_elements(By.CSS_SELECTOR, ".field-errors")) or any(node.text and '正在' not in node.text for node in d.find_elements(By.CSS_SELECTOR, '[data-register-feedback]')))
        valid = case["case_id"] in {"WEB-REG-U01", "WEB-REG-U02", "WEB-REG-U03", "WEB-REG-P01", "WEB-REG-P02", "WEB-REG-P10", "WEB-REG-E01", "WEB-REG-E08", "WEB-REG-M01", "WEB-REG-M09"}
        after = self.snapshot()
        assert after["users"] - before["users"] == (1 if valid else 0)
        posts = [row["upstream_status"] for row in self.proxy.records if row["method"] == "POST" and row["path"] == "/auth/register"]
        client_rejected = not posts
        server_probe = None
        if client_rejected:
            assert not valid and any(node.text for node in self.driver.find_elements(By.CSS_SELECTOR, '.field-errors'))
            # UI rejection and server rejection are separate real observations.
            # The browser sends the same invalid form with its valid CSRF token;
            # this bypasses client JS only, never server validation.
            server_probe = self.driver.execute_async_script("""const done=arguments[arguments.length-1];fetch('/auth/register',{method:'POST',body:new FormData(document.querySelector('[data-form=register]')),headers:{Accept:'application/json','X-Requested-With':'XMLHttpRequest'}}).then(async r=>done({status:r.status,ok:(await r.json()).ok})).catch(e=>done({error:e.name}))""")
            assert server_probe == {"status":400,"ok":False}
            posts = [400]
            assert self.snapshot() == after
        network = self.network()
        assert (posts in ([200],[302]) if valid else posts == ([409] if case["case_id"] in {"WEB-REG-U10", "WEB-REG-E06", "WEB-REG-E07", "WEB-REG-M08"} else [400])), posts
        text = self.driver.find_element(By.TAG_NAME, "main").text
        hash_check = None
        if valid:
            with self.sessions() as session:
                row = session.scalar(select(User).where(User.username == values["username"].strip().lower()))
                assert row and row.email == values["email"].strip().lower() and row.phone == values["phone"].strip()
                hash_check = check_password_hash(row.password_hash, values["password"])
                assert hash_check and row.password_hash != values["password"]
            # 有效密码类在真实浏览器用原密码登录，尤其首空格不能丢失。
            self.fill({"username": values["username"], "password": values["password"]})
            self.click_submit()
            self.wait.until(lambda d: urlsplit(d.current_url).path == "/")
        return {"before": before, "after": after, "register_post_status": posts, "network": network, "page_text": text,
                "password_hash_verified": hash_check, "original_password_browser_login": True if valid else None,
                "client_validation_rejected":client_rejected,"independent_browser_server_validation_probe":server_probe}

    def search(self, case):
        self.get("/services")
        keyword = json.loads(case["input"])["keyword"]
        before = self.snapshot()
        self.fill({"q": keyword})
        self.driver.execute_script("window.__alertTriggered=false;window.alert=()=>{window.__alertTriggered=true}")
        self.click_submit()
        self.wait.until(lambda d: "q=" in d.current_url)
        cards = [node.text for node in self.driver.find_elements(By.CSS_SELECTOR, ".service-card h3")]
        text = self.driver.find_element(By.TAG_NAME, "main").text
        if not keyword.strip():
            assert len(cards) == 4
        elif keyword == "家":
            assert len(cards) == 3
        elif keyword == "%_":
            assert cards == ["家政%_专享服务"]
        elif len(keyword) == 51:
            assert "最多50" in text
        else:
            assert not cards and ("没有" in text or "找到" in text)
        assert self.driver.execute_script("return window.__alertTriggered") is not True
        after = self.snapshot()
        assert before == after
        return {"before": before, "after": after, "page_text": text, "results": cards, "network": self.network()}

    def open_booking(self, fresh=True):
        self.get(f"/bookings/new?service_id={self.ids['service']}&slot_id={self.ids['slot']}" + ("&fresh=1" if fresh else ""))
        self.fill({"name": "示例住户", "phone": "13800138000", "notes": "请按预约时间联系，谢谢。"})
        return self.driver.find_element(By.NAME, "request_key").get_attribute("value")

    def submit_booking(self, success=True):
        self.click_submit("[data-booking-form] button[type=submit]")
        if success:
            self.wait.until(lambda d: urlsplit(d.current_url).path.removeprefix("/bookings/").isdigit())
            return int(urlsplit(self.driver.current_url).path.split("/")[-1])
        self.wait.until(lambda d: d.find_element(By.CSS_SELECTOR, "[data-booking-feedback]").text and not d.find_element(By.CSS_SELECTOR, "[data-booking-form] button[type=submit]").get_attribute("disabled"))

    def booking(self, case):
        ident = case["case_id"]
        details = {}
        if ident == "WEB-BOOK-02":
            self.get(f"/bookings/new?service_id={self.ids['service']}&slot_id={self.ids['slot']}")
            assert urlsplit(self.driver.current_url).path == "/auth/login"
            # 从真实浏览器发送带有效CSRF的匿名POST，确认并非仅GET跳转。
            result = self.driver.execute_async_script("""const done=arguments[arguments.length-1];fetch('/bookings/new',{method:'POST',headers:{'Accept':'application/json','X-CSRFToken':document.querySelector('[name=csrf_token]').value},body:new FormData()}).then(async r=>done({status:r.status,body:await r.json()})).catch(e=>done({error:e.name}))""")
            assert result["status"] == 401 and self.snapshot()["bookings"] == 0
            return {"anonymous_post": result, "after": self.snapshot(), "page_text": self.driver.find_element(By.TAG_NAME, "main").text, "network": self.network()}
        self.login()
        # 测试前置数据可由领域服务建立；被测调用始终通过真实页面。
        if ident in {"WEB-BOOK-04", "WEB-BOOK-09"}:
            with self.sessions.begin() as session:
                session.get(BookingSlot, self.ids["slot"]).capacity = 1
        if ident in {"WEB-BOOK-04", "WEB-BOOK-06"}:
            BookingService(self.sessions).create(self.ids["other"] if ident.endswith("04") else self.ids["user"], self.ids["service"], self.ids["slot"], Contact("前置预约", "13800138000"), "precondition_booking01", self.clock)
        key = self.open_booking()
        if ident == "WEB-BOOK-05":
            self.clock = self.ids["start"]
        before = self.snapshot()
        if ident == "WEB-BOOK-03":
            details["missing_fields"] = []
            for field in ("service_id", "slot_id", "name", "phone"):
                self.open_booking()
                self.fill({field: ""})
                self.submit_booking(False)
                error = self.driver.find_element(By.CSS_SELECTOR, "[data-booking-feedback]").text
                posts = [row for row in self.proxy.records if row["method"] == "POST" and row["path"] == "/bookings/new"]
                assert posts[-1]["upstream_status"] == 400 and self.snapshot()["bookings"] == 0
                details["missing_fields"].append({"field": field, "http": 400, "message": error})
        elif ident in {"WEB-BOOK-04", "WEB-BOOK-05", "WEB-BOOK-06"}:
            self.submit_booking(False)
            text = self.driver.find_element(By.CSS_SELECTOR, "[data-booking-feedback]").text
            expected = {"WEB-BOOK-04": "已满", "WEB-BOOK-05": "已经开始", "WEB-BOOK-06": "已预约"}[ident]
            assert expected in text and self.snapshot() == before
            details["business_message"] = text
        elif ident in {"WEB-BOOK-07", "WEB-BOOK-08"}:
            self.driver.get_log("performance")
            start_index = len(self.proxy.records)
            if ident.endswith("07"):
                self.driver.execute_cdp_cmd("Network.emulateNetworkConditions", {"offline": True, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
            else:
                self.proxy.drop_key = key
            self.submit_booking(False)
            failed_network = self.network()
            assert any(row["event"] == "Network.loadingFailed" and row["path"] == "/bookings/new" for row in failed_network)
            after_fault = self.snapshot()
            posts = [row for row in self.proxy.records[start_index:] if row["method"] == "POST" and row["path"] == "/bookings/new"]
            if ident.endswith("07"):
                assert after_fault["bookings"] == 0 and posts == []
            else:
                assert after_fault["bookings"] == 1 and posts and all(row["upstream_status"] == 200 and row["response_dropped"] for row in posts)
            self.screenshot(ident + "-network-failure")
            self.driver.execute_cdp_cmd("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
            self.driver.find_element(By.CSS_SELECTOR, "[data-query-result]").click()
            self.wait.until(lambda d: "正在查询" not in d.find_element(By.CSS_SELECTOR, "[data-query-feedback]").text)
            query_message = self.driver.find_element(By.CSS_SELECTOR, "[data-query-feedback]").text
            assert ("暂未查到" if ident.endswith("07") else "已找到") in query_message
            if ident.endswith("07"):
                # Reload after an unsent request preserves logical key and payload.
                self.get(f"/bookings/new?service_id={self.ids['service']}&slot_id={self.ids['slot']}")
            assert self.driver.find_element(By.NAME, "request_key").get_attribute("value") == key
            self.proxy.drop_key = None
            booking_id = self.submit_booking()
            assert self.snapshot()["bookings"] == 1 and self.snapshot()["occupied"] == 1
            with self.sessions() as session:
                row = session.get(BookingRecord, booking_id)
                assert row.request_key == key
            details.update(fault_network=failed_network, upstream_booking_requests=posts, after_fault=after_fault, query_message=query_message,
                           original_key_preserved=True, final_booking_id=booking_id)
        else:
            # Basic flow follows service list/detail navigation before submitting.
            if ident == "WEB-BOOK-01":
                self.get("/services")
                self.driver.find_element(By.CSS_SELECTOR, f'a[href="/services/{self.ids["service"]}"]').click()
                self.wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, ".slot-card"))
                self.driver.find_element(By.CSS_SELECTOR, 'a[href^="/bookings/new"]').click()
                self.wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "[data-booking-form]"))
                self.fill({"name": "示例住户", "phone": "13800138000", "notes": "浏览器基本流"})
            booking_id = self.submit_booking()
            if ident == "WEB-BOOK-09":
                self.logout(); self.login(admin=True)
                self.get("/admin/bookings")
                self.admin_action(booking_id, "confirmed")
                self.clock = self.ids["start"]
                self.get("/admin/bookings")
                self.admin_action(booking_id, "completed")
                with self.sessions() as session:
                    assert session.get(BookingRecord, booking_id).status == "completed"
                assert self.snapshot()["occupied"] == 1 and self.snapshot()["invitations"] == 1
                self.logout(); self.login()
                self.open_booking()
                self.submit_booking(False)
                assert "已经开始" in self.driver.find_element(By.CSS_SELECTOR, "[data-booking-feedback]").text
            elif ident == "WEB-BOOK-10":
                self.driver.find_element(By.CSS_SELECTOR, 'form[action$="/cancel"] button').click()
                self.driver.switch_to.alert.accept()
                self.wait.until(lambda d: "预约已取消" in d.find_element(By.TAG_NAME, "main").text)
                assert self.snapshot()["occupied"] == 0
                self.open_booking()
                second = self.submit_booking()
                assert second != booking_id and self.snapshot()["bookings"] == 2 and self.snapshot()["occupied"] == 1
            else:
                assert self.snapshot()["bookings"] == 1 and self.snapshot()["occupied"] == 1
                self.get("/bookings")
                assert f"#{booking_id}" in self.driver.find_element(By.TAG_NAME, "main").text
            details["booking_id"] = booking_id
        return {"before": before, "after": self.snapshot(), "page_text": self.driver.find_element(By.TAG_NAME, "main").text,
                "network": self.network(), **details}

    def admin_action(self, booking_id, target):
        selector = f'tr[data-booking-id="{booking_id}"] [data-target="{target}"]'
        self.driver.find_element(By.CSS_SELECTOR, selector).click()
        self.driver.switch_to.alert.accept()
        self.wait.until(lambda d: "预约状态已更新" in d.find_element(By.TAG_NAME, "main").text)
        # Ensure the next action sees the completed navigation, not a stale flash.
        self.wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    def execute(self, case):
        self.reset(case["case_id"])
        result = {"case_id": case["case_id"], "expected": case["expected"], "started_at": datetime.now(SH).isoformat(),
                  "design_input": {key: '<合成密码输入已脱敏>' if 'password' in key else value for key,value in json.loads(case["input"]).items()},
                  "precondition": case["precondition"], "steps": case["steps"]}
        try:
            if case["case_id"].startswith("WEB-REG"):
                details = self.registration(case)
            elif case["case_id"].startswith("WEB-SEARCH"):
                details = self.search(case)
            else:
                details = self.booking(case)
            result.update(status="passed", **details)
        except Exception as error:
            result.update(status="failed", error_type=type(error).__name__, error=str(error)[:2500],
                          after=self.snapshot(), network=self.network())
        result["screenshot"] = self.screenshot(case["case_id"])
        result["upstream_http"] = list(self.proxy.records)
        write_json(self.folder / f"{case['case_id']}.json", result)
        print(case["case_id"], result["status"], flush=True)
        return result

    def acceptance_gallery(self):
        self.reset()
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})
        self.get("/"); self.screenshot("01-home-1920x1080", True)
        dimensions = self.driver.execute_script("return {width:document.documentElement.clientWidth,height:document.documentElement.scrollHeight}")
        capture = self.driver.execute_cdp_cmd("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True,
                            "clip": {"x": 0, "y": 0, "width": dimensions["width"], "height": dimensions["height"], "scale": 1}})
        (self.shots / "31-home-full.png").write_bytes(base64.b64decode(capture["data"]))
        self.gallery.append({"name": "31-home-full", "path": "screenshots/31-home-full.png", "page": "/", "capture": "actual full page at 1920x1080 viewport", "dimensions": dimensions})
        for path, name in (("/auth/register", "02-register"), ("/auth/login", "03-login"), ("/services", "04-services"), ("/services?q=家", "05-search"), (f"/services/{self.ids['service']}", "06-service-detail"), ("/announcements", "10-announcements")):
            self.get(path); self.screenshot(name, True)
        self.driver.find_element(By.CSS_SELECTOR, ".article-row h2 a").click()
        self.screenshot("11-announcement-detail", True)
        self.login(); self.get("/bookings"); self.screenshot("24-empty-state", True)
        self.open_booking(); self.screenshot("07-booking-form", True)
        booking_id = self.submit_booking(); self.screenshot("08-booking-success", True)
        self.get("/bookings"); self.screenshot("09-my-bookings", True)
        self.get("/auth/profile"); self.screenshot("14-profile", True)
        self.logout(); self.login(admin=True)
        for path, name in (("/admin", "15-admin-home"), ("/admin/users", "16-admin-users"), ("/admin/services", "17-admin-services"), ("/admin/slots", "18-admin-slots"), ("/admin/bookings", "19-admin-bookings"), ("/admin/announcements", "20-admin-announcements"), (f"/admin/slots/{self.ids['slot']}/edit", "21-admin-slot-edit")):
            self.get(path); self.screenshot(name, True)
        self.get("/admin/bookings"); self.admin_action(booking_id, "confirmed")
        self.clock = self.ids["start"]
        self.get("/admin/bookings"); self.admin_action(booking_id, "completed")
        self.screenshot("22-admin-completed", True)
        self.logout(); self.login()
        self.get("/reviews"); self.screenshot("12-review-invitation", True)
        self.driver.find_element(By.CSS_SELECTOR, 'a[href^="/reviews/"]').click()
        self.fill({"score": "5", "content": "服务细致、预约清晰，感谢社区工作人员。"}); self.screenshot("13-review-form", True)
        self.click_submit(); self.wait.until(lambda d: urlsplit(d.current_url).path == "/reviews")
        self.screenshot("23-review-history", True)
        self.get("/admin"); self.screenshot("25-permission-denied", True)
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 667, "deviceScaleFactor": 1, "mobile": True})
        for path, name in (("/", "26-mobile-home"), ("/services", "27-mobile-services"), ("/bookings", "28-mobile-bookings")):
            self.get(path)
            assert self.driver.execute_script("return document.documentElement.scrollWidth <= innerWidth")
            self.screenshot(name, True)
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 1366, "height": 768, "deviceScaleFactor": 1, "mobile": False})
        self.get("/"); self.screenshot("29-home-1366x768", True)
        self.management_and_session_checks()
        write_json(self.folder / "gallery.json", self.gallery)

    def management_and_session_checks(self):
        """额外UI管理及真实闲置等待，不混入原56例统计。"""
        operations = []
        self.logout(); self.login(admin=True)
        self.get("/admin/categories/new")
        self.fill({"name": "后台新建社区支持"}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/services")
        with self.sessions() as session:
            category_id = session.scalar(select(ServiceCategory.id).where(ServiceCategory.name == "后台新建社区支持"))
            assert category_id
        operations.append({"operation": "category_create", "database_verified": True})
        self.get("/admin/services/new")
        self.fill({"category_id": category_id, "name": "邻里整理示例", "description": "后台页面真实创建的合成服务。", "active": True}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/services")
        with self.sessions() as session:
            service_id = session.scalar(select(ServiceItem.id).where(ServiceItem.name == "邻里整理示例"))
            assert service_id
        operations.append({"operation": "service_create", "database_verified": True})
        self.get("/admin/slots/new")
        start, end = (NOW+timedelta(hours=5)).astimezone(SH), (NOW+timedelta(hours=6)).astimezone(SH)
        self.fill({"service_id": service_id, "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "ends_at": end.strftime("%Y-%m-%dT%H:%M"), "capacity": "2", "active": True}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/slots")
        with self.sessions() as session:
            row = session.scalar(select(BookingSlot).where(BookingSlot.service_id == service_id))
            assert row and row.starts_at == (NOW+timedelta(hours=5)).replace(tzinfo=None)
            slot_id = row.id
        operations.append({"operation": "slot_create_shanghai_to_utc", "database_verified": True})
        self.get(f"/admin/slots/{slot_id}/edit")
        self.fill({"capacity": "1", "active": False}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/slots")
        with self.sessions() as session:
            row = session.get(BookingSlot, slot_id)
            assert row.capacity == 1 and not row.active
        operations.append({"operation": "slot_capacity_and_disable", "database_verified": True})
        self.get(f"/admin/services/{service_id}/edit")
        self.fill({"active": False}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/services")
        with self.sessions() as session:
            assert not session.get(ServiceItem, service_id).active
        operations.append({"operation": "service_downlist", "database_verified": True})
        self.get("/admin/announcements/new")
        self.fill({"title": "后台公告操作示例", "content": "草稿经审核后发布。", "published": False}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/announcements")
        with self.sessions() as session:
            row = session.scalar(select(Announcement).where(Announcement.title == "后台公告操作示例"))
            assert row and not row.published
            announcement_id = row.id
        self.get(f"/announcements/{announcement_id}")
        assert "没有找到" in self.driver.find_element(By.TAG_NAME, "main").text
        self.get(f"/admin/announcements/{announcement_id}/edit")
        self.fill({"published": True}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/announcements")
        self.get(f"/announcements/{announcement_id}")
        assert "草稿经审核后发布" in self.driver.find_element(By.TAG_NAME, "main").text
        self.get(f"/admin/announcements/{announcement_id}/edit")
        self.fill({"published": False}); self.click_submit()
        self.wait.until(lambda d: urlsplit(d.current_url).path == "/admin/announcements")
        with self.sessions() as session:
            assert not session.get(Announcement, announcement_id).published
        operations.append({"operation": "announcement_draft_publish_downlist", "database_verified": True})
        self.get("/admin/users")
        for target in ("0", "1"):
            selector = f'form[action="/admin/users/{self.ids["other"]}/active"] button'
            self.driver.find_element(By.CSS_SELECTOR, selector).click(); self.driver.switch_to.alert.accept()
            self.wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, selector) and d.find_element(By.CSS_SELECTOR, f'form[action="/admin/users/{self.ids["other"]}/active"] input[name=active]').get_attribute("value") != target)
            with self.sessions() as session:
                assert session.get(User, self.ids["other"]).active == (target == "1")
        operations.append({"operation": "user_disable_restore", "database_verified": True})
        # Real waiting with the production monotonic clock; only the test timeout is shortened.
        self.app.config["IDLE_TIMEOUT_SECONDS"] = 2
        self.get("/auth/profile")
        start_clock = time.monotonic()
        time.sleep(2.2)
        self.get("/bookings")
        waited = time.monotonic()-start_clock
        assert urlsplit(self.driver.current_url).path == "/auth/login"
        assert "长时间未操作" in self.driver.find_element(By.TAG_NAME, "main").text
        operations.append({"operation": "real_server_idle_expiry", "test_timeout_seconds": 2, "waited_seconds": waited,
                           "final_path": "/auth/login", "cookie_expiry_not_changed": True, "passed": True})
        self.app.config["IDLE_TIMEOUT_SECONDS"] = 1800
        self.screenshot("30-real-idle-expiry", True)
        for value in ("//[", "//[::1"):
            self.get("/auth/login?next="+quote(value, safe=""))
            self.fill({"username": "resident_demo", "password": TEST_PASSWORD}); self.click_submit()
            self.wait.until(lambda d: urlsplit(d.current_url).path == "/")
            operations.append({"operation": "malformed_login_next", "input": value, "result_path": "/", "passed": True})
            self.logout()
        write_json(self.folder / "extra-ui-operations.json", {"operations": operations, "upstream_http": list(self.proxy.records)})

    def render_diagrams(self):
        records = []
        for name, width, height in (("lab04-user-flow", 1120, 1200), ("lab04-admin-flow", 1120, 1110), ("lab04-pages", 1440, 1110)):
            self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
            source = ROOT / f"docs/diagrams/{name}.svg"
            self.driver.get(source.as_uri())
            assert self.driver.find_elements(By.TAG_NAME, "svg")
            target = ROOT / f"docs/diagrams/{name}.png"
            self.driver.save_screenshot(str(target))
            records.append({"source": source.relative_to(ROOT).as_posix(), "image": target.relative_to(ROOT).as_posix(), "viewport": [width,height],
                            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "image_sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
        write_json(self.folder / "diagram-render.json", records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="逗号分隔的原用例ID，空=全部56例")
    parser.add_argument("--gallery", action="store_true")
    args = parser.parse_args()
    stamp = datetime.now(SH).strftime("%Y%m%d-%H%M%S-%f")
    folder = ROOT / "evidence/construction/lab04/browser" / stamp
    folder.mkdir(parents=True)
    before = development_counts()
    cases = list(csv.DictReader((ROOT / "docs/lab02-web-blackbox-design.csv").open(encoding="utf-8-sig", newline="")))
    runner_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    design_hash = hashlib.sha256((ROOT / "docs/lab02-web-blackbox-design.csv").read_bytes()).hexdigest()
    if args.only:
        cases = [case for case in cases if case["case_id"] in args.only.split(",")]
    source_hashes = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in (ROOT / "app").rglob("*") if path.is_file() and "__pycache__" not in path.parts}
    run = None
    results, gallery_error = [], None
    try:
        run = BrowserRun(folder)
        version = run.driver.capabilities.get("browserVersion")
        identity = run.identity
        for case in cases:
            results.append(run.execute(case))
        if args.gallery:
            try:
                run.acceptance_gallery()
                run.render_diagrams()
            except Exception as error:
                gallery_error = {"type": type(error).__name__, "error": str(error)[:2000]}
                run.screenshot("gallery-failure")
    finally:
        if run:
            run.close()
    after = development_counts()
    summary = {"recorded_at": datetime.now(SH).isoformat(), "parent_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
               "source_sha256": source_hashes, "runner_sha256": runner_hash, "design_sha256": design_hash,
               "browser": "Chrome", "browser_version": version, "database_identity": identity,
               "total": len(results), "passed": sum(row["status"] == "passed" for row in results), "failed": sum(row["status"] == "failed" for row in results),
               "gallery_requested": args.gallery, "gallery_error": gallery_error, "development_before": before, "development_after": after,
               "development_counts_unchanged": before == after,
               "cases": [{"case_id": row["case_id"], "status": row["status"], "evidence": row["case_id"]+".json"} for row in results]}
    write_json(folder / "summary.json", summary)
    print(json.dumps({key: summary[key] for key in ("total", "passed", "failed", "gallery_error", "development_counts_unchanged")}, ensure_ascii=False))
    print("Evidence:", folder.relative_to(ROOT))
    return 0 if summary["failed"] == 0 and not gallery_error and before == after else 1


if __name__ == "__main__":
    logging.getLogger("waitress").setLevel(logging.ERROR)
    raise SystemExit(main())
