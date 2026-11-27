# 第二阶段验收记录

本阶段完成第一阶段人工配置收尾及软件构造实验二，并推进页面黑盒设计和白盒准备。第一阶段已由用户原则验收并授权继续；现在停止于第二阶段，未创建业务表、实现ORM或事务，也未进入实验三。

## 已完成与关键文件

| 内容 | 实际成果 |
| --- | --- |
| 第一阶段收尾 | 现有GitHub认证/仓库权限/Issues核验，已有两提交完整审计及正常推送，三库三账号只读隔离验证 |
| 六模块设计 | docs/lab02-module-design.md；docs/diagrams/module-structure.png、svg、mmd |
| 预约详细设计与实现 | app/domain/booking.py；四公开函数、冻结DTO、Enum、状态占位及转换规则 |
| 纯模块黑盒 | 40个预约类+15个容量类，55/55通过；evidence/construction/lab02/blackbox/execution.csv |
| TDD与真实重构 | docs/lab02-tdd.md；red、green、refactor源码与日志及mapping.json |
| 全量回归 | 104核心+20基线=124，通过124，失败/错误/跳过均0；review/run.json及JUnit |
| 页面黑盒设计 | docs/lab02-web-blackbox-design.csv，56条均待执行，实际与证据字段为空 |
| 白盒准备 | validate_capacity，4判定，V(G)=5，5独立路径；lab02-whitebox.md及capacity-flow.png |
| 当前覆盖快照 | 仅预约领域文件语句153/153、分支66/66；不作为全应用或条件/路径统计 |
| 报告素材 | reports/construction/lab02.md、reports/testing/lab01-design.md、reports/testing/lab02-preparation.md |

## 模块、函数及算法

六模块的职责、输入输出及边界均已分析；图中业务路由和协作虚线为规划，不能认为已实现完整六模块。当前框架装配和测试接口为实际依赖，后续身份/服务快照和后台/评价协作为规划依赖。通过冻结DTO和纯函数传递数据，避免相互调用路由或共享可变业务状态；没有证据的内容耦合、公共耦合和控制耦合不强行套用。

validate_capacity为O(1)容量判定，count_occupied/validate_booking对快照线性扫描且入口校验为O(n)空间；validate_transition按角色和状态表执行O(1)决策。completed与pending/confirmed同样消耗名额；取消/拒绝释放；开始时及之后不新约。返回决策无写入，邀请标志不是已创建邀请，纯函数不保证事务或并发安全。

## 实际测试及TDD提交

| 轮次 | 实际结果 | 代码提交与证据 |
| --- | --- | --- |
| Red | 99失败、0错误；不存在导入/语法失败凑数 | dc5664e，red/run.json及源码 |
| Green | 原99项全通过，测试源码不变 | a8d2e21，green/run.json |
| Refactor | 提取已验证快照计数；119全量通过 | 070e873，refactor/run.json |
| 覆盖审查补充 | 5条防御分支补测，124全量通过 | 51fefc8，review/run.json及mapping.json |
| 纯模块黑盒独立执行 | 55/55通过，实际返回及错误码逐条保存 | blackbox/execution.csv及summary.json |
| 覆盖审查后测量 | 104核心通过，153/153语句、66/66分支 | evidence/testing/lab02/coverage-reviewed |

55条独立黑盒执行重复验证部分核心用例，不与124自动化实例相加冒充独立用例总数。56条页面设计没有执行；20项旧测试仍为基础工程与基线测试；第一阶段三浏览器首页访问仍仅为工具环境验证。

Red、Green、Refactor均在实际工作树顺序执行后提交，不改日期或历史。原始日志、JUnit、源码快照、摘要和之后真实提交的映射保留。5项补测首次即通过，是风险驱动的回归补充，不伪称新的Red阶段。命中5条缺失异常分支后，保留前后两次覆盖报告。

## MySQL实际验证

| 环境 | 实际账号 | 实际库 | 结果及权限 |
| --- | --- | --- | --- |
| development | community_app@127.0.0.1 | community_dev | 连接/SELECT1成功；仅本库SELECT/INSERT/UPDATE/DELETE/CREATE/ALTER/INDEX/REFERENCES，无DROP |
| testing | community_test_runner@127.0.0.1 | community_test | 连接/SELECT1成功；同上加本库DROP |
| performance | community_perf_runner@127.0.0.1 | community_perf | 连接/SELECT1成功；同上加本库DROP |

三库均MySQL8.0.43、utf8mb4_0900_ai_ci；六次跨库USE均以1044拒绝，没有全局业务权限或GRANT OPTION，未建库、改密码或写业务数据。证据为evidence/environment/mysql-isolation.json。现有环境配置与原基线选择测试共同支持隔离，清理保护仍拒绝开发库和错误目标。本阶段未执行真实数据清理或事务测试。

## GitHub及缺陷

既有认证账号oriess89-lab有效，仓库可push、Issues启用。首次将已有提交正常推送至远程2ababdc，远近一致，见evidence/environment/github-sync/20261127-144731.json。之后所有提交均按真实顺序，不强推、不改设置。最终阶段同步在材料提交后正常执行，最新HEAD一致性和完整历史审计凭证保存在本机evidence/environment/local-verification，旧快照保留。

本阶段未发现需新建Issue的正式产品缺陷；TDD预期失败、环境网络限制、测试遗漏和图表排版修正不编造产品缺陷。未为验证Issues而创建任何Issue。

## 指导书实验二逐项状态

| 编号 | 状态 | 依据 |
| --- | --- | --- |
| C2-1 功能分解和结构图 | 完成 | 六模块职责表、实现边界及模块图 |
| C2-2 依赖及耦合 | 完成 | 强弱依赖、实际/规划、耦合依据及降低措施 |
| C2-3 核心详细设计 | 完成 | 函数、输入输出、错误、结构和算法均对应代码 |
| C2-4 TDD构造 | 完成 | Red99失败→Green99通过→Refactor119回归，真实提交及源码摘要 |
| C2-5 黑盒验证 | 完成 | 55条实际等价类/边界执行、输入预期及真实结果 |
| C2-6 Git增量 | 已真实提交；远程核验以最终sync凭证为准 | Git历史、完整敏感信息审计及正常推送 |
| C2-7 报告 | 本阶段完整素材完成；最终合并Word待汇编 | reports/construction/lab02.md及图、表、日志 |

## 复核命令

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests/unit/test_booking.py tests/unit/test_booking_review.py --cov=app.domain.booking --cov-branch
.\.venv\Scripts\python.exe -I -S scripts\probe_domain_stdlib.py
git log --oneline
```

测试命令不写数据库。stdlib探针以独立方式加载领域文件，已验证不加载Flask或SQLAlchemy；这不是整个Web应用可脱离Flask运行的声明。已有证据目录禁止覆盖，重跑TDD不能重新使用red/green目录伪造历史。

## 当前问题与下一步

无待人工处理的GitHub认证或MySQL连接阻塞。还有后续持久化、事务、幂等、网络故障、邀请唯一性、真正闲置超时、完整页面及系统测试未实施，均已列入规格和计划。等待本阶段验收，通过后才进入实验三并按新代码版本复核白盒分析和覆盖率。
