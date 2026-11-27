已确认并修复。

- 原因：未验证身份便排序锁ID，None和int混合产生TypeError。
- 修复提交：4f9d9c6（后续ad18e08保留修复）。
- 回归用例：test_profile_change_without_login_has_business_error。
- 实际结果：明确LOGIN_REQUIRED，无资料写入；最新全量175通过，0失败/错误/跳过。
- 证据：evidence/construction/lab03/runs/20261127-154010-970347-verified-regression/run.json及脱敏JUnit；开发库计数未改变。
- 验证结论：允许关闭，未放宽业务规则。
