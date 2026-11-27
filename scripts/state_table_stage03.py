from pathlib import Path

from app.domain.booking import ADMIN_TRANSITIONS, CONSUMING_STATUSES, Status

ROOT = Path(__file__).resolve().parents[1]
lines = ["# 实际表驱动状态与容量表", "", "管理员允许边直接从当前ADMIN_TRANSITIONS生成；用户取消规则对应同一validate_transition的角色分支。业务服务只调用这个领域函数，不复制允许边。", "",
         "| 当前状态 | 管理员允许目标 | 用户允许目标 | 当前是否消耗容量 |", "| --- | --- | --- | --- |"]
for status in Status:
    targets = ", ".join(sorted(value.value for value in ADMIN_TRANSITIONS[status])) or "无（终态）"
    user = "cancelled（仅本人且开始前）" if status in {Status.PENDING, Status.CONFIRMED} else "无（终态）"
    lines.append(f"| {status.value} | {targets} | {user} | {'是' if status in CONSUMING_STATUSES else '否'} |")
lines += ["", "confirmed→completed还要求达到开始时间；完成同时创建唯一邀请但不释放容量。取消/拒绝才释放，生成列自动维护，终态不能回退。", "",
          "测试：原25个管理员状态组合及用户角色/时间边界继续保留；新增真实MySQL状态、唯一性、完成原子性及重复完成并发通过。原始结果见第三阶段成功批次和lab03-test-summary.md。"]
(ROOT / "docs/lab03-state-table.md").write_text("\n".join(lines), encoding="utf-8")
print("Exported state table from actual domain mapping")
