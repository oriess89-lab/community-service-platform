"""只追加缺失的公开示例目录，不创建带默认密码的账号，不覆盖既有数据。"""
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select

from app.models import Announcement, BookingSlot, ServiceCategory, ServiceItem
from app.persistence import session_factory, verify_identity

SHANGHAI = timezone(timedelta(hours=8))


def seed_catalog(engine, environment, base_day, days=2):
    verify_identity(engine, environment)
    if type(days) is not int or not 1 <= days <= 7:
        raise ValueError("Demo days must be an integer from 1 to 7")
    created = {"categories": 0, "services": 0, "slots": 0, "announcements": 0}
    with session_factory(engine).begin() as session:
        for category_name, service_names in (("生活服务", ["便民维修", "社区咨询"]), ("健康关爱", ["健康咨询"])):
            category = session.scalar(select(ServiceCategory).where(ServiceCategory.name == category_name))
            if category is None:
                category = ServiceCategory(name=category_name)
                session.add(category)
                session.flush()
                created["categories"] += 1
            for name in service_names:
                service = session.scalar(select(ServiceItem).where(ServiceItem.category_id == category.id, ServiceItem.name == name))
                if service is None:
                    service = ServiceItem(category_id=category.id, name=name, description=f"社区{name}，请按预约时间到场。")
                    session.add(service)
                    session.flush()
                    created["services"] += 1
                for offset in range(days):
                    for hour in (9, 14):
                        start = datetime.combine(base_day + timedelta(days=offset), time(hour), tzinfo=SHANGHAI).astimezone(timezone.utc).replace(tzinfo=None)
                        end = start + timedelta(hours=1)
                        existing = session.scalar(select(BookingSlot.id).where(BookingSlot.service_id == service.id, BookingSlot.starts_at == start, BookingSlot.ends_at == end))
                        if existing is None:
                            session.add(BookingSlot(service_id=service.id, starts_at=start, ends_at=end, capacity=5))
                            created["slots"] += 1
        for title in ("社区便民服务预约说明", "文明参与社区服务"):
            if session.scalar(select(Announcement.id).where(Announcement.title == title)) is None:
                session.add(Announcement(title=title, content="请核对服务信息和预约时段，按时参与社区服务。"))
                created["announcements"] += 1
    return created
