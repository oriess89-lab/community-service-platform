# 数据库初始化与隔离

本阶段只准备数据库配置工具，不创建业务表。领域模型、业务约束和示例数据在构造实验三实施。

2026年11月27日本机已由用户完成初始化，随后三库连接和权限隔离只读验证全部通过，见evidence/environment/mysql-isolation.json。现有环境无需重跑初始化，不覆盖.env、不重置密码。以下步骤只供新环境首次配置参考。

三个目标为 `community_dev`、`community_test`、`community_perf`，编码统一 utf8mb4。账号分别为 `community_app`、`community_test_runner`、`community_perf_runner`，限定从 127.0.0.1 连接，权限仅限各自数据库。应用不使用 root。开发账号不授予 DROP；测试与性能账号的 DROP 仅限各自数据库，以便后续建立可复现的测试结构。

## 在自己的终端操作

1. 在 MySQL Workbench 使用现有管理员账号连接 127.0.0.1:3306，确认可以登录。也可执行 `mysql -h 127.0.0.1 -P 3306 -u root -p`，让客户端交互提示密码；禁止把密码接在命令后面。
2. 只读核对：`SELECT VERSION(), CURRENT_USER();`，然后 `SHOW GRANTS FOR CURRENT_USER;`。不要把密码、连接串或本地配置截图发到聊天或仓库。
3. 在项目根目录执行 `.\.venv\Scripts\python.exe scripts\bootstrap_mysql.py`。脚本隐藏读取管理员及三个项目账号密码；在任何写入前检查目标库和账号均不存在。输入确认短语后才创建。若发现已有目标则停止，交由人工核对，不覆盖。
4. 执行 `.\.venv\Scripts\python.exe scripts\configure_local.py`，仅输入三个项目账号密码，在本机生成被忽略的 `.env`。不要把 `.env` 发给他人。
5. 执行 `.\.venv\Scripts\python.exe -m flask --app app:create_app db-check`，验证开发账号连接。测试/性能账号验证将在接入相应环境后分别记录；不能拿开发账号成功冒充三套账号均成功。

MySQL DDL 不保证整体回滚。初始化若中途失败，保留现场，请核对已创建的对象；脚本不会自动删除或重建任何库。`.env` 已存在时配置工具拒绝覆盖。

## 清理防护

阶段一没有测试数据删除命令。后续任何清理逻辑必须调用 `scripts/database_guard.py`，同时验证环境、精确数据库名、项目账号、本机地址端口及显式确认的库名，并在连接后再次核对 `SELECT DATABASE(), CURRENT_USER()`。默认拒绝开发环境、root、远端数据库和任何不匹配配置。防护已有单元测试；它不是本阶段已执行真实数据库清理的证明。
