"""独立事务调用现有领域规则；用户升序→服务(创建时)→时段→预约/邀请。"""
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import timezone

from sqlalchemy import select

from app.domain.booking import (
    Actor, Contact, Reservation, Role, RuleViolation, Service, Status, TimeSlot,
    validate_booking, validate_contact, validate_transition,
)
from app.models import BookingRecord, BookingSlot, Review, ReviewInvitation, ServiceItem, User
from app.repositories.data import BookingRepository


@dataclass(frozen=True)
class BookingResult:
    booking_id: int
    user_id: int
    slot_id: int
    status: str
    replayed: bool = False


def aware_utc(value):
    return value.replace(tzinfo=timezone.utc)


def slot_snapshot(slot):
    if slot is None:
        return None
    return TimeSlot(slot.id, slot.service_id, aware_utc(slot.starts_at), aware_utc(slot.ends_at), slot.capacity, slot.active)


def record_snapshot(record):
    return Reservation(record.id, record.user_id, record.slot_id, Status(record.status))


def result(record, replayed=False):
    return BookingResult(record.id, record.user_id, record.slot_id, record.status, replayed)


def require_user(session, user_id):
    if user_id is None:
        raise RuleViolation("LOGIN_REQUIRED")
    if type(user_id) is not int or user_id <= 0:
        raise RuleViolation("INVALID_ACTOR")
    user = session.get(User, user_id)
    if user is None:
        raise RuleViolation("USER_NOT_FOUND")
    if not user.active:
        raise RuleViolation("ACCOUNT_DISABLED")
    return user


def lock_users(session, user_ids):
    if any(type(user_id) is not int or user_id <= 0 for user_id in user_ids):
        raise RuleViolation("INVALID_ACTOR")
    for user_id in sorted(set(user_ids)):
        session.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))


class BookingService:
    def __init__(self, sessions, checkpoint=None):
        self.sessions = sessions
        # 仅供受信任的Python调用方注入故障/观测；不接收HTTP参数。
        self.checkpoint = checkpoint

    def hook(self, name, session):
        if self.checkpoint:
            self.checkpoint(name, session)

    def create(self, actor_id, service_id, slot_id, contact, request_key, now):
        if not isinstance(request_key, str) or re.fullmatch(r"[A-Za-z0-9_-]{8,64}", request_key) is None:
            raise RuleViolation("INVALID_REQUEST_KEY")
        if not isinstance(contact, Contact):
            raise RuleViolation("CONTACT_REQUIRED")
        validate_contact(contact)
        if type(service_id) is not int or service_id <= 0:
            raise RuleViolation("SERVICE_UNAVAILABLE")
        if type(slot_id) is not int or slot_id <= 0:
            raise RuleViolation("SLOT_UNAVAILABLE")
        # 规范化字符串不替代领域校验；非法类型交由领域规则拒绝。
        payload = {"service_id": service_id, "slot_id": slot_id,
                   "contact": {field: value.strip() if isinstance(value, str) else value
                               for field, value in (("name", contact.name), ("phone", contact.phone), ("notes", contact.notes))}}
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        with self.sessions.begin() as session:
            require_user(session, actor_id)
            self.hook("before_locks", session)
            lock_users(session, [actor_id])
            user = require_user(session, actor_id)
            repository = BookingRepository(session)
            previous = repository.by_request(actor_id, request_key)
            if previous:
                if previous.request_hash != fingerprint:
                    raise RuleViolation("IDEMPOTENCY_CONFLICT")
                return result(previous, replayed=True)
            service = session.scalar(select(ServiceItem).where(ServiceItem.id == service_id).with_for_update(read=True))
            slot = session.scalar(select(BookingSlot).where(BookingSlot.id == slot_id).with_for_update())
            self.hook("after_slot_lock", session)
            records = repository.records_for_slot(slot_id)
            validate_booking(Actor(user.id, Role(user.role), user.active),
                             Service(service.id, service.active) if service else None,
                             slot_snapshot(slot), contact, tuple(record_snapshot(row) for row in records), now)
            record = repository.add(user_id=user.id, slot_id=slot.id, status=Status.PENDING.value,
                                    contact_name=contact.name.strip(), contact_phone=contact.phone.strip(), notes=contact.notes.strip(),
                                    request_key=request_key, request_hash=fingerprint)
            self.hook("after_booking_flush", session)
            return result(record)

    def transition(self, actor_id, booking_id, target, now):
        with self.sessions.begin() as session:
            require_user(session, actor_id)
            original = session.get(BookingRecord, booking_id)
            if original is None:
                raise RuleViolation("BOOKING_NOT_FOUND")
            owner_id, slot_id = original.user_id, original.slot_id
            self.hook("before_locks", session)
            lock_users(session, [actor_id, owner_id])
            user = require_user(session, actor_id)
            slot = session.scalar(select(BookingSlot).where(BookingSlot.id == slot_id).with_for_update())
            record = session.scalar(select(BookingRecord).where(BookingRecord.id == booking_id).with_for_update().execution_options(populate_existing=True))
            self.hook("after_slot_lock", session)
            decision = validate_transition(record_snapshot(record), target, Actor(user.id, Role(user.role), user.active), slot_snapshot(slot), now)
            record.status = decision.status.value
            session.flush()
            self.hook("after_status_flush", session)
            if decision.requires_review_invitation:
                session.add(ReviewInvitation(booking_id=record.id))
                session.flush()
                self.hook("after_invitation_flush", session)
            return result(record)

    def get(self, actor_id, booking_id):
        with self.sessions.begin() as session:
            user = require_user(session, actor_id)
            record = session.get(BookingRecord, booking_id)
            if record is None:
                raise RuleViolation("BOOKING_NOT_FOUND")
            if user.role != Role.ADMIN.value and record.user_id != user.id:
                raise RuleViolation("FORBIDDEN")
            return result(record)


class ReviewService:
    def __init__(self, sessions):
        self.sessions = sessions

    def submit(self, actor_id, invitation_id, score, content=""):
        if type(score) is not int or not 1 <= score <= 5:
            raise RuleViolation("INVALID_SCORE")
        if not isinstance(content, str) or len(content.strip()) > 500 or any(ord(char) < 32 or ord(char) == 127 for char in content):
            raise RuleViolation("INVALID_REVIEW_TEXT")
        with self.sessions.begin() as session:
            require_user(session, actor_id)
            invitation = session.get(ReviewInvitation, invitation_id)
            if invitation is None:
                raise RuleViolation("INVITATION_NOT_FOUND")
            record = invitation.booking
            if record.user_id != actor_id:
                raise RuleViolation("FORBIDDEN")
            lock_users(session, [actor_id])
            session.scalar(select(BookingSlot).where(BookingSlot.id == record.slot_id).with_for_update())
            record = session.scalar(select(BookingRecord).where(BookingRecord.id == record.id).with_for_update().execution_options(populate_existing=True))
            invitation = session.scalar(select(ReviewInvitation).where(ReviewInvitation.id == invitation_id).with_for_update())
            require_user(session, actor_id)
            if record.status != Status.COMPLETED.value:
                raise RuleViolation("BOOKING_NOT_COMPLETED")
            if session.scalar(select(Review.id).where(Review.invitation_id == invitation_id)):
                raise RuleViolation("ALREADY_REVIEWED")
            review = Review(invitation_id=invitation.id, score=score, content=content.strip())
            session.add(review)
            session.flush()
            return review.id
