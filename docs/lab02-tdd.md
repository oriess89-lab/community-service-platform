# 实验二真实TDD与回归记录

本轮先写有明确业务预期的测试，建立可导入的数据类型和公开接口桩。Red的函数抛NotImplementedError，测试则要求合法结果或指定RuleViolation；失败体现未实现业务，不依赖导入失败或语法错误。

| 阶段 | 实际结果 | 对应真实提交 | 证据 |
| --- | --- | --- | --- |
| Red | 99失败、0错误、0跳过，pytest退出1 | dc5664e | evidence/construction/lab02/red |
| Green | 原99项全部通过，测试源码摘要与Red一致 | a8d2e21 | evidence/construction/lab02/green |
| Refactor | 99核心+20基线共119全部通过 | 070e873 | evidence/construction/lab02/refactor |
| 覆盖审查后补充 | 增加5条已存在错误分支的测试，124项全量通过 | 51fefc8，核心代码仍为070e873 | evidence/construction/lab02/review |

每个目录保存实际JUnit、完整控制台日志、执行命令、时间、parent_commit和核心源码快照及摘要。运行发生在该阶段提交前的工作树，parent_commit是实际父提交，不冒充测试时已经存在的目标提交。后续mapping.json把快照字节与相应真实提交核对关联。

Green保留了与Red完全相同的99项测试及输入文件，未通过修改断言或预期错误码“变绿”。实现了容量、状态占位、时段、重复、输入、取消及后台状态规则。原20项测试始终只是基础工程与基线测试。

真实重构机会出现在Green之后：validate_booking先验证快照，再调用公开count_occupied时会重复验证同一快照。提取_count_validated_snapshot，由公开接口负责边界校验，组合规则复用已验证快照。保留公开签名、错误顺序、状态和返回值；全量119通过。没有为制造证据故意加入重复代码，没有宣称未经基准测试的性能提升。

随后覆盖审查发现5条已有防护分支未运行，补充非法时段ID、记录与时段不匹配、未经Enum转换的目标状态、用户取消已完成记录等测试。它们首次即通过，是基于未覆盖风险增加的回归，不是新的Red循环，也不是产品缺陷。

Red日志的原始traceback含行尾空白，予以原样保留；.gitattributes对evidence目录关闭空白样式检查，源码仍进行diff检查。TDD预期失败不创建GitHub Issue。本阶段没有故意制造缺陷，也未把未执行的网络、并发或事务测试算作通过。
