from datetime import timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from werkzeug.security import check_password_hash

from app.domain.booking import Contact, RuleViolation, Status
from app.models import Announcement, BookingRecord, BookingSlot, Review, ReviewInvitation, ServiceItem, User
from app.repositories.data import BookingRepository, CatalogRepository, UserRepository
from app.services.booking import BookingService, ReviewService
from app.services.users import UserService
from scripts.database_guard import validate_cleanup_target

pytestmark = pytest.mark.mysql
CONTACT = Contact("测试联系人", "13800138000", "测试备注")


def create(sessions, seeded, key="request_0001", user=None, **kwargs):
    return BookingService(sessions).create(user or seeded["users"][0], seeded["service"], seeded["slot"],
                                           kwargs.get("contact", CONTACT), key, kwargs.get("now", seeded["now"]))


def test_user_crud_hash_and_authentication(sessions):
    service = UserService(sessions)
    user_id = service.register(" Resident_01 ", "Test12345", "RESIDENT01@example.com", "13800138000")
    assert service.authenticate("RESIDENT_01", "Test12345") == user_id
    assert service.authenticate("resident_01", "wrong") is None
    assert service.authenticate(None, None) is None
    assert service.authenticate("missing", "Test12345") is None
    with sessions.begin() as session:
        user = UserRepository(session).get(user_id)
        assert user.username == "resident_01" and user.email == "resident01@example.com"
        assert user.password_hash != "Test12345" and check_password_hash(user.password_hash, "Test12345")
    service.update_profile(user_id, user_id, "new@example.com", "13900139000")
    with sessions.begin() as session:
        assert session.get(User, user_id).phone == "13900139000"


def test_trusted_admin_creation_is_atomic_and_public_registration_stays_user(sessions):
    service = UserService(sessions)
    admin_id = service.create_admin("admin_test", "Admin1234", "admin@example.com", "13800138000")
    user_id = service.register("normal_test", "Test12345", "normal@example.com", "13900139000")
    with sessions.begin() as session:
        assert session.get(User, admin_id).role == "admin"
        assert session.get(User, user_id).role == "user"
    with pytest.raises(RuleViolation, match="DUPLICATE_USER_DATA"):
        service.create_admin("admin_test", "Admin1234", "other@example.com", "13700137000")


def test_reproducible_demo_seed_is_non_destructive_and_idempotent(sessions, mysql_engine):
    from datetime import date
    from app.seed import seed_catalog
    first = seed_catalog(mysql_engine, "testing", date(2026, 11, 28), days=1)
    second = seed_catalog(mysql_engine, "testing", date(2026, 11, 28), days=1)
    assert first == dict(categories=2, services=3, slots=6, announcements=2)
    assert all(value == 0 for value in second.values())


@pytest.mark.parametrize("field,value,code", [
    ("username", "xx", "INVALID_USERNAME"), ("password", "abcdefg1" * 5, "INVALID_PASSWORD"),
    ("password", "abcdefgh", "INVALID_PASSWORD"), ("email", "invalid", "INVALID_EMAIL"),
    ("phone", "12800138000", "INVALID_PHONE"),
])
def test_registration_rejects_invalid_data_without_writes(sessions, field, value, code):
    inputs = dict(username="new_user", password="Test12345", email="new@example.com", phone="13800138000")
    inputs[field] = value
    with pytest.raises(RuleViolation) as caught:
        UserService(sessions).register(**inputs)
    assert caught.value.code == code
    with sessions.begin() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 0


def test_duplicate_user_constraint_and_atomic_update(sessions, seeded):
    with pytest.raises(RuleViolation) as caught:
        UserService(sessions).register("FIXTURE_1", "Test12345", "other@example.com", "13800138000")
    assert caught.value.code == "DUPLICATE_USER_DATA"
    with pytest.raises(RuleViolation) as caught:
        UserService(sessions).update_profile(seeded["users"][0], seeded["users"][0], "fixture2@example.com", "13800138000")
    assert caught.value.code == "DUPLICATE_USER_DATA"
    with sessions.begin() as session:
        assert session.get(User, seeded["users"][0]).phone == "13900000001"


