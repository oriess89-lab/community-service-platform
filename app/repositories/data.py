"""数据访问仅flush不commit；事务由业务服务或显式调用方管理。"""
from sqlalchemy import select

from app.models import BookingRecord, BookingSlot, ServiceCategory, ServiceItem, User


class UserRepository:
    def __init__(self, session):
        self.session = session

    def add(self, **values):
        user = User(**values)
        self.session.add(user)
        self.session.flush()
        return user

    def get(self, user_id):
        return self.session.get(User, user_id)

    def by_username(self, username):
        return self.session.scalar(select(User).where(User.username == username.strip().lower()))

    def update_profile(self, user, email, phone):
        user.email, user.phone = email, phone
        self.session.flush()
        return user

    def deactivate(self, user):
        user.active = False
        self.session.flush()


class CatalogRepository:
    def __init__(self, session):
        self.session = session

    def add_category(self, name):
        category = ServiceCategory(name=name)
        self.session.add(category)
        self.session.flush()
        return category

    def add_service(self, category_id, name, description=""):
        service = ServiceItem(category_id=category_id, name=name, description=description)
        self.session.add(service)
        self.session.flush()
        return service

    def add_slot(self, service_id, starts_at, ends_at, capacity):
        slot = BookingSlot(service_id=service_id, starts_at=starts_at, ends_at=ends_at, capacity=capacity)
        self.session.add(slot)
        self.session.flush()
        return slot

    def slots_for_service(self, service_id):
        return self.session.scalars(select(BookingSlot).where(BookingSlot.service_id == service_id).order_by(BookingSlot.starts_at)).all()


class BookingRepository:
    def __init__(self, session):
        self.session = session

    def by_request(self, user_id, request_key):
        return self.session.scalar(select(BookingRecord).where(BookingRecord.user_id == user_id, BookingRecord.request_key == request_key))

    def records_for_slot(self, slot_id):
        return self.session.scalars(select(BookingRecord).where(BookingRecord.slot_id == slot_id).order_by(BookingRecord.id)).all()

    def add(self, **values):
        record = BookingRecord(**values)
        self.session.add(record)
        self.session.flush()
        return record

    def for_user(self, user_id):
        return self.session.scalars(select(BookingRecord).where(BookingRecord.user_id == user_id).order_by(BookingRecord.id)).all()
