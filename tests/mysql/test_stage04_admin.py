"""新增管理操作复用用户→服务→时段锁顺序，真实MySQL不变量验证。"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import DBAPIError

from app.domain.booking import Contact, RuleViolation, Status
from app.models import Announcement, BookingRecord, BookingSlot, ServiceCategory, ServiceItem, User
from app.services.admin import AdminService
from app.services.booking import BookingService

pytestmark = pytest.mark.mysql
CONTACT = Contact("测试住户", "13800138000")


def add(sessions, seeded):
    return BookingService(sessions).create(seeded["users"][0], seeded["service"], seeded["slot"], CONTACT, "management_request01", seeded["now"])


def test_admin_catalog_announcement_lifecycle_and_permission(sessions, seeded):
    admin = AdminService(sessions)
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        admin.save_category(seeded["users"][0], "越权分类")
    category = admin.save_category(seeded["admin"], "便民新分类")
    admin.save_category(seeded["admin"], "便民更新分类", category)
    with pytest.raises(RuleViolation, match="DUPLICATE_CATEGORY"):
        admin.save_category(seeded["admin"], "便民更新分类")
    service = admin.save_service(seeded["admin"], category, "测试新服务", "社区服务说明", True)
    slot = admin.save_slot(seeded["admin"], service, seeded["start"], seeded["start"]+timedelta(hours=1), 0, True)
    admin.save_slot(seeded["admin"], service, seeded["start"]+timedelta(hours=1), seeded["start"]+timedelta(hours=2), 3, False, slot)
    announcement = admin.save_announcement(seeded["admin"], "测试公告", "正文", False)
    admin.save_announcement(seeded["admin"], "测试公告已发布", "更新正文", True, announcement)
    admin.save_service(seeded["admin"], category, "测试新服务", "更新说明", False, service)
    with sessions() as session:
        assert session.get(ServiceCategory, category).name == "便民更新分类"
        assert session.get(ServiceItem, service).active is False
        assert session.get(BookingSlot, slot).capacity == 3
        assert session.get(Announcement, announcement).published is True
        assert session.scalar(select(func.count()).select_from(BookingRecord)) == 0


def test_completed_capacity_history_immutable_and_deactivation(sessions, seeded):
    booking = add(sessions, seeded)
    service = BookingService(sessions)
    service.transition(seeded["admin"], booking.booking_id, Status.CONFIRMED, seeded["now"])
    service.transition(seeded["admin"], booking.booking_id, Status.COMPLETED, seeded["start"])
    admin = AdminService(sessions)
    def save(**changes):
        data = dict(actor_id=seeded["admin"], service_id=seeded["service"], starts_at=seeded["start"], ends_at=seeded["start"]+timedelta(hours=1), capacity=1, active=False, slot_id=seeded["slot"])
        return admin.save_slot(**(data | changes))
    with pytest.raises(RuleViolation, match="CAPACITY_BELOW_OCCUPIED"):
        save(capacity=0)
    with pytest.raises(RuleViolation, match="SLOT_HAS_HISTORY"):
        save(starts_at=seeded["start"]+timedelta(minutes=1))
    save()
    with sessions() as session:
        row = session.get(BookingSlot, seeded["slot"])
        assert row.capacity == 1 and not row.active
        assert session.get(BookingRecord, booking.booking_id).status == "completed"


def test_downlisted_service_preserves_existing_cancellation(sessions, seeded):
    booking = add(sessions, seeded)
    with sessions() as session:
        row = session.get(ServiceItem, seeded["service"])
        category_id, name = row.category_id, row.name
    AdminService(sessions).save_service(seeded["admin"], category_id, name, "已下架", False, seeded["service"])
    with pytest.raises(RuleViolation, match="SERVICE_UNAVAILABLE"):
        BookingService(sessions).create(seeded["users"][1], seeded["service"], seeded["slot"], CONTACT, "downlisted_request01", seeded["now"])
    BookingService(sessions).transition(seeded["users"][0], booking.booking_id, Status.CANCELLED, seeded["now"])
    with sessions() as session:
        row = session.get(BookingRecord, booking.booking_id)
        assert row.status == "cancelled" and row.active_user_id is None


@pytest.mark.parametrize("change,code", [(dict(capacity=-1), "INVALID_CAPACITY"), (dict(capacity=True), "INVALID_CAPACITY"),
                                       (dict(starts_at=None), "INVALID_TIME"), (dict(ends_at=None), "INVALID_TIME")])
def test_invalid_management_inputs_rollback(sessions, seeded, change, code):
    args = dict(actor_id=seeded["admin"], service_id=seeded["service"], starts_at=seeded["start"], ends_at=seeded["start"]+timedelta(hours=1), capacity=1, active=True)
    with pytest.raises(RuleViolation, match=code):
        AdminService(sessions).save_slot(**(args | change))
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(BookingSlot)) == 1


def test_administrator_cannot_disable_self_or_bypass_role(sessions, seeded):
    admin = AdminService(sessions)
    with pytest.raises(RuleViolation, match="CANNOT_DISABLE_SELF"):
        admin.set_user_active(seeded["admin"], seeded["admin"], False)
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        admin.set_user_active(seeded["users"][0], seeded["users"][1], False)
    with sessions() as session:
        assert session.get(User, seeded["admin"]).active
        assert session.get(User, seeded["users"][1]).active


@pytest.mark.parametrize("scenario", ["reduce_capacity_vs_create", "disable_slot_vs_create"])
def test_overlapping_management_and_booking(mysql_engine, sessions, seeded, scenario):
    gate = threading.Barrier(3)
    observations, outcomes = {}, {}
    thread_ids = set()

    def before_execute(connection, cursor, statement, parameters, context, executemany):
        ident = threading.get_ident()
        if ident not in thread_ids or "FOR UPDATE" not in statement or "users" not in statement:
            return
        if ident in observations:
            return
        observations[ident] = {"connection_id": connection.connection.driver_connection.thread_id(), "transaction_ready": time.monotonic()}
        gate.wait(timeout=12)

    def worker(index):
        ident = threading.get_ident()
        thread_ids.add(ident)
        try:
            if index == 0:
                AdminService(sessions).save_slot(seeded["admin"], seeded["service"], seeded["start"], seeded["start"]+timedelta(hours=1),
                                                 0 if scenario == "reduce_capacity_vs_create" else 2, scenario == "reduce_capacity_vs_create", seeded["slot"])
            else:
                BookingService(sessions).create(seeded["users"][0], seeded["service"], seeded["slot"], CONTACT, "admin_parallel_create", seeded["now"])
            outcomes[index] = {"kind": "success"}
        except RuleViolation as error:
            outcomes[index] = {"kind": "business_rejection", "code": error.code}
        except DBAPIError as error:
            outcomes[index] = {"kind": "database_error", "type": type(error).__name__}
        except Exception as error:
            outcomes[index] = {"kind": "system_error", "type": type(error).__name__}
        finally:
            observations.setdefault(ident, {})["finished"] = time.monotonic()

    event.listen(mysql_engine, "before_cursor_execute", before_execute)
    try:
        with sessions.begin() as holder:
            holder_id = holder.scalar(text("SELECT CONNECTION_ID()"))
            holder.scalar(select(BookingSlot).where(BookingSlot.id == seeded["slot"]).with_for_update())
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(worker, index) for index in range(2)]
                gate.wait(timeout=12)
                time.sleep(.2)
                holder.commit()
                for future in futures:
                    future.result(timeout=25)
    finally:
        event.remove(mysql_engine, "before_cursor_execute", before_execute)
    with sessions() as session:
        slot = session.get(BookingSlot, seeded["slot"])
        occupied = session.scalar(select(func.count()).select_from(BookingRecord).where(BookingRecord.active_user_id.is_not(None)))
        final = {"capacity": slot.capacity, "active": slot.active, "occupied": occupied,
                 "total_records": session.scalar(select(func.count()).select_from(BookingRecord))}
    overlap = max(item["transaction_ready"] for item in observations.values()) < min(item["finished"] for item in observations.values())
    proof = {"scenario": scenario, "holder_connection": holder_id, "transactions": list(observations.values()), "outcomes": outcomes, "overlap": overlap, "final": final}
    folder = os.getenv("STAGE04_EVIDENCE_DIR")
    if folder:
        target = Path(folder) / f"management-{scenario}.json"
        target.write_text(json.dumps(proof, indent=2), encoding="utf-8")
    assert len({holder_id, *(item["connection_id"] for item in observations.values())}) == 3
    assert overlap and all(item["kind"] in {"success", "business_rejection"} for item in outcomes.values())
    assert final["occupied"] <= final["capacity"] and final["total_records"] <= 1
    if scenario == "reduce_capacity_vs_create":
        assert sorted(item["kind"] for item in outcomes.values()) == ["business_rejection", "success"]
    else:
        assert final["active"] is False
