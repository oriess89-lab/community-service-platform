"""用标准库输出可编辑SVG工程图，保留Mermaid源以便后续报告排版。"""
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

ROOT = Path(__file__).resolve().parents[1]
FONT = "Microsoft YaHei, sans-serif"


def svg(width, height, title):
    root = Element("svg", xmlns="http://www.w3.org/2000/svg", width=str(width), height=str(height), viewBox=f"0 0 {width} {height}", role="img")
    SubElement(root, "title").text = title
    defs = SubElement(root, "defs")
    marker = SubElement(defs, "marker", id="arrow", viewBox="0 0 10 10", refX="9", refY="5", markerWidth="7", markerHeight="7", orient="auto-start-reverse")
    SubElement(marker, "path", d="M 0 0 L 10 5 L 0 10 z", fill="#61786b")
    SubElement(root, "rect", width=str(width), height=str(height), fill="white")
    return root


def text(root, x, y, content, size=16, color="#244a39", anchor="middle"):
    SubElement(root, "text", x=str(x), y=str(y), fill=color, **{"font-family": FONT, "font-size": str(size), "text-anchor": anchor}).text = content


def box(root, x, y, width, height, lines, planned=False):
    attrs = dict(x=str(x), y=str(y), width=str(width), height=str(height), rx="10", fill="#f7f8f6" if planned else "#e8f1e5", stroke="#8c9c91", **{"stroke-width": "1.5"})
    if planned:
        attrs["stroke-dasharray"] = "6 4"
    SubElement(root, "rect", **attrs)
    start = y + height / 2 - (len(lines) - 1) * 12 + 5
    for index, line in enumerate(lines):
        text(root, x + width / 2, start + index * 24, line, 15)


def arrow(root, points, planned=False):
    attrs = {"d": points, "fill": "none", "stroke": "#61786b", "stroke-width": "1.5", "marker-end": "url(#arrow)"}
    if planned:
        attrs["stroke-dasharray"] = "6 4"
    SubElement(root, "path", **attrs)


def modules():
    root = svg(1220, 650, "实验二模块结构及实现边界")
    text(root, 610, 33, "实验二 模块结构与实现边界", 23)
    box(root, 480, 65, 250, 65, ["Flask应用工厂", "已实现装配"])
    box(root, 910, 65, 270, 65, ["首页 / 存活检查", "已实现"])
    arrow(root, "M730 97 L910 97")
    names = ["用户管理", "服务查询", "在线预约", "公告资讯", "反馈评价", "后台管理"]
    for index, name in enumerate(names):
        x = 30 + index * 198
        box(root, x, 220, 170, 95, [name, "边界已注册", "业务路由待实现"], True)
        arrow(root, f"M605 130 L605 175 L{x + 85} 175 L{x + 85} 220")
    text(root, 610, 625, "六模块业务协作关系见耦合分析；虚线表示规划调用", 15, "#61786b")
    box(root, 365, 430, 465, 100, ["预约纯Python领域规则 已实现", "容量 / 时段 / 去重 / 联系信息 / 状态转换"])
    box(root, 30, 445, 260, 70, ["规则测试 已实现", "无数据库与Web上下文"])
    arrow(root, "M290 480 L365 480")
    arrow(root, "M511 315 L511 430", True)
    arrow(root, "M1105 315 L1105 390 L760 390 L760 430", True)
    box(root, 930, 445, 260, 70, ["事务服务 / ORM", "实验三及之后实现"], True)
    arrow(root, "M830 480 L930 480", True)
    text(root, 610, 590, "规则只输出决策；后续事务服务应用决策，不向领域层注入ORM", 16)
    return root


def flow():
    root = svg(920, 880, "validate_capacity控制流图")
    text(root, 460, 33, "validate_capacity 实际控制流", 22)
    box(root, 400, 60, 160, 45, ["入口"])
    labels = [("容量非法？", "INVALID_CAPACITY"), ("占用数非法？", "INVALID_OCCUPANCY"),
              ("占用 > 容量？", "INCONSISTENT_CAPACITY"), ("占用 = 容量？", "SLOT_FULL")]
    previous = 105
    for index, (label, error) in enumerate(labels):
        y = 150 + index * 130
        arrow(root, f"M480 {previous} L480 {y - 40}")
        SubElement(root, "polygon", points=f"480,{y - 40} 600,{y} 480,{y + 40} 360,{y}", fill="#e8f1e5", stroke="#8c9c91", **{"stroke-width": "1.5"})
        text(root, 480, y + 5, label)
        box(root, 30, y - 23, 260, 46, [error])
        arrow(root, f"M360 {y} L290 {y}")
        text(root, 325, y - 10, "真", 13)
        arrow(root, f"M30 {y} L12 {y} L12 800 L400 800")
        text(root, 499, y + 63, "假", 13)
        previous = y + 40
    arrow(root, f"M480 {previous} L480 680")
    box(root, 345, 680, 270, 50, ["返回 capacity - occupied"])
    arrow(root, "M480 730 L480 777")
    box(root, 400, 777, 160, 46, ["统一出口"])
    text(root, 700, 770, "N=11  E=14", 16)
    text(root, 700, 800, "V(G)=5", 16)
    return root


if __name__ == "__main__":
    target = ROOT / "docs/diagrams"
    for filename, graphic in (("module-structure.svg", modules()), ("capacity-flow.svg", flow())):
        ElementTree(graphic).write(target / filename, encoding="utf-8", xml_declaration=True)
        print(target / filename)
