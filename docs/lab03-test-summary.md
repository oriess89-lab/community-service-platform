# 第三阶段实际测试摘要

成功批次：`evidence/construction/lab03/runs/20261127-154010-970347-verified-regression`；源码与真实提交`ad18e085a14cf8da60741530783f5b81eb38e4f2`逐文件SHA256一致。

全量175通过，含124项保留基线和51项新增；无失败/错误/跳过。

| 范围 | 语句覆盖/分母 | 语句% | 分支覆盖/分母 | 分支% |
| --- | --- | --- | --- | --- |
| selected_validate_capacity | 9/9 | 100.0 | 8/8 | 100.0 |
| booking_domain_file | 153/153 | 100.0 | 66/66 | 100.0 |
| all_app | 690/709 | 97.3202 | 163/176 | 92.6136 |
| repositories | 55/55 | 100.0 | 0/0 | 不适用 |
| business_services | 186/193 | 96.3731 | 49/56 | 87.5 |
| orm_models | 98/99 | 98.9899 | 0/0 | 不适用 |

175项自动化、五条基本路径跟踪和既有55条模块黑盒存在重复覆盖，不相加冒充独立测试数量。56条页面黑盒仍未执行。

## 实际并发

| 场景 | 重叠 | 记录数 | 已消耗/容量 | 邀请数 | 结果 |
| --- | --- | --- | --- | --- | --- |
| complete_twice | True | 1 | 1/3 | 1 | success; INVALID_TRANSITION |
| conflicting_request | True | 1 | 1/3 | 0 | success; IDEMPOTENCY_CONFLICT |
| last_seat | True | 1 | 1/1 | 0 | success; SLOT_FULL |
| reject_vs_create | True | 2 | 1/1 | 0 | success; success |
| same_request | True | 1 | 1/3 | 0 | success; replayed |
| same_user | True | 1 | 1/3 | 0 | success; DUPLICATE_BOOKING |

各批次连接ID、事务起止、持锁等待、原始结果和最终数据库记录均在对应concurrency JSON。测试前后开发库计数一致。