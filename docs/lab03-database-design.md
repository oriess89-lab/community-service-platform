# 实验三数据库与面向对象设计

当前实现八个业务实体，另有schema_versions技术表。完整字段、MySQL类型、非空、默认、主外键、CHECK、唯一性及索引由实际ORM导出为database/data-dictionary.md、json及schema_v001.sql；实际服务器结构另做只读核对。实体不是为数量而增加，每个均对应已确认功能或必要的幂等/评价关联。

## 类与职责

User保存账号与密码哈希并支持UserMixin的is_active；ServiceCategory组织分类，ServiceItem描述服务，BookingSlot定义服务时段和容量，BookingRecord保存一次预约的历史联系快照、状态与请求标识；Announcement独立提供资讯；ReviewInvitation表达站内邀请，Review表示一次评价。类图和ER源位于docs/diagrams/lab03-classes.mmd、lab03-er.mmd，图像同目录。

每个服务归属一个分类、时段归属一个服务、预约归属一个用户与时段；各父实体可有0到多条子记录。预约至邀请、邀请至评价均为1对0或1，由非空外键和唯一索引限定。用户、时段和历史记录以RESTRICT保护，使用停用而非级联硬删。

这些是有实际外键支撑的关联。邀请/评价在业务上依附预约，但系统保留历史、不执行父对象删除级联，因此不强行声称已实现组合生命周期。没有为了课程枚举而制造业务继承；db.Model和UserMixin是实际技术继承，与业务领域继承区分。

冻结DTO Actor/Service/TimeSlot/Reservation/Contact用于无数据库的规则计算，BookingResult返回安全的ID与状态。ORM负责持久化、约束和关联；Repository负责常用CRUD/查询且不提交；UserService/BookingService/ReviewService负责授权、事务及组合规则。行锁SQL留在服务的可审查事务编排中，普通数据访问复用Repository，不引入通用Repository基类或复杂工作单元框架。

## 第三范式

各表单一事实、字段原子，以主键决定非键属性。BookingRecord只存slot_id，不重复保存可由时段决定的service_id或分类名；Review只存invitation_id，不重复保存可由邀请和预约确定的booking_id、user_id；服务只存category_id，不复制分类名。没有非键属性决定另一个独立业务非键属性的传递依赖。

预约联系人是当次历史事实，允许不同于用户当前资料，不是当前用户邮箱/手机的冗余缓存。request_hash是原始规范化请求的技术指纹，服务不把它作为第二份可编辑业务状态；active_user_id是MySQL按状态自动生成的索引投影，不能手工维护，明确作为条件唯一性的物理实现，不引入容量缓存或独立业务事实。数据库字典同时展示这些技术列及其生成表达式，不能隐藏其设计取舍。

## 约束与索引

用户username/email/phone分别唯一，公开角色和预约状态有CHECK。时段capacity≥0、starts_at<ends_at有CHECK，服务与起止时间组合唯一。预约(user_id,request_key)唯一；请求键为8—64ASCII字符、区分大小写，参数SHA256为64字符。接口按服务和时段正整数ID输入，角色从持久化用户获得。

有效预约唯一性使用active_user_id = CASE WHEN status IN('pending','confirmed','completed') THEN user_id ELSE NULL END，再UNIQUE(slot_id,active_user_id)。MySQL允许唯一索引中多个NULL，取消/拒绝后原记录保留但释放这个唯一键，所以新请求可以重约；没有无条件UNIQUE(user_id,slot_id)。completed生成用户ID，依旧占位。

ix_booking_slot_status支持锁定时段后的状态统计/读取；ix_booking_user_created支持个人历史；ix_slot_service_start支持服务未来时段；分类外键及公告时间有索引。唯一/外键索引覆盖相应关联，不为每列机械建索引。不存occupied计数，读取目标时段当前记录构造快照；并发一致性由父时段行锁保证。

## 时间、版本与初始化

数据库使用既有MySQL8.0.43、InnoDB、utf8mb4_0900_ai_ci；请求技术键按ascii_bin比较。DATETIME(6)一律存UTC无时区值，适配成带UTC时区的DTO后交给领域规则，展示换算Asia/Shanghai。测试注入固定时钟，与真实执行时间分开，保留微秒边界。未修改全局时区、字符集或隔离级别。

schema-init只对空库创建版本001，存在完整且版本为1的结构则返回already_current；已有未知/部分结构或未知版本拒绝自动处理。MySQL DDL不是可整体回滚的业务事务，部分失败须核查后有序恢复，不能DROP开发库重来。当前版本不提供偷偷ALTER表的自动迁移；未来变更新增明确版本脚本。开发账号保持无DROP。

seed-demo --base-date 2026-11-28 --days 2只追加缺失的2类、3服务、12时段和2公告，重复执行不覆盖现有数据，不创建默认密码用户。管理员通过create-admin在本机隐藏输入密码，公开注册不接收角色。既有.env、账号和数据库无需重建。
