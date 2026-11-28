"""管理操作的事务边界；预约状态始终交给BookingService。"""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.domain.booking import RuleViolation, count_occupied
from app.models import Announcement, BookingRecord, BookingSlot, ServiceCategory, ServiceItem, User
from app.services.booking import lock_users, record_snapshot, require_user


def require_admin(session, actor_id):
    actor = require_user(session, actor_id)
    if actor.role != "admin":
        raise RuleViolation("FORBIDDEN")
    lock_users(session, [actor_id])
    actor = require_user(session, actor_id)
    if actor.role != "admin":
        raise RuleViolation("FORBIDDEN")
    return actor


def utc_naive(value):
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise RuleViolation("INVALID_TIME")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


class AdminService:
    def __init__(self, sessions):
        self.sessions = sessions

    def set_user_active(self, actor_id, user_id, active):
        if type(active) is not bool:
            raise RuleViolation("INVALID_INPUT")
        with self.sessions.begin() as session:
            require_user(session, actor_id)
            lock_users(session, [actor_id, user_id])
            actor = require_user(session, actor_id)
            if actor.role != "admin":
                raise RuleViolation("FORBIDDEN")
            user = session.get(User, user_id)
            if user is None:
                raise RuleViolation("USER_NOT_FOUND")
            if user_id == actor_id and not active:
                raise RuleViolation("CANNOT_DISABLE_SELF")
            user.active = active

    def save_category(self, actor_id, name, category_id=None):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
            raise RuleViolation("INVALID_INPUT")
        try:
            with self.sessions.begin() as session:
                require_admin(session, actor_id)
                category = session.get(ServiceCategory, category_id) if category_id else ServiceCategory()
                if category is None:
                    raise RuleViolation("RESOURCE_NOT_FOUND")
                category.name = name.strip()
                session.add(category)
                session.flush()
                return category.id
        except IntegrityError:
            raise RuleViolation("DUPLICATE_CATEGORY") from None

    def save_service(self, actor_id, category_id, name, description, active, service_id=None):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100 or not isinstance(description, str) or type(active) is not bool:
            raise RuleViolation("INVALID_INPUT")
        with self.sessions.begin() as session:
            require_admin(session, actor_id)
            if session.get(ServiceCategory, category_id) is None:
                raise RuleViolation("RESOURCE_NOT_FOUND")
            service = session.scalar(select(ServiceItem).where(ServiceItem.id == service_id).with_for_update()) if service_id else ServiceItem()
            if service is None:
                raise RuleViolation("SERVICE_UNAVAILABLE")
            service.category_id, service.name, service.description, service.active = category_id, name.strip(), description.strip(), active
            session.add(service)
            session.flush()
            return service.id

    def save_slot(self, actor_id, service_id, starts_at, ends_at, capacity, active, slot_id=None):
        if type(capacity) is not int or capacity < 0 or type(active) is not bool:
            raise RuleViolation("INVALID_CAPACITY")
        start, end = utc_naive(starts_at), utc_naive(ends_at)
        if start >= end:
            raise RuleViolation("INVALID_TIME_RANGE")
        try:
            with self.sessions.begin() as session:
                require_admin(session, actor_id)
                original = session.get(BookingSlot, slot_id) if slot_id else None
                if slot_id and original is None:
                    raise RuleViolation("SLOT_UNAVAILABLE")
                old_service_id = original.service_id if original else service_id
                for identity in sorted({old_service_id, service_id}):
                    if session.scalar(select(ServiceItem).where(ServiceItem.id == identity).with_for_update()) is None:
                        raise RuleViolation("SERVICE_UNAVAILABLE")
                slot = session.scalar(select(BookingSlot).where(BookingSlot.id == slot_id).with_for_update().execution_options(populate_existing=True)) if slot_id else BookingSlot()
                if slot_id and slot.service_id != old_service_id:
                    raise RuleViolation("CONCURRENT_UPDATE")
                records = session.scalars(select(BookingRecord).where(BookingRecord.slot_id == slot_id)).all() if slot_id else []
                if records and (slot.service_id != service_id or slot.starts_at != start or slot.ends_at != end):
                    raise RuleViolation("SLOT_HAS_HISTORY")
                consumed = count_occupied(tuple(record_snapshot(row) for row in records), slot_id) if slot_id else 0
                if capacity < consumed:
                    raise RuleViolation("CAPACITY_BELOW_OCCUPIED")
                slot.service_id, slot.starts_at, slot.ends_at = service_id, start, end
                slot.capacity, slot.active = capacity, active
                session.add(slot)
                session.flush()
                return slot.id
        except IntegrityError:
            raise RuleViolation("DUPLICATE_SLOT") from None

    def save_announcement(self, actor_id, title, content, published, announcement_id=None):
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 160 or not isinstance(content, str) or not content.strip() or type(published) is not bool:
            raise RuleViolation("INVALID_INPUT")
        with self.sessions.begin() as session:
            require_admin(session, actor_id)
            item = session.scalar(select(Announcement).where(Announcement.id == announcement_id).with_for_update()) if announcement_id else Announcement()
            if item is None:
                raise RuleViolation("RESOURCE_NOT_FOUND")
            item.title, item.content, item.published = title.strip(), content.strip(), published
            session.add(item)
            session.flush()
            return item.id
