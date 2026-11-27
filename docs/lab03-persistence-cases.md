# 持久化与事务用例设计及实际结果

表中数据为人工设计的测试输入；每例在community_test独立建立夹具，真实断言通过后才填写通过。完整51项参数化实例见lab03-test-cases.csv，具体执行批次和实际数据在summary.json及JUnit；不以此表增加独立用例数量。

| 场景 | 前置与输入 | 预期 | 实际结果与对应测试 |
| --- | --- | --- | --- |
| 用户新增/查询/认证/修改 | 未注册resident_01，合法合成密码；大小写用户名和邮箱；改为new@example.com、13900139000 | 规范化唯一、哈希保存、正确凭据成功、错误凭据失败、资料原子修改 | 通过，test_user_crud_hash_and_authentication |
| 非法注册 | 用户名xx、过长/无数字密码、invalid邮箱、128号段分别单一无效 | 明确错误，无新增用户 | 五参数实例通过，test_registration_rejects_invalid_data_without_writes |
| 唯一冲突回滚 | 重复FIXTURE_1；改资料为fixture2@example.com | DUPLICATE_USER_DATA，原手机保持不变 | 通过，test_duplicate_user_constraint_and_atomic_update |
| 停用与权限 | 普通用户停用/修改他人；管理员停用本人目标账号 | 普通用户拒绝；停用账号认证和预约均拒绝 | 通过，test_deactivation_permissions_and_persisted_account_status |
| 未登录资料 | actor_id=None，其他字段合法 | LOGIN_REQUIRED，无写入 | 原失败DEF-001；修复后通过 |
| 目录与关联CRUD | 类别→服务→未来时段；公告新增 | PK/FK关联正确，时段查询可回溯服务/类别 | 通过，test_catalog_crud_relationships_and_announcement |
| 数据库CHECK/FK/非空/唯一 | capacity=-1、起止相等、用户999999999、未知状态、有效重复、同请求键、邮箱NULL | DB拒绝，3819/1216或1452/1062/1048按具体约束核对 | 七实例通过，test_database_constraints；不是业务成功或系统错误 |
| 创建和查询归属 | 合法服务时段及完整Contact；本人、管理员、他人分别查询 | 一预约；本人/管理员可查，他人拒绝 | 通过，test_booking_persistence_query_and_resource_ownership |
| 幂等、冲突和重约 | request_0001重放；改变Contact；不同key有效重复；取消后新key | 同ID且不占第二名额；参数冲突；重复拒绝；取消后可重约 | 通过，test_replay_conflict_duplicate_and_rebooking |
| 服务/时段接口 | 下架服务、停用时段、另一有效服务与原时段不匹配 | 相应明确错误，预约表0条新增 | 三实例通过，test_catalog_to_booking_data_contract |
| 完成/邀请/评价 | 管理员确认后在开始时间完成；评分5和500字；重复完成/评价、他人评价 | 完成占位不释放，邀请及评价均唯一，开始后不新约 | 通过；还直接验证邀请/评价数据库唯一约束 |
| 状态、角色和时间 | 他人取消、开始时取消、过早完成、终态回退、拒绝与取消 | 非法不改状态；合法按表流转，取消/拒绝生成NULL释放 | 通过，test_state_permissions_time_terminal_and_rejection_release |
| 真实回滚 | 预约flush、状态flush、邀请flush后抛InjectedFailure | 无部分写入；完成恢复confirmed、0邀请；请求键可重试 | 三实例通过，test_real_transaction_rollback |
| 实际并发 | 最后名额、同用户、同key、参数冲突、重复完成、拒绝与创建 | 重叠执行且不超额/不重复/名额一致；业务拒绝与DB/系统错误分开 | 六实例通过，原始连接ID/时序/记录见concurrency JSON |
| 初始化/种子/CLI隔离 | 现有v001、固定日期2026-11-28；CLI应用显式testing | 当前结构不覆盖；示例重复不增；命令实际选择测试库，管理员隐藏输入 | 通过，test_reproducible_demo_seed_is_non_destructive_and_idempotent、test_test_configuration_and_cli_do_not_select_development |

每例前后清理使用配置+实际数据库身份双重防护，仅DELETE community_test的业务表，保留schema_versions。测试账号对community_dev实际访问被1044拒绝，开发库前后各表计数相同。清理后空表是独立性保证；各例结果在清理前已验证和保存。
