# 第三阶段验收记录

本阶段完成软件构造实验三、软件测试实验二正式执行及测试实验三前期准备。现停止等待用户验收，不进入实验四。原124项基线及前两阶段TDD、日志、覆盖率、报告素材和真实Git历史均保留；56条页面黑盒仍未执行。

## 实验三逐项完成状态

| 要求 | 实际状态与证据 |
| --- | --- |
| C3-1 核心对象及类关系 | 完成八业务实体、主要属性与服务方法，类模型/ER图及技术继承与业务关联区分；diagrams/lab03-classes.png、lab03-er.png |
| C3-2 契约式设计 | 前置/后置/不变量和异常落在共享领域规则、事务服务和约束；lab03-contracts.md，实际非法输入/回滚/并发测试 |
| C3-3 预约数据结构 | 冻结DTO、Enum、状态集合、唯一请求指纹、快照实时统计与索引，UTC微秒时间和锁顺序；lab03-database-design.md |
| C3-4 数据库/ORM | 第三范式、主外键/唯一/非空/默认/CHECK及索引；九表版本001，数据库实际结构核对通过；database/data-dictionary.md、schema_v001.sql |
| C3-5 至少两模块持久化 | 用户新增查询修改停用与哈希；服务/时段访问；预约创建查询状态及邀请/评价关联；Repository和服务已执行真实MySQL |
| C3-6 表驱动 | 直接复用ADMIN_TRANSITIONS、CONSUMING_STATUSES、validate_transition，无第二套容量/允许边；合法/非法/角色/时间/终态/名额验证 |
| C3-7 数据访问层测试 | 175全量通过，124旧+51新增；真实community_test、SQL约束、六并发、三故障回滚、清理/权限隔离；旧库前后计数一致 |
| C3-8 实验报告 | reports/construction/lab03.md七项完整素材及关联图表/代码/结果已完成；最终合并Word仍按后续总交付汇编 |

## 集中材料入口

- [类模型图](diagrams/lab03-classes.png)、[ER图](diagrams/lab03-er.png)，同目录有SVG/Mermaid可编辑源。
- [数据库及面向对象设计](lab03-database-design.md)、[完整数据字典](../database/data-dictionary.md)、[MySQL建表脚本](../database/schema_v001.sql)。
- [契约、状态和事务边界](lab03-contracts.md)、[实际测试摘要](lab03-test-summary.md)、[51项新测试清单](lab03-test-cases.csv)。
- [实际状态转换表](lab03-state-table.md)、[持久化用例设计与结果](lab03-persistence-cases.md)。
- [正式白盒分析](lab03-whitebox-formal.md)、[实际路径/条件证据](../evidence/testing/lab02/formal-stage03/paths-and-conditions.json)。
- [集成前期方案](lab03-integration-plan.md)、[构造实验三素材](../reports/construction/lab03.md)、[正式测试实验二素材](../reports/testing/lab02.md)、[集成前期素材](../reports/testing/lab03-preparation.md)。

## 实现与版本

app/models/entities.py定义八业务实体及版本表；app/repositories/data.py是数据访问层，app/services/users.py、booking.py负责业务及事务。app/persistence.py核对环境/库名/账号及会话READ COMMITTED，app/schema.py只对明确新空库建表，app/seed.py提供非覆盖式公开示例。

纯预约规则继续使用app/domain/booking.py，第三阶段只将既有联系人函数公开以便幂等入口复用，未改容量/时间/状态规则。容量函数仍位于145—155，正文与此前一致；正式分析脚本重新读AST并实际跟踪，不直接复制数字。新测试源码与全部应用源码摘要逐文件匹配ad18e085a14cf8da60741530783f5b81eb38e4f2，见evidence/construction/lab03/summary.json。

Git关键增量：35b19c3定义ORM/Repository/事务基础；4f9d9c6修复身份锁顺序并保留首轮失败；ad18e08修复认证方法边界、复用字段契约并保存后续失败；文档/证据整理另有真实提交，最终HEAD及同步以本机local-verification/github-sync/latest.json为准。不强推、不重写历史。

## 真实事务、锁与幂等

一次调用一个sessionmaker.begin，Repository不commit。用户ID升序锁→创建服务共享锁→时段X锁→预约/邀请；在READ COMMITTED下读取锁后最新快照，调用原领域规则，再flush并提交。创建、取消、拒绝、完成采用同一时段锁，不存在无锁“先查询后插入”。没有冗余容量计数。

(user_id,request_key)唯一及用户锁实现重放序列化；规范化参数SHA256不同则冲突，相同则返回同一记录。active_user_id生成列配(slot_id,active_user_id)唯一，取消/拒绝为NULL，完成仍保留用户ID。用户与服务停用、身份/资源归属、状态和时钟仍有明确业务异常，不依赖assert。

