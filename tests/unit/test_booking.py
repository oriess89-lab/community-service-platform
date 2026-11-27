from dataclasses import replace
from datetime import timedelta

import pytest

from app.domain.booking import (
    Actor, Contact, Reservation, Role, RuleViolation, Service, Status, TimeSlot,
    count_occupied, validate_booking, validate_capacity, validate_transition,
)
from tests.cases.booking_cases import BOOKING_CASES, CAPACITY_CASES, NOW


def baseline(changes=None):
    values = dict(actor=Actor(1), service=Service(1),
                  slot=TimeSlot(10, 1, NOW + timedelta(hours=1), NOW + timedelta(hours=2), 2),
                  contact=Contact("测试用户", "13800138000"), records=(), now=NOW)
    for key, value in (changes or {}).items():
        if key == "records":
            values[key] = tuple(Reservation(index, user, 10, Status(state)) for index, (user, state) in enumerate(value, 1))
        elif isinstance(value, dict):
            values[key] = replace(values[key], **value)
        else:
            values[key] = value
    return values


@pytest.mark.parametrize("case_id,description,changes,error", BOOKING_CASES, ids=[case[0] for case in BOOKING_CASES])
def test_booking_equivalence_and_boundaries(case_id, description, changes, error):
    inputs = baseline(changes)
    before = repr(inputs)
    if error:
        with pytest.raises(RuleViolation) as caught:
            validate_booking(**inputs)
        assert caught.value.code == error
    else:
        decision = validate_booking(**inputs)
        assert decision.user_id == 1 and decision.slot_id == 10
        assert decision.remaining_after >= 0
        assert decision.occupied_before + decision.remaining_after + 1 == inputs["slot"].capacity
    assert repr(inputs) == before  # 决策不得修改输入、扣减名额或伪装成写入


@pytest.mark.parametrize("case_id,capacity,occupied,expected", CAPACITY_CASES, ids=[case[0] for case in CAPACITY_CASES])
def test_capacity_contract(case_id, capacity, occupied, expected):
    if isinstance(expected, str):
        with pytest.raises(RuleViolation) as caught:
            validate_capacity(capacity, occupied)
        assert caught.value.code == expected
    else:
        assert validate_capacity(capacity, occupied) == expected


@pytest.mark.parametrize("status,expected", [(Status.PENDING, 1), (Status.CONFIRMED, 1), (Status.COMPLETED, 1),
                                           (Status.CANCELLED, 0), (Status.REJECTED, 0)])
def test_status_occupancy(status, expected):
    assert count_occupied((Reservation(1, 1, 10, status),), 10) == expected


def test_other_slot_does_not_consume_this_slot():
    assert count_occupied((Reservation(1, 1, 20, Status.COMPLETED),), 10) == 0


@pytest.mark.parametrize("records", [(Reservation(1, 1, 10, "unknown"),), (object(),), None])
def test_corrupt_snapshot_is_rejected(records):
    with pytest.raises(RuleViolation) as caught:
        count_occupied(records, 10)
    assert caught.value.code == "INVALID_RECORDS"


@pytest.mark.parametrize("source", list(Status))
@pytest.mark.parametrize("target", list(Status))
def test_admin_state_transition_matrix(source, target):
    allowed = {(Status.PENDING, Status.CONFIRMED), (Status.PENDING, Status.REJECTED),
               (Status.CONFIRMED, Status.COMPLETED), (Status.CONFIRMED, Status.CANCELLED)}
    slot = baseline()["slot"]
    record = Reservation(1, 1, 10, source)
    if (source, target) not in allowed:
        with pytest.raises(RuleViolation) as caught:
            validate_transition(record, target, Actor(2, Role.ADMIN), slot, slot.starts_at)
        assert caught.value.code == "INVALID_TRANSITION"
    else:
        decision = validate_transition(record, target, Actor(2, Role.ADMIN), slot, slot.starts_at)
        assert decision.status == target
        assert decision.requires_review_invitation == (target == Status.COMPLETED)
        assert decision.capacity_released == (target in {Status.CANCELLED, Status.REJECTED})


@pytest.mark.parametrize("source", [Status.PENDING, Status.CONFIRMED])
def test_owner_cancels_before_start(source):
    decision = validate_transition(Reservation(1, 1, 10, source), Status.CANCELLED,
                                   Actor(1), baseline()["slot"], NOW)
    assert decision.capacity_released is True and decision.requires_review_invitation is False


@pytest.mark.parametrize("delta", [timedelta(0), timedelta(microseconds=1)])
def test_user_cancellation_at_or_after_start_is_rejected(delta):
    slot = baseline()["slot"]
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 10), Status.CANCELLED, Actor(1), slot, slot.starts_at + delta)
    assert caught.value.code == "CANCELLATION_CLOSED"


def test_cancelling_someone_elses_record_is_forbidden():
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 2, 10), Status.CANCELLED, Actor(1), baseline()["slot"], NOW)
    assert caught.value.code == "FORBIDDEN"


@pytest.mark.parametrize("target", [Status.CONFIRMED, Status.COMPLETED, Status.REJECTED])
def test_user_cannot_perform_admin_transition(target):
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 10), target, Actor(1), baseline()["slot"], NOW)
    assert caught.value.code == "FORBIDDEN"


def test_completion_before_start_is_rejected():
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 10, Status.CONFIRMED), Status.COMPLETED,
                            Actor(2, Role.ADMIN), baseline()["slot"], NOW)
    assert caught.value.code == "TOO_EARLY_TO_COMPLETE"


def test_completion_keeps_capacity_consumed():
    slot = baseline()["slot"]
    before = Reservation(1, 1, 10, Status.CONFIRMED)
    decision = validate_transition(before, Status.COMPLETED, Actor(2, Role.ADMIN), slot, slot.starts_at)
    assert decision.capacity_released is False
    assert count_occupied((replace(before, status=decision.status),), 10) == 1
