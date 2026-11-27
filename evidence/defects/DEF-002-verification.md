已确认并修复。

- 原因：增加create_admin时错误放置了authenticate主体，合法字符串参数未执行数据库查询和哈希验证。
- 修复提交：ad18e08。
- 回归用例：test_user_crud_hash_and_authentication，以及停用/错误密码、管理员创建和CLI隔离测试。
- 实际结果：正确凭据返回原用户ID，错误凭据/停用拒绝；全量175通过，0失败/错误/跳过。
- 证据：evidence/construction/lab03/runs/20261127-154010-970347-verified-regression/run.json及脱敏JUnit；失败源码快照和原始失败批次保留。
- 验证结论：允许关闭，没有修改正确凭据应成功的业务预期。