def test_deactivation_permissions_and_persisted_account_status(sessions, seeded):
    service = UserService(sessions)
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        service.deactivate(seeded["users"][0], seeded["users"][1])
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        service.update_profile(seeded["users"][0], seeded["users"][1], "new@example.com", "13800138000")
    service.deactivate(seeded["admin"], seeded["users"][0])
    assert service.authenticate("fixture_1", "Fixture123") is None
    with pytest.raises(RuleViolation, match="ACCOUNT_DISABLED"):
        create(sessions, seeded)


def test_profile_change_without_login_has_business_error(sessions, seeded):
    with pytest.raises(RuleViolation, match="LOGIN_REQUIRED"):
        UserService(sessions).update_profile(None, seeded["users"][0], "new@example.com", "13800138000")


def test_catalog_crud_relationships_and_announcement(sessions, seeded):
    with sessions.begin() as session:
        repo = CatalogRepository(session)
        slot = repo.slots_for_service(seeded["service"])[0]
        assert slot.service.category.name == "测试类别"
        category = repo.add_category("另一类别")
        service = repo.add_service(category.id, "另一服务", "服务详情")
        second = repo.add_slot(service.id, slot.starts_at + timedelta(days=1), slot.ends_at + timedelta(days=1), 1)
        session.add(Announcement(title="测试公告", content="测试资讯"))
        assert second.service.name == "另一服务"
    with sessions.begin() as session:
        assert session.scalar(select(func.count()).select_from(Announcement)) == 1


@pytest.mark.parametrize("violation", ["capacity", "time_range", "foreign_key", "status", "active_unique", "request_unique", "not_null"])
def test_database_constraints(sessions, seeded, violation):
    with pytest.raises(DBAPIError) as caught:
        with sessions.begin() as session:
            if violation == "not_null":
                session.get(User, seeded["users"][0]).email = None
            elif violation in {"capacity", "time_range"}:
                slot = session.get(BookingSlot, seeded["slot"])
                if violation == "capacity":
                    slot.capacity = -1
                else:
                    slot.ends_at = slot.starts_at
            else:
                base = dict(user_id=seeded["users"][0], slot_id=seeded["slot"], contact_name="测试", contact_phone="13800138000", request_hash="a" * 64)
                if violation == "foreign_key":
                    base["user_id"] = 999999999
                session.add(BookingRecord(**base, status="unknown" if violation == "status" else "pending", request_key="request_key1"))
                session.flush()
                if violation in {"active_unique", "request_unique"}:
                    session.add(BookingRecord(**base, status="cancelled" if violation == "request_unique" else "completed",
                                              request_key="request_key1" if violation == "request_unique" else "request_key2"))
            session.flush()
    expected = {"capacity": 3819, "time_range": 3819, "status": 3819, "foreign_key": 1452,
                "active_unique": 1062, "request_unique": 1062, "not_null": 1048}
    allowed = {1216, 1452} if violation == "foreign_key" else {expected[violation]}
    assert caught.value.orig.args[0] in allowed


def test_booking_persistence_query_and_resource_ownership(sessions, seeded):
    record = create(sessions, seeded)
    assert BookingService(sessions).get(seeded["users"][0], record.booking_id).booking_id == record.booking_id
    assert BookingService(sessions).get(seeded["admin"], record.booking_id).status == "pending"
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        BookingService(sessions).get(seeded["users"][1], record.booking_id)
    with pytest.raises(RuleViolation, match="BOOKING_NOT_FOUND"):
        BookingService(sessions).get(seeded["admin"], 999999999)
    with sessions.begin() as session:
        rows = BookingRepository(session).for_user(seeded["users"][0])
        assert len(rows) == 1 and rows[0].slot.service.name == "测试服务"
        assert rows[0].active_user_id == seeded["users"][0]


def test_replay_conflict_duplicate_and_rebooking(sessions, seeded):
    first = create(sessions, seeded)
    replay = create(sessions, seeded)
    assert replay.replayed and replay.booking_id == first.booking_id
    with pytest.raises(RuleViolation, match="INVALID_TEXT"):
        create(sessions, seeded, contact=Contact("测试联系人", "13800138000", "\n"))
    with pytest.raises(RuleViolation, match="IDEMPOTENCY_CONFLICT"):
        create(sessions, seeded, contact=Contact("不同参数", "13800138000"))
    with pytest.raises(RuleViolation, match="DUPLICATE_BOOKING"):
        create(sessions, seeded, key="request_0002")
    BookingService(sessions).transition(seeded["users"][0], first.booking_id, Status.CANCELLED, seeded["now"])
    assert create(sessions, seeded).status == "cancelled"
    second = create(sessions, seeded, key="request_0002")
    assert second.booking_id != first.booking_id
    with sessions.begin() as session:
        rows = BookingRepository(session).records_for_slot(seeded["slot"])
        assert len(rows) == 2 and sum(row.active_user_id is not None for row in rows) == 1


