from pathlib import Path
from xml.etree.ElementTree import SubElement, ElementTree

from scripts.render_lab02_diagrams import svg, text, arrow

ROOT = Path(__file__).resolve().parents[1]


def card(root, x, y, name, fields, methods=False):
    SubElement(root, "rect", x=str(x), y=str(y), width="300", height="230", rx="10", fill="#f7faf5", stroke="#7f9989", **{"stroke-width": "1.5"})
    SubElement(root, "path", d=f"M{x} {y + 46} L{x + 300} {y + 46}", stroke="#bdcebf")
    text(root, x + 150, y + 29, name, 19)
    for index, line in enumerate(fields):
        text(root, x + 16, y + 72 + index * 23, line, 16 if methods else 15, anchor="start")


def render(er=False):
    root = svg(1120, 1060, "实验三ER图" if er else "实验三领域实体与服务类模型")
    text(root, 560, 34, "实验三 ER图" if er else "实验三 领域实体与服务类模型", 25)
    fields = {
        "User": ["PK id", "UK username / email / phone", "password_hash / role / active", "created_at"] if er else ["id / username / email / phone", "password_hash（无明文字段）", "role / active / created_at", "+ is_active"],
        "ServiceCategory": ["PK id", "UK name"],
        "Announcement": ["PK id", "title / content", "published / created_at"],
        "BookingRecord": ["PK id / FK user_id / FK slot_id", "status / contact_name / contact_phone", "notes / request_key / request_hash", "active_user_id（自动生成）", "UK(user_id, request_key)", "UK(slot_id, active_user_id)"],
        "BookingSlot": ["PK id / FK service_id", "starts_at / ends_at (UTC 6)", "capacity / active", "UK(service_id, starts_at, ends_at)", "CHECK容量非负、开始早于结束"],
        "ServiceItem": ["PK id / FK category_id", "name / description / active"],
        "ReviewInvitation": ["PK id / FK+UK booking_id", "created_at"],
        "Review": ["PK id / FK+UK invitation_id", "score / content / created_at", "CHECK 1 ≤ score ≤ 5"],
    }
    locations = {"User": (40, 80), "ServiceCategory": (410, 80), "Announcement": (780, 80),
                 "BookingRecord": (40, 395), "BookingSlot": (410, 395), "ServiceItem": (780, 395),
                 "ReviewInvitation": (40, 710), "Review": (410, 710)}
    for name, (x, y) in locations.items():
        card(root, x, y, name, fields[name])
    arrow(root, "M190 310 L190 395")
    text(root, 260, 356, "1 : 0..*", 16)
    arrow(root, "M560 310 L560 350 L930 350 L930 395")
    text(root, 790, 338, "1 : 0..*", 16)
    arrow(root, "M780 510 L710 510")
    text(root, 745, 496, "1:N", 15)
    arrow(root, "M410 510 L340 510")
    text(root, 375, 496, "1:N", 15)
    arrow(root, "M190 625 L190 710")
    text(root, 265, 673, "1 : 0..1", 16)
    arrow(root, "M340 825 L410 825")
    text(root, 375, 807, "1:0..1", 14)
    if er:
        card(root, 780, 710, "结构与索引", ["业务表：8个；版本表：1个", "FK均RESTRICT，保留历史", "completed保留active_user_id", "取消/拒绝生成NULL允许重约", "不保存冗余容量计数", "完整字段见数据字典"])
    else:
        card(root, 780, 710, "业务服务与数据访问", ["UserService: register / update", "BookingService: create / transition", "ReviewService: submit", "Repository: CRUD / query", "冻结DTO → 纯领域规则", "事务由服务统一管理"], methods=True)
    text(root, 560, 987, "箭头表示关联方向；多重性由实际外键和唯一性约束决定", 18)
    text(root, 560, 1020, "User继承UserMixin/db.Model属技术继承；不强行添加业务继承或组合", 17)
    return root


if __name__ == "__main__":
    for name, er in (("lab03-classes", False), ("lab03-er", True)):
        ElementTree(render(er)).write(ROOT / f"docs/diagrams/{name}.svg", encoding="utf-8", xml_declaration=True)
    print("Rendered actual entity/class and ER SVG sources")
