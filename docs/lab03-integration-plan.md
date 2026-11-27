# 集成测试前期方案与实际进度

采用已确认的自底向上策略：已有纯领域规则→ORM约束/Repository→事务服务→Flask配置与CLI适配→后续Web路由、会话及页面。先验证真实数据与事务，能把接口错误与单模块错误区分，避免依赖尚未实现页面。当前确已完成前三层及部分CLI适配；不把CLI成功当作Web登录或页面集成成功。

| 集成点与编号 | 当前实际执行 | 对应用例与结果 | Web部分 |
| --- | --- | --- | --- |
| INT-01 用户管理→预约身份 | 注册/认证获得持久化用户ID，服务重新读取角色/active；未登录和停用拒绝 | test_user_crud_hash_and_authentication、test_create_invalid_calls_are_business_rejections[login]、test_deactivation_permissions_and_persisted_account_status，通过 | 登录会话传递、重定向、闲置超时、CSRF待执行 |
| INT-02 服务查询→预约项目 | 传入服务/时段ID，读取ORM关联构造DTO，调用统一领域规则 | test_catalog_to_booking_data_contract三种下架/停用/不匹配；missing service/slot与正常创建，通过 | 服务详情选择和预约表单跳转待执行 |
| INT-03 预约→后台记录 | 创建提交后管理员查询同一记录、普通用户只能查本人、关联服务正确 | test_booking_persistence_query_and_resource_ownership，通过；状态与锁测试另覆盖 | 后台列表/筛选/按钮、HTTP403和重定向待执行 |
| INT-04 后台完成→反馈邀请 | 完成和邀请同事务，重放完成拒绝；本人评价唯一，异常全部回滚 | test_completion_invitation_unique_review_and_capacity、test_real_transaction_rollback、complete_twice并发，通过 | 站内邀请页面、导航未读提示、评价表单待执行 |

异常设计包含未登录、缺少参数、数据不存在、权限不足、时段满、错误状态、CSRF、数据库异常和网络故障。当前真实服务层已执行的正常/业务异常与数据约束见lab03-test-cases.csv；缺失参数的DTO/方法输入和完整Web字段验证是不同层次，不能互相代替。

接口协作缺陷与模块内部缺陷分开：本阶段DEF-001是身份校验和锁编排顺序问题，DEF-002是UserService认证内部回归；没有用它们冒充已经发现的HTTP接口缺陷。数据库事务集成测试使用真实community_test，输出状态、记录、邀请、回滚和连接时序，不Mock并发。

待构造实验四完成路由后，每条Web用例补齐具体URL、HTTP状态、重定向链、session变化、CSRF token、数据库写入与实际截图。56条页面黑盒保留待执行，真实浏览器两种网络故障也未在本阶段执行。