@pytest.mark.parametrize("scenario,code", [("login", "LOGIN_REQUIRED"), ("key", "INVALID_REQUEST_KEY"),
                                          ("contact", "CONTACT_REQUIRED"), ("service", "SERVICE_UNAVAILABLE"), ("slot", "SLOT_UNAVAILABLE")])
def test_create_invalid_calls_are_business_rejections(sessions, seeded, scenario, code):
    args = dict(actor_id=seeded["users"][0], service_id=seeded["service"], slot_id=seeded["slot"],
                contact=CONTACT, request_key="request_0001", now=seeded["now"])
    args[{"login": "actor_id", "key": "request_key", "contact": "contact", "service": "service_id", "slot": "slot_id"}[scenario]] = {
        "login": None, "key": "bad", "contact": None, "service": 999999999, "slot": 999999999}[scenario]
    with pytest.raises(RuleViolation, match=code):
        BookingService(sessions).create(**args)


@pytest.mark.parametrize("scenario,code", [("service_down", "SERVICE_UNAVAILABLE"), ("slot_down", "SLOT_UNAVAILABLE"),
                                          ("mismatch", "SLOT_SERVICE_MISMATCH")])
def test_catalog_to_booking_data_contract(sessions, seeded, scenario, code):
    service_id = seeded["service"]
    with sessions.begin() as session:
        service = session.get(ServiceItem, service_id)
        if scenario == "service_down":
            service.active = False
        elif scenario == "slot_down":
            session.get(BookingSlot, seeded["slot"]).active = False
        else:
            other = ServiceItem(category_id=service.category_id, name="不匹配服务", description="测试")
            session.add(other)
            session.flush()
            service_id = other.id
    with pytest.raises(RuleViolation, match=code):
        BookingService(sessions).create(seeded["users"][0], service_id, seeded["slot"], CONTACT, "request_0001", seeded["now"])
    with sessions.begin() as session:
        assert session.scalar(select(func.count()).select_from(BookingRecord)) == 0


def complete(sessions, seeded):
    row = create(sessions, seeded)
    service = BookingService(sessions)
    service.transition(seeded["admin"], row.booking_id, Status.CONFIRMED, seeded["now"])
    service.transition(seeded["admin"], row.booking_id, Status.COMPLETED, seeded["start"])
    with sessions.begin() as session:
        invitation_id = session.scalar(select(ReviewInvitation.id).where(ReviewInvitation.booking_id == row.booking_id))
    return row, invitation_id


def test_completion_invitation_unique_review_and_capacity(sessions, seeded):
    row, invitation_id = complete(sessions, seeded)
    with sessions.begin() as session:
        assert session.get(BookingRecord, row.booking_id).active_user_id == seeded["users"][0]
    with pytest.raises(RuleViolation, match="INVALID_TRANSITION"):
        BookingService(sessions).transition(seeded["admin"], row.booking_id, Status.COMPLETED, seeded["start"])
    with pytest.raises(RuleViolation, match="SLOT_STARTED"):
        create(sessions, seeded, key="request_0002", user=seeded["users"][1], now=seeded["start"])
    review_id = ReviewService(sessions).submit(seeded["users"][0], invitation_id, 5, "服" * 500)
    with pytest.raises(RuleViolation, match="ALREADY_REVIEWED"):
        ReviewService(sessions).submit(seeded["users"][0], invitation_id, 4)
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        ReviewService(sessions).submit(seeded["users"][1], invitation_id, 5)
    with sessions.begin() as session:
        assert session.get(Review, review_id).invitation.booking.user_id == seeded["users"][0]
        assert len(session.get(Review, review_id).content) == 500
        assert session.scalar(select(func.count()).select_from(ReviewInvitation)) == 1
        assert session.scalar(select(func.count()).select_from(Review)) == 1


