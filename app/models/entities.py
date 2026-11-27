"""持久化结构只定义约束和关联，不复制预约业务规则。时间为UTC DATETIME(6)。"""
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Computed, Index, UniqueConstraint, text
from sqlalchemy.dialects.mysql import DATETIME

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_0900_ai_ci"}


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), nullable=False, unique=True)
    email = db.Column(db.String(254), nullable=False, unique=True)
    phone = db.Column(db.String(11), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="user", server_default="user")
    active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("1"))
    created_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now)
    bookings = db.relationship("BookingRecord", back_populates="user", lazy="select")
    __table_args__ = (CheckConstraint("role IN ('user','admin')", name="ck_user_role"), OPTIONS)

    @property
    def is_active(self):
        return self.active


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    services = db.relationship("ServiceItem", back_populates="category")
    __table_args__ = OPTIONS


class ServiceItem(db.Model):
    __tablename__ = "service_items"
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("1"))
    category = db.relationship("ServiceCategory", back_populates="services")
    slots = db.relationship("BookingSlot", back_populates="service")
    __table_args__ = OPTIONS


class BookingSlot(db.Model):
    __tablename__ = "booking_slots"
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("service_items.id", ondelete="RESTRICT"), nullable=False)
    starts_at = db.Column(DATETIME(fsp=6), nullable=False)
    ends_at = db.Column(DATETIME(fsp=6), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("1"))
    service = db.relationship("ServiceItem", back_populates="slots")
    bookings = db.relationship("BookingRecord", back_populates="slot")
    __table_args__ = (
        CheckConstraint("capacity >= 0", name="ck_slot_capacity"),
        CheckConstraint("starts_at < ends_at", name="ck_slot_time_range"),
        UniqueConstraint("service_id", "starts_at", "ends_at", name="uq_service_slot_time"),
        Index("ix_slot_service_start", "service_id", "starts_at"), OPTIONS,
    )


class BookingRecord(db.Model):
    __tablename__ = "booking_records"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("booking_slots.id", ondelete="RESTRICT"), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="pending", server_default="pending")
    contact_name = db.Column(db.String(255), nullable=False)
    contact_phone = db.Column(db.String(11), nullable=False)
    notes = db.Column(db.String(500), nullable=False, default="", server_default="")
    request_key = db.Column(db.String(64, collation="ascii_bin"), nullable=False)
    request_hash = db.Column(db.String(64, collation="ascii_bin"), nullable=False)
    active_user_id = db.Column(db.Integer, Computed(
        "CASE WHEN status IN ('pending','confirmed','completed') THEN user_id ELSE NULL END", persisted=True))
    created_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now)
    user = db.relationship("User", back_populates="bookings")
    slot = db.relationship("BookingSlot", back_populates="bookings")
    invitation = db.relationship("ReviewInvitation", back_populates="booking", uselist=False)
    __table_args__ = (
        CheckConstraint("status IN ('pending','confirmed','completed','cancelled','rejected')", name="ck_booking_status"),
        CheckConstraint("CHAR_LENGTH(request_key) BETWEEN 8 AND 64", name="ck_request_key_length"),
        UniqueConstraint("user_id", "request_key", name="uq_user_request"),
        UniqueConstraint("slot_id", "active_user_id", name="uq_active_user_slot"),
        Index("ix_booking_slot_status", "slot_id", "status"),
        Index("ix_booking_user_created", "user_id", "created_at"), OPTIONS,
    )


class Announcement(db.Model):
    __tablename__ = "announcements"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    content = db.Column(db.Text, nullable=False)
    published = db.Column(db.Boolean, nullable=False, default=True, server_default=text("1"))
    created_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now, index=True)
    __table_args__ = OPTIONS


class ReviewInvitation(db.Model):
    __tablename__ = "review_invitations"
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("booking_records.id", ondelete="RESTRICT"), nullable=False, unique=True)
    created_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now)
    booking = db.relationship("BookingRecord", back_populates="invitation")
    review = db.relationship("Review", back_populates="invitation", uselist=False)
    __table_args__ = OPTIONS


class Review(db.Model):
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)
    invitation_id = db.Column(db.Integer, db.ForeignKey("review_invitations.id", ondelete="RESTRICT"), nullable=False, unique=True)
    score = db.Column(db.Integer, nullable=False)
    content = db.Column(db.String(500), nullable=False, default="", server_default="")
    created_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now)
    invitation = db.relationship("ReviewInvitation", back_populates="review")
    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 5", name="ck_review_score"), OPTIONS)


class SchemaVersion(db.Model):
    __tablename__ = "schema_versions"
    version = db.Column(db.Integer, primary_key=True)
    applied_at = db.Column(DATETIME(fsp=6), nullable=False, default=utc_now)
    __table_args__ = OPTIONS
