"""覆盖率审查后补充已有防护分支；不是新的Red循环或产品缺陷。"""
from dataclasses import replace

import pytest

from app.domain.booking import Actor, Reservation, RuleViolation, Status, count_occupied, validate_booking, validate_transition
from tests.cases.booking_cases import NOW
from tests.unit.test_booking import baseline


def test_invalid_slot_identifier_is_rejected():
    inputs = baseline({"slot": {"slot_id": 0}})
    with pytest.raises(RuleViolation) as caught:
        validate_booking(**inputs)
    assert caught.value.code == "SLOT_UNAVAILABLE"


def test_invalid_count_target_is_rejected():
    with pytest.raises(RuleViolation) as caught:
        count_occupied((), 0)
    assert caught.value.code == "SLOT_UNAVAILABLE"


def test_transition_requires_matching_record_slot():
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 20), Status.CANCELLED, Actor(1), baseline()["slot"], NOW)
    assert caught.value.code == "SLOT_RECORD_MISMATCH"


def test_transition_rejects_untyped_target():
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 10), "cancelled", Actor(1), baseline()["slot"], NOW)
    assert caught.value.code == "INVALID_TRANSITION"


def test_owner_cannot_cancel_completed_record():
    with pytest.raises(RuleViolation) as caught:
        validate_transition(Reservation(1, 1, 10, Status.COMPLETED), Status.CANCELLED, Actor(1), baseline()["slot"], NOW)
    assert caught.value.code == "INVALID_TRANSITION"
