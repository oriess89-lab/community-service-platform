"""实际路由与操作对应的可编辑流程图/页面图，不含模拟页面截图。"""
from pathlib import Path
from xml.etree.ElementTree import ElementTree

from scripts.render_lab02_diagrams import arrow, box, svg, text

ROOT = Path(__file__).resolve().parents[1]


def user_flow():
    root = svg(1120, 1200, "普通用户实际操作流程")
    text(root, 560, 38, "普通用户：从发现服务到提交评价", 25)
    steps = [("注册 / 登录", "表单校验、CSRF、服务端会话"), ("浏览分类 / 搜索 / 服务详情", "关键词0—50字符，特殊字符按字面"),
             ("选择有效时段 / 填写预约", "北京时间展示，输入服务端验证"), ("提交预约 / 查询提交结果", "复用request_key；事务锁保护"),
             ("我的预约 / 查看状态", "仅本人；开始前按规则取消"), ("管理员确认并完成服务", "开始后完成；容量继续消耗"),
             ("待评价邀请 / 提交评价", "本人、1—5分、每预约一次"), ("历史评价 / 预约归档", "不删除历史记录")]
    for i in range(len(steps)-1):
        arrow(root, f"M380 {180+i*127} L380 {215+i*127}")
    for i, lines in enumerate(steps):
        box(root, 110, 95+i*127, 540, 85, lines)
    branches = [(1, 1, "无搜索结果", "保留关键词；提示更换搜索条件"), (2, 2, "未登录 / 会话失效", "跳转登录；安全next返回站内"),
                (3, 3, "缺项 / 满额 / 无效时段", "字段错误或中文原因；不写入"), (3, 5, "断网 / 响应丢失", "提交结果不确定→查询→原键重试"),
                (4, 4, "取消预约", "开始前取消→释放→可重新预约"), (6, 6, "越权 / 重复评价", "403 / 409；不重复写入")]
    for source, target, a, b in branches:
        y, sy = 95+target*127, 95+source*127
        arrow(root, f"M650 {sy+42} L690 {sy+42} L690 {y+42} L715 {y+42}" if source != target else f"M650 {y+42} L715 {y+42}", source != target)
        box(root, 715, y, 350, 85, [a, b], True)
    text(root, 560, 1168, "实线为主要流程；虚线框为实际异常处理。后台完成步骤由管理员执行。", 15)
    return root


def admin_flow():
    root = svg(1120, 1110, "管理员实际操作流程")
    text(root, 560, 38, "管理员：服务配置、预约处理与公告维护", 25)
    box(root, 360, 75, 400, 85, ["登录后台", "服务端role=admin；停用/超时拒绝"])
    arrow(root, "M560 160 L560 205")
    box(root, 360, 205, 400, 75, ["管理概览 / 六项后台导航", "实时统计、最近预约"])
    branches = [(35, ["用户管理", "查看 / 停用 / 恢复", "不能停用当前管理员"]), (400, ["分类 / 服务 / 时段", "新增、编辑、开放或下架", "历史时段保护、容量不低于消耗"]),
                (765, ["公告管理", "新增 / 编辑 / 草稿 / 发布下架", "仅发布公告对外可见"])]
    for x, lines in branches:
        arrow(root, f"M560 280 L560 315 L{x+160} 315 L{x+160} 350")
        box(root, x, 350, 320, 130, lines)
    arrow(root, "M560 480 L560 535")
    box(root, 360, 535, 400, 75, ["预约查询与处理", "所有状态变更委托BookingService"])
    for x, label in ((70, "待处理 → 已拒绝"), (420, "待处理 → 已确认"), (770, "已确认 → 已取消")):
        arrow(root, f"M560 610 L560 640 L{x+140} 640 L{x+140} 685")
        box(root, x, 685, 280, 80, [label, "拒绝 / 取消释放容量"] if x != 420 else [label, "确认继续占位"])
    arrow(root, "M560 765 L560 810")
    box(root, 360, 810, 400, 85, ["已确认 → 已完成（时段开始后）", "同事务生成唯一评价邀请；继续占位"])
    arrow(root, "M560 895 L560 940")
    box(root, 360, 940, 400, 75, ["用户侧更新状态、收到评价邀请", "终态不可回退；历史记录保留"])
    text(root, 560, 1060, "非法状态/角色/容量操作回滚并反馈中文原因；后台不能直接修改ORM预约状态。", 15)
    return root


def pages():
    root = svg(1440, 1110, "实际页面结构与路由")
    text(root, 720, 38, "页面结构：公共入口、用户工作区、管理后台", 25)
    box(root, 540, 70, 360, 70, ["首页 /", "本地Bootstrap + base.html继承"])
    roots = [(35, "用户管理 /auth", ["register / login", "profile（登录）", "logout 仅POST"]),
             (385, "服务查询 /services", ["分类 / q搜索", "/<id> 服务与时段", "→ /bookings/new"]),
             (735, "公告资讯 /announcements", ["列表 / q搜索", "/<id> 已发布公告", "草稿公开访问404"]),
             (1085, "登录后用户导航", ["我的预约 /bookings", "反馈评价 /reviews", "个人资料 /auth/profile"])]
    for x, title, lines in roots:
        arrow(root, f"M720 140 L720 185 L{x+160} 185 L{x+160} 230")
        box(root, x, 230, 320, 140, [title, *lines])
    box(root, 155, 440, 480, 135, ["在线预约 /bookings（登录）", "/new GET表单 / POST提交", "/result GET按本人request_key查询", "/<id>详情；/<id>/cancel 仅POST"])
    box(root, 805, 440, 480, 135, ["反馈评价 /reviews（登录）", "GET本人待评价与历史评价", "/<id> GET表单 / POST评分与内容", "邀请归属校验、数据库唯一约束"])
    arrow(root, "M545 370 L545 410 L395 410 L395 440")
    arrow(root, "M1245 370 L1245 410 L1045 410 L1045 440")
    box(root, 540, 650, 360, 75, ["后台 /admin（管理员）", "admin/base.html → base.html"])
    arrow(root, "M1245 370 L1385 370 L1385 615 L720 615 L720 650")
    labels = [(40, "概览 /admin", "统计 / 最近预约"), (275, "用户 /admin/users", "active POST停用恢复"), (510, "服务 /admin/services", "分类与服务新增 / 编辑"),
              (745, "时段 /admin/slots", "新增 / 编辑 / 容量校验"), (980, "预约 /admin/bookings", "筛选 / status POST"), (1215, "公告 /admin/announcements", "新增 / 编辑 / 发布下架")]
    for x, a, b in labels:
        arrow(root, f"M720 725 L720 765 L{x+105} 765 L{x+105} 815")
        box(root, x, 815, 210, 100, [a, b])
    text(root, 720, 995, "受保护页面：Flask-Login + 服务端闲置表；后台额外角色校验；资源额外归属校验。", 17)
    text(root, 720, 1030, "所有状态修改使用POST和CSRF；搜索GET无状态；失败、空状态、加载反馈统一呈现。", 17)
    return root


if __name__ == "__main__":
    for name, render in (("lab04-user-flow", user_flow), ("lab04-admin-flow", admin_flow), ("lab04-pages", pages)):
        ElementTree(render()).write(ROOT / f"docs/diagrams/{name}.svg", encoding="utf-8", xml_declaration=True)
    print("Wrote three implementation-aligned SVG diagrams")
