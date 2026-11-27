import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.domain.booking import Contact, RuleViolation, Status
from app.models import BookingRecord, BookingSlot, ReviewInvitation
from app.services.booking import BookingService
from tests.mysql.test_persistence import CONTACT, create

pytestmark = pytest.mark.mysql


@pytest.mark.parametrize("scenario", ["last_seat", "same_user", "same_request", "conflicting_request", "complete_twice", "reject_vs_create"])
def test_real_overlapping_mysql_transactions(sessions, seeded, scenario):
    existing = None
    if scenario in {"complete_twice", "reject_vs_create"}:
        existing = create(sessions, seeded)
        if scenario == "complete_twice":
            BookingService(sessions).transition(seeded["admin"], existing.booking_id, Status.CONFIRMED, seeded["now"])
    with sessions.begin() as session:
        session.get(BookingSlot, seeded["slot"]).capacity = 1 if scenario in {"last_seat", "reject_vs_create"} else 3

    gate = threading.Barrier(3)
    observations, outcomes = {}, {}
    guard = threading.Lock()

    def worker(index):
        entry = {"worker": index, "started": time.monotonic()}

        def checkpoint(phase, session):
            if phase == "before_locks":
                entry["connection_id"] = session.scalar(text("SELECT CONNECTION_ID()"))
                entry["transaction_ready"] = time.monotonic()
                gate.wait(timeout=12)
            elif phase == "after_slot_lock":
                entry["lock_acquired"] = time.monotonic()

        try:
            service = BookingService(sessions, checkpoint=checkpoint)
            if scenario == "complete_twice":
                value = service.transition(seeded["admin"], existing.booking_id, Status.COMPLETED, seeded["start"])
            elif scenario == "reject_vs_create" and index == 0:
                value = service.transition(seeded["admin"], existing.booking_id, Status.REJECTED, seeded["now"])
            else:
                user_id = seeded["users"][index] if scenario in {"last_seat", "reject_vs_create"} else seeded["users"][0]
                key = "parallel_same" if scenario in {"same_request", "conflicting_request"} else f"parallel_{index:04d}"
                contact = Contact(f"不同参数{index}", "13800138000") if scenario == "conflicting_request" else CONTACT
                value = service.create(user_id, seeded["service"], seeded["slot"], contact, key, seeded["now"])
            outcome = {"kind": "success", **asdict(value)}
        except RuleViolation as error:
            outcome = {"kind": "business_rejection", "code": error.code}
        except DBAPIError as error:
            outcome = {"kind": "database_error", "type": type(error).__name__}
        except Exception as error:
            outcome = {"kind": "system_error", "type": type(error).__name__}
        finally:
            entry["finished"] = time.monotonic()
            with guard:
                observations[index], outcomes[index] = entry, outcome

    # 第三个独立连接先持有真实时段行锁，两个worker在事务内同步后竞争锁。
    with sessions.begin() as holder:
        holder_id = holder.scalar(text("SELECT CONNECTION_ID()"))
        holder.scalar(select(BookingSlot).where(BookingSlot.id == seeded["slot"]).with_for_update())
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker, index) for index in range(2)]
            gate.wait(timeout=12)
            time.sleep(0.25)
            holder.commit()
            for future in futures:
                future.result(timeout=25)
    with sessions.begin() as session:
        records = session.scalars(select(BookingRecord).where(BookingRecord.slot_id == seeded["slot"])).all()
        rows = [{"id": row.id, "user_id": row.user_id, "status": row.status, "active_user_id": row.active_user_id} for row in records]
        invitations = session.scalars(select(ReviewInvitation.id)).all()
        capacity = session.get(BookingSlot, seeded["slot"]).capacity
    active = [row for row in rows if row["status"] in {"pending", "confirmed", "completed"}]
    overlap = max(entry["transaction_ready"] for entry in observations.values()) < min(entry["finished"] for entry in observations.values())
    proof = {"recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(), "scenario": scenario,
             "holder_connection": holder_id, "transactions": list(observations.values()), "outcomes": list(outcomes.values()),
             "overlap_confirmed": overlap, "final_records": rows, "record_count": len(rows),
             "capacity": capacity, "consumed": len(active), "invitation_count": len(invitations)}
    folder = Path(os.getenv("STAGE03_EVIDENCE_DIR", "evidence/construction/lab03/manual")) / "concurrency"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{scenario}.json").write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding="utf-8")
    assert len({holder_id, *(entry["connection_id"] for entry in observations.values())}) == 3
    assert overlap and min(entry["finished"] - entry["transaction_ready"] for entry in observations.values()) >= 0.20
    assert len(active) <= capacity and len({row["user_id"] for row in active}) == len(active)
    assert all((row["active_user_id"] is not None) == (row["status"] in {"pending", "confirmed", "completed"}) for row in rows)
    assert all(value["kind"] in {"success", "business_rejection"} for value in outcomes.values())
    successes = [value for value in outcomes.values() if value["kind"] == "success"]
    rejections = [value["code"] for value in outcomes.values() if value["kind"] == "business_rejection"]
    if scenario == "last_seat":
        assert len(successes) == 1 and rejections == ["SLOT_FULL"] and len(rows) == 1
    elif scenario == "same_user":
        assert len(successes) == 1 and rejections == ["DUPLICATE_BOOKING"] and len(rows) == 1
    elif scenario == "same_request":
        assert len(successes) == 2 and len({value["booking_id"] for value in successes}) == 1 and len(rows) == 1
    elif scenario == "conflicting_request":
        assert len(successes) == 1 and rejections == ["IDEMPOTENCY_CONFLICT"] and len(rows) == 1
    elif scenario == "complete_twice":
        assert len(successes) == 1 and rejections == ["INVALID_TRANSITION"] and len(invitations) == 1 and len(active) == 1
    else:
        assert len(successes) in {1, 2} and all(code == "SLOT_FULL" for code in rejections)
        assert next(row for row in rows if row["id"] == existing.booking_id)["status"] == "rejected"