## 实际并发与回滚

成功批次evidence/construction/lab03/runs/20261127-154010-970347-verified-regression：每例三个独立连接（持锁者+两个worker），事务内屏障同步后等待真实时段锁，保持至少约0.25秒，连接ID、起止与重叠区间全部保存，六例overlap_confirmed=true。没有顺序调用或Mock冒充并发。

| 场景 | 最终实际结果 |
| --- | --- |
| 最后一个名额 | 1成功、1SLOT_FULL；1预约，消耗1/1 |
| 同用户不同请求 | 1成功、1DUPLICATE_BOOKING；仅1有效预约 |
| 同用户同标识同参数 | 两次成功返回同一ID，其中一次replayed；仅1预约 |
| 同标识不同参数 | 1成功、1IDEMPOTENCY_CONFLICT；仅1预约 |
| 重复完成 | 1成功、1INVALID_TRANSITION；1邀请，completed仍消耗1名额 |
| 拒绝与创建竞争 | 2成功；1拒绝历史+1新pending，消耗1/1，无重复占位 |

真实SQL flush之后分别在预约写入、状态写入、邀请写入注入异常；事务回滚后无部分预约/邀请，完成操作恢复confirmed且0邀请，首次创建回滚后原请求键可重新成功。当前只验证业务层幂等；浏览器请求未达/响应丢失仍留待后续。

## 回归、覆盖与未覆盖

175项通过、0失败/错误/跳过，其中原124基线和51项新增真实MySQL/服务/CLI；55条旧黑盒和五条路径跟踪存在重叠，不相加。原实验二153/153、66/66快照未被覆盖或改写。新统计如下：

| 范围 | 语句 | 分支 |
| --- | --- | --- |
| validate_capacity | 9/9，100% | 8/8，100% |
| 预约领域文件 | 153/153，100% | 66/66，100% |
| 全app | 690/709，97.32% | 163/176，92.61% |
| Repository | 55/55，100% | 0/0，不适用 |
| 业务服务 | 186/193，96.37% | 49/56，87.50% |
| ORM包 | 98/99，98.99% | 0/0，不适用 |

source=app，未omit应用文件，excluded_lines=0。19条未覆盖均保留并说明：首次DDL已在测量前真实执行，未知结构/版本和部分异常防御未注入，Web会话接入尚待下一阶段。不得将终端语句+分支合并百分比当语句覆盖，条件/路径使用独立真值与行序列证据。

函数实际4判定、N11/E14、V=5；五独立路径逐条真实行跟踪通过，单谓词各T/F及辅助and短路求值分别列示，无不可行基本路径，也未声称整个应用MC/DC或穷尽路径。

## 数据库与隔离

开发和测试均九表结构与ORM列、FK、唯一、CHECK一致，实际核对无差异。数据库8.0.43、utf8mb4/InnoDB，项目连接READ COMMITTED，不改全局设置。开发账号仍无DROP，未重建数据库、改账号或覆盖.env。开发库已公开种子2类别/3服务/12时段/2公告，无默认密码用户。

每例测试只允许community_test_runner@127.0.0.1和community_test，清理前核对配置及当前连接身份，用DELETE按外键逆序清理，不关闭FK检查、不清理开发库；对开发库USE实际1044拒绝。成功批次开发库前后各表计数完全一致，测试库在每例结束后清理，真实例中结果在清理前已保存。

## 缺陷及集成进度

DEF-001/Issue1：未登录资料操作先排序None导致TypeError，修复为先身份校验与锁ID防护。DEF-002/Issue2：管理员方法增量误置认证主体导致合法凭据失败，恢复方法边界。均有实际失败批次、源码/版本、修复、175项回归、GitHub验证评论与closed状态；evidence/defects保存本地及原生记录。未把驱动异常类别假设、测试数据、TDD预期失败当产品缺陷。

四集成点的服务/数据库部分已执行，依赖和自底向上策略已更新。Web登录、HTTP跳转、session/CSRF、后台及邀请页面未实现，仍待执行；没有用CLI或首页访问代替。详见lab03-integration-plan.md。

## 复核命令与下一步

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
.\.venv\Scripts\python.exe -m scripts.run_stage03 acceptance-rerun --coverage
.\.venv\Scripts\python.exe -m scripts.whitebox_stage03
.\.venv\Scripts\python.exe -m flask --app app:create_app db-check
```

现有结构已初始化，不需重建或重置。全量命令新建证据目录，默认pytest仅124非数据库基线+显式跳过的51项，不能把未启用数据库的运行当作175项验证。

当前无人工认证、权限或数据库阻塞。性能负载、浏览器网络故障、Web登录闲置超时、完整页面/系统兼容和系统安全仍待后续，不提前达标。等待第三阶段验收后才进入实验四。
