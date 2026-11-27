"""预约核心规则的可导入接口。Red阶段尚未实现业务行为。"""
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


def validate_capacity(capacity, occupied):
    """返回提交前剩余容量；无空位或非法容量抛RuleViolation。"""
    raise NotImplementedError("capacity behavior not implemented yet")


def count_occupied(records, slot_id):
    """计算待处理、已确认、已完成的消耗名额。"""
    raise NotImplementedError("occupancy behavior not implemented yet")


def validate_booking(actor, service, slot, contact, records, now):
    """无副作用地校验预约，返回一个名额的决策，不写数据库。"""
    raise NotImplementedError("booking behavior not implemented yet")


def validate_transition(reservation, target, actor, slot, now):
    """校验状态变更并返回效果要求，实际持久化和邀请在后续事务实现。"""
    raise NotImplementedError("transition behavior not implemented yet")
