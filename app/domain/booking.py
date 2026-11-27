"""无数据库、无Flask上下文、无副作用的预约规则。调用方负责事务和幂等。"""
import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Role(str, Enum):
    USER = "user"
    ADMIN = "admin"


class Status(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class RuleViolation(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Actor:
    user_id: int
    role: Role = Role.USER
    active: bool = True


@dataclass(frozen=True)
class Service:
    service_id: int
    active: bool = True


@dataclass(frozen=True)
class TimeSlot:
    slot_id: int
    service_id: int
    starts_at: datetime
    ends_at: datetime
    capacity: int
    active: bool = True


@dataclass(frozen=True)
class Reservation:
    reservation_id: int
    user_id: int
    slot_id: int
    status: Status = Status.PENDING


@dataclass(frozen=True)
class Contact:
    name: str
    phone: str
    notes: str = ""


@dataclass(frozen=True)
class BookingDecision:
    user_id: int
    slot_id: int
    occupied_before: int
    remaining_after: int


@dataclass(frozen=True)
class TransitionDecision:
    status: Status
    requires_review_invitation: bool
    capacity_released: bool


CONSUMING_STATUSES = frozenset({Status.PENDING, Status.CONFIRMED, Status.COMPLETED})
ADMIN_TRANSITIONS = {
    Status.PENDING: frozenset({Status.CONFIRMED, Status.REJECTED}),
    Status.CONFIRMED: frozenset({Status.COMPLETED, Status.CANCELLED}),
    Status.COMPLETED: frozenset(),
    Status.CANCELLED: frozenset(),
    Status.REJECTED: frozenset(),
}


def _nonnegative_integer(value):
    # bool在Python中是int的子类，但不是业务上的合法容量/数量。
    return type(value) is int and value >= 0


def _positive_id(value):
    return type(value) is int and value > 0


def _validate_actor(actor):
    if actor is None:
        raise RuleViolation("LOGIN_REQUIRED")
    if not isinstance(actor, Actor) or not _positive_id(actor.user_id) or not isinstance(actor.role, Role):
        raise RuleViolation("INVALID_ACTOR")
    if actor.active is not True:
        raise RuleViolation("ACCOUNT_DISABLED")


def _snapshot(records):
    if not isinstance(records, (tuple, list)):
        raise RuleViolation("INVALID_RECORDS")
    result = tuple(records)
    seen = set()
    for record in result:
        if (not isinstance(record, Reservation) or not isinstance(record.status, Status)
                or not all(_positive_id(value) for value in (record.reservation_id, record.user_id, record.slot_id))
                or record.reservation_id in seen):
            raise RuleViolation("INVALID_RECORDS")
        seen.add(record.reservation_id)
    return result


def _validate_time_context(slot, now):
    if not isinstance(slot, TimeSlot) or not _positive_id(slot.slot_id) or not _positive_id(slot.service_id):
        raise RuleViolation("SLOT_UNAVAILABLE")
    for value in (slot.starts_at, slot.ends_at, now):
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise RuleViolation("INVALID_TIME")
    if slot.starts_at >= slot.ends_at:
        raise RuleViolation("INVALID_TIME_RANGE")


def _validate_contact(contact):
    if not isinstance(contact, Contact) or not isinstance(contact.name, str) or not contact.name.strip():
        raise RuleViolation("CONTACT_REQUIRED")
    if not isinstance(contact.phone, str) or re.fullmatch(r"1[3-9][0-9]{9}", contact.phone.strip()) is None:
        raise RuleViolation("INVALID_PHONE")
    if not isinstance(contact.notes, str):
        raise RuleViolation("INVALID_TEXT")
    if any(ord(character) < 32 or ord(character) == 127 for character in contact.name + contact.notes):
        raise RuleViolation("INVALID_TEXT")
    if len(contact.notes.strip()) > 500:
        raise RuleViolation("NOTES_TOO_LONG")


def validate_capacity(capacity, occupied):
    """返回提交前剩余容量；无空位或非法容量抛RuleViolation。"""
    if not _nonnegative_integer(capacity):
        raise RuleViolation("INVALID_CAPACITY")
    if not _nonnegative_integer(occupied):
        raise RuleViolation("INVALID_OCCUPANCY")
    if occupied > capacity:
        raise RuleViolation("INCONSISTENT_CAPACITY")
    if occupied == capacity:
        raise RuleViolation("SLOT_FULL")
    return capacity - occupied


def count_occupied(records, slot_id):
    """计算待处理、已确认、已完成的消耗名额。"""
    if not _positive_id(slot_id):
        raise RuleViolation("SLOT_UNAVAILABLE")
    snapshot = _snapshot(records)
    return _count_validated_snapshot(snapshot, slot_id)


def _count_validated_snapshot(snapshot, slot_id):
    """只接收已经验证的快照，避免组合规则重复扫描校验同一批记录。"""
    return sum(record.slot_id == slot_id and record.status in CONSUMING_STATUSES for record in snapshot)


def validate_booking(actor, service, slot, contact, records, now):
    """无副作用地校验预约，返回一个名额的决策，不写数据库。"""
    _validate_actor(actor)
    if not isinstance(service, Service) or not _positive_id(service.service_id) or service.active is not True:
        raise RuleViolation("SERVICE_UNAVAILABLE")
    if not isinstance(slot, TimeSlot) or slot.active is not True:
        raise RuleViolation("SLOT_UNAVAILABLE")
    _validate_time_context(slot, now)
    if slot.service_id != service.service_id:
        raise RuleViolation("SLOT_SERVICE_MISMATCH")
    if now >= slot.starts_at:
        raise RuleViolation("SLOT_STARTED")
    _validate_contact(contact)
    snapshot = _snapshot(records)
    occupied = _count_validated_snapshot(snapshot, slot.slot_id)
    remaining = validate_capacity(slot.capacity, occupied)
    if any(record.user_id == actor.user_id and record.slot_id == slot.slot_id
           and record.status in CONSUMING_STATUSES for record in snapshot):
        raise RuleViolation("DUPLICATE_BOOKING")
    return BookingDecision(actor.user_id, slot.slot_id, occupied, remaining - 1)


def validate_transition(reservation, target, actor, slot, now):
    """校验状态变更并返回效果要求，实际持久化和邀请在后续事务实现。"""
    _validate_actor(actor)
    _snapshot((reservation,))
    _validate_time_context(slot, now)
    if reservation.slot_id != slot.slot_id:
        raise RuleViolation("SLOT_RECORD_MISMATCH")
    if not isinstance(target, Status):
        raise RuleViolation("INVALID_TRANSITION")
    if actor.role == Role.USER:
        if actor.user_id != reservation.user_id or target != Status.CANCELLED:
            raise RuleViolation("FORBIDDEN")
        if reservation.status not in {Status.PENDING, Status.CONFIRMED}:
            raise RuleViolation("INVALID_TRANSITION")
        if now >= slot.starts_at:
            raise RuleViolation("CANCELLATION_CLOSED")
    else:
        if target not in ADMIN_TRANSITIONS[reservation.status]:
            raise RuleViolation("INVALID_TRANSITION")
        if target == Status.COMPLETED and now < slot.starts_at:
            raise RuleViolation("TOO_EARLY_TO_COMPLETE")
    return TransitionDecision(
        target,
        requires_review_invitation=target == Status.COMPLETED,
        capacity_released=reservation.status in CONSUMING_STATUSES and target not in CONSUMING_STATUSES,
    )
