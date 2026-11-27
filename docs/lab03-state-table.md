# 实际表驱动状态与容量表

管理员允许边直接从当前ADMIN_TRANSITIONS生成；用户取消规则对应同一validate_transition的角色分支。业务服务只调用这个领域函数，不复制允许边。

| 当前状态 | 管理员允许目标 | 用户允许目标 | 当前是否消耗容量 |
| --- | --- | --- | --- |
| pending | confirmed, rejected | cancelled（仅本人且开始前） | 是 |
| confirmed | cancelled, completed | cancelled（仅本人且开始前） | 是 |
| completed | 无（终态） | 无（终态） | 是 |
| cancelled | 无（终态） | 无（终态） | 否 |
| rejected | 无（终态） | 无（终态） | 否 |

confirmed→completed还要求达到开始时间；完成同时创建唯一邀请但不释放容量。取消/拒绝才释放，生成列自动维护，终态不能回退。

测试：原25个管理员状态组合及用户角色/时间边界继续保留；新增真实MySQL状态、唯一性、完成原子性及重复完成并发通过。原始结果见第三阶段成功批次和lab03-test-summary.md。