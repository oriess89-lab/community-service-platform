from datetime import datetime, timedelta, timezone

SH = timezone(timedelta(hours=8))
NOW = datetime(2026, 11, 27, 15, tzinfo=SH)

# ID、等价类/边界、变更输入、期望错误码。None代表允许预约。
BOOKING_CASES = [
    ("BB-01", "有效类/合法基准", {}, None),
    ("BB-02", "无效类/未登录", {"actor": None}, "LOGIN_REQUIRED"),
    ("BB-03", "无效类/账号停用", {"actor": {"active": False}}, "ACCOUNT_DISABLED"),
    ("BB-04", "无效类/服务不存在", {"service": None}, "SERVICE_UNAVAILABLE"),
    ("BB-05", "无效类/服务下架", {"service": {"active": False}}, "SERVICE_UNAVAILABLE"),
    ("BB-06", "无效类/时段不存在", {"slot": None}, "SLOT_UNAVAILABLE"),
    ("BB-07", "无效类/时段停用", {"slot": {"active": False}}, "SLOT_UNAVAILABLE"),
    ("BB-08", "无效类/时段不属于服务", {"slot": {"service_id": 2}}, "SLOT_SERVICE_MISMATCH"),
    ("BB-09", "时间边界/开始前1微秒", {"now": NOW + timedelta(hours=1, microseconds=-1)}, None),
    ("BB-10", "时间边界/恰好开始", {"now": NOW + timedelta(hours=1)}, "SLOT_STARTED"),
    ("BB-11", "时间边界/开始后1微秒", {"now": NOW + timedelta(hours=1, microseconds=1)}, "SLOT_STARTED"),
    ("BB-12", "无效类/已过期", {"now": NOW + timedelta(hours=3)}, "SLOT_STARTED"),
    ("BB-13", "容量边界/零容量", {"slot": {"capacity": 0}}, "SLOT_FULL"),
    ("BB-14", "容量边界/剩一名额", {"slot": {"capacity": 1}}, None),
    ("BB-15", "容量边界/恰好满额", {"slot": {"capacity": 1}, "records": [(2, "pending")]}, "SLOT_FULL"),
    ("BB-16", "无效类/负容量", {"slot": {"capacity": -1}}, "INVALID_CAPACITY"),
    ("BB-17", "无效类/布尔容量", {"slot": {"capacity": True}}, "INVALID_CAPACITY"),
    ("BB-18", "无效类/重复待处理", {"records": [(1, "pending")]}, "DUPLICATE_BOOKING"),
    ("BB-19", "无效类/重复已确认", {"records": [(1, "confirmed")]}, "DUPLICATE_BOOKING"),
    ("BB-20", "无效类/完成仍消耗", {"slot": {"capacity": 1}, "records": [(2, "completed")]}, "SLOT_FULL"),
    ("BB-21", "有效类/取消后可重约", {"records": [(1, "cancelled")]}, None),
    ("BB-22", "有效类/拒绝后可重约", {"records": [(1, "rejected")]}, None),
    ("BB-23", "无效类/缺联系人", {"contact": {"name": "  "}}, "CONTACT_REQUIRED"),
    ("BB-24", "无效类/缺手机号", {"contact": {"phone": ""}}, "INVALID_PHONE"),
    ("BB-25", "手机号边界/10位", {"contact": {"phone": "1380013800"}}, "INVALID_PHONE"),
    ("BB-26", "手机号边界/12位", {"contact": {"phone": "138001380000"}}, "INVALID_PHONE"),
    ("BB-27", "无效类/错误手机号段", {"contact": {"phone": "12800138000"}}, "INVALID_PHONE"),
    ("BB-28", "备注边界/500字符", {"contact": {"notes": "测" * 500}}, None),
    ("BB-29", "备注边界/501字符", {"contact": {"notes": "测" * 501}}, "NOTES_TOO_LONG"),
    ("BB-30", "有效类/联系人首尾空白", {"contact": {"name": " 测试用户 ", "phone": " 13800138000 "}}, None),
    ("BB-31", "无效类/文本控制字符", {"contact": {"notes": "备注\x00"}}, "INVALID_TEXT"),
    ("BB-32", "无效类/非字符串联系人", {"contact": {"name": 12}}, "CONTACT_REQUIRED"),
    ("BB-33", "无效类/无时区时钟", {"now": NOW.replace(tzinfo=None)}, "INVALID_TIME"),
    ("BB-34", "无效类/起止相等", {"slot": {"ends_at": NOW + timedelta(hours=1)}}, "INVALID_TIME_RANGE"),
    ("BB-35", "无效类/占用超过容量", {"slot": {"capacity": 1}, "records": [(2, "pending"), (3, "completed")]}, "INCONSISTENT_CAPACITY"),
    ("BB-36", "无效类/重复已完成", {"records": [(1, "completed")]}, "DUPLICATE_BOOKING"),
    ("BB-37", "无效类/缺整个联系对象", {"contact": None}, "CONTACT_REQUIRED"),
    ("BB-38", "无效类/非法用户ID", {"actor": {"user_id": 0}}, "INVALID_ACTOR"),
    ("BB-39", "无效类/未知角色", {"actor": {"role": "root"}}, "INVALID_ACTOR"),
    ("BB-40", "无效类/非字符串备注", {"contact": {"notes": None}}, "INVALID_TEXT"),
]

CAPACITY_CASES = [
    ("CAP-01", 2, 0, 2), ("CAP-02", 1, 0, 1), ("CAP-03", 1, 1, "SLOT_FULL"),
    ("CAP-04", 0, 0, "SLOT_FULL"), ("CAP-05", -1, 0, "INVALID_CAPACITY"),
    ("CAP-06", True, 0, "INVALID_CAPACITY"), ("CAP-07", 1.5, 0, "INVALID_CAPACITY"),
    ("CAP-08", "2", 0, "INVALID_CAPACITY"), ("CAP-09", 2, -1, "INVALID_OCCUPANCY"),
    ("CAP-10", 2, True, "INVALID_OCCUPANCY"), ("CAP-11", 2, "1", "INVALID_OCCUPANCY"),
    ("CAP-12", 2, 3, "INCONSISTENT_CAPACITY"), ("CAP-13", 1000000000, 999999999, 1),
    ("CAP-14", None, 0, "INVALID_CAPACITY"), ("CAP-15", 2, None, "INVALID_OCCUPANCY"),
]