def test_database_invitation_and_review_uniqueness(sessions, seeded):
    row, invitation_id = complete(sessions, seeded)
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(ReviewInvitation(booking_id=row.booking_id))
            session.flush()
    ReviewService(sessions).submit(seeded["users"][0], invitation_id, 5)
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(Review(invitation_id=invitation_id, score=5))
            session.flush()


@pytest.mark.parametrize("score", [0, 6, 1.5, True])
def test_review_score_contract(sessions, seeded, score):
    with pytest.raises(RuleViolation, match="INVALID_SCORE"):
        ReviewService(sessions).submit(seeded["users"][0], 1, score)


@pytest.mark.parametrize("content", [None, "服" * 501])
def test_review_text_contract(sessions, seeded, content):
    with pytest.raises(RuleViolation, match="INVALID_REVIEW_TEXT"):
        ReviewService(sessions).submit(seeded["users"][0], 1, 5, content)


def test_nonexistent_review_invitation_is_rejected(sessions, seeded):
    with pytest.raises(RuleViolation, match="INVITATION_NOT_FOUND"):
        ReviewService(sessions).submit(seeded["users"][0], 99999999, 5)


def test_state_permissions_time_terminal_and_rejection_release(sessions, seeded):
    record = create(sessions, seeded)
    service = BookingService(sessions)
    with pytest.raises(RuleViolation, match="FORBIDDEN"):
        service.transition(seeded["users"][1], record.booking_id, Status.CANCELLED, seeded["now"])
    with pytest.raises(RuleViolation, match="CANCELLATION_CLOSED"):
        service.transition(seeded["users"][0], record.booking_id, Status.CANCELLED, seeded["start"])
    service.transition(seeded["admin"], record.booking_id, Status.CONFIRMED, seeded["now"])
    with pytest.raises(RuleViolation, match="TOO_EARLY_TO_COMPLETE"):
        service.transition(seeded["admin"], record.booking_id, Status.COMPLETED, seeded["now"])
    service.transition(seeded["admin"], record.booking_id, Status.CANCELLED, seeded["now"])
    with pytest.raises(RuleViolation, match="INVALID_TRANSITION"):
        service.transition(seeded["admin"], record.booking_id, Status.CONFIRMED, seeded["now"])
    second = create(sessions, seeded, key="request_0002")
    service.transition(seeded["admin"], second.booking_id, Status.REJECTED, seeded["now"])
    with sessions.begin() as session:
        assert all(row.active_user_id is None for row in BookingRepository(session).records_for_slot(seeded["slot"]))


class InjectedFailure(RuntimeError):
    pass


@pytest.mark.parametrize("point", ["after_booking_flush", "after_status_flush", "after_invitation_flush"])
def test_real_transaction_rollback(sessions, seeded, point):
    row = None
    if point != "after_booking_flush":
        row = create(sessions, seeded)
        BookingService(sessions).transition(seeded["admin"], row.booking_id, Status.CONFIRMED, seeded["now"])

    def fault(name, _session):
        if name == point:
            raise InjectedFailure("intentional rollback checkpoint")

    with pytest.raises(InjectedFailure):
        service = BookingService(sessions, checkpoint=fault)
        if row is None:
            service.create(seeded["users"][0], seeded["service"], seeded["slot"], CONTACT, "request_0001", seeded["now"])
        else:
            service.transition(seeded["admin"], row.booking_id, Status.COMPLETED, seeded["start"])
    with sessions.begin() as session:
        assert session.scalar(select(func.count()).select_from(ReviewInvitation)) == 0
        assert session.scalar(select(func.count()).select_from(BookingRecord)) == (0 if row is None else 1)
        if row:
            assert session.get(BookingRecord, row.booking_id).status == "confirmed"
    if row is None:
        assert create(sessions, seeded).replayed is False


def test_cleanup_guard_and_cross_database_denial(mysql_engine):
    with pytest.raises(ValueError):
        validate_cleanup_target(mysql_engine.url, "development", "community_dev")
    with pytest.raises(ValueError):
        validate_cleanup_target(mysql_engine.url, "testing", "community_dev")
    with mysql_engine.connect() as connection:
        with pytest.raises(OperationalError) as caught:
            connection.execute(text("USE community_dev"))
        assert caught.value.orig.args[0] == 1044
        assert connection.scalar(text("SELECT DATABASE()")) == "community_test"
