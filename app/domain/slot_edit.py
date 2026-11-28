"""管理时段变更值对象；只持有普通数据，不持有ORM或事务。"""
from dataclasses import dataclass
from datetime import datetime, timezone

from app.domain.booking import RuleViolation, count_occupied


def utc_naive(value):
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise RuleViolation("INVALID_TIME")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


@dataclass(frozen=True)
class SlotUpdate:
    service_id: int
    starts_at: datetime
    ends_at: datetime
    capacity: int
    active: bool

    @classmethod
    def from_input(cls, service_id, starts_at, ends_at, capacity, active):
        if type(capacity) is not int or capacity < 0 or type(active) is not bool:
            raise RuleViolation("INVALID_CAPACITY")
        start, end = utc_naive(starts_at), utc_naive(ends_at)
        if start >= end:
            raise RuleViolation("INVALID_TIME_RANGE")
        return cls(service_id, start, end, capacity, active)

    def validate_existing(self, slot_id, service_id, starts_at, ends_at, reservations):
        if reservations and (service_id != self.service_id or starts_at != self.starts_at or ends_at != self.ends_at):
            raise RuleViolation("SLOT_HAS_HISTORY")
        consumed = count_occupied(reservations, slot_id) if slot_id else 0
        if self.capacity < consumed:
            raise RuleViolation("CAPACITY_BELOW_OCCUPIED")
