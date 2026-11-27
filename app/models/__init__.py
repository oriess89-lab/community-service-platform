"""八个业务实体及独立的结构版本记录。导入不创建任何数据库对象。"""
from app.models.entities import (
    Announcement, BookingRecord, BookingSlot, Review, ReviewInvitation,
    SchemaVersion, ServiceCategory, ServiceItem, User,
)

__all__ = ["Announcement", "BookingRecord", "BookingSlot", "Review", "ReviewInvitation",
           "SchemaVersion", "ServiceCategory", "ServiceItem", "User"]
