# 最终架构、部署与演示

项目为本地Python3.11＋Flask＋MySQL8.0.43的六模块社区便民服务平台。保留暖绿/暖白界面，不增加外部短信、邮件、支付、地图、调度器或自动完成预约。

## 当前架构与模块

浏览器/Jinja2/Flask-WTF → 六模块Blueprint与Flask-Login → UserService、BookingService、ReviewService、AdminService → Repository/SQLAlchemy → MySQL InnoDB。纯预约规则和状态表在app/domain/booking.py，保持已验收白盒目标代码；新增不可变SlotUpdate仅持普通数据和时段变更纯校验，SQL和锁仍在AdminService。HTTP错误内容协商由error_response统一。类/ER与第三范式沿用docs/lab03-database-design.md、database/data-dictionary.md；结构001没有变化。

用户：注册登录退出、个人资料；服务：分类/搜索/详情/时段；预约：本人提交/查询/取消/幂等；公告：已发布浏览/搜索；评价：已完成后本人邀请与唯一评价；后台：用户、目录、时段稳定排序、预约状态和公告管理。权限、CSRF、资源归属始终服务端检查。完成保持管理员手动确认，时段结束或浏览页面不触发完成。

## 本机已配置环境运行

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
.\.venv\Scripts\python.exe -m scripts.serve_local --port 5000
```

访问http://127.0.0.1:5000。默认development使用现有.env及community_app，单进程6线程Waitress，Ctrl+C停止。不会初始化表、清理数据或覆盖.env。正式闲置1800秒，服务端记录活动；单进程是当前本地部署约束。指南lab04-runbook.md给出公开示例、时间换算和本机隐藏密码创建管理员。人工验收开发数据保持原样。

## 新机器复现（仅首次）

Python3.11创建.venv并安装requirements-dev.txt锁定依赖；本机已有环境无需重做。参考database/README.md，由管理员在本机隐藏输入配置三库三项目账号，使用scripts/configure_local.py生成未入Git的.env。现有库/账号工具拒绝覆盖，不使用应用root账号；开发账号不增加DROP。

空目标库使用明确环境APP_ENV（development/testing/performance）的`.\.venv\Scripts\python.exe -m flask --app app:create_app schema-init`；结构001脚本和ORM一致，未知/部分结构拒绝隐式改变。性能库本轮实际首次initialized_v001，重复初始化实际返回already_current（evidence/construction/lab05/reproducibility.json）；此前开发/测试初始化与CLI回归证据可复用。公开目录可用`.\.venv\Scripts\python.exe -m flask --app app:create_app seed-demo --base-date 2026-11-29 --days 2`，只补缺项，不创建默认密码账号。管理员通过`.\.venv\Scripts\python.exe -m flask --app app:create_app create-admin`在本机隐藏输入，不在聊天/命令参数/仓库传密码。

演示：居民注册登录→搜索服务→选择未来时段→预约→管理员查询确认；到开始时间后手动完成→居民邀请和评价。结束不等于实际服务完成，不通过改历史时段时间绕过条件。无法等待时，参考已保存正式系统测试的测试专用业务时钟结果；不修改正式时钟或状态规则。

## 测试命令

```powershell
.\.venv\Scripts\python.exe -m scripts.run_stage04 final-regression --coverage
.\.venv\Scripts\python.exe -m scripts.system_browser_stage05
.\.venv\Scripts\python.exe -m scripts.perf_stage05
.\.venv\Scripts\python.exe -m scripts.reconcile_perf_stage05
```

当前全量包含222自动测试，默认pytest不启用真实MySQL时跳过相应数据库用例；run_stage04显式启用community_test。正式系统浏览器每种独立进程，实测3×3 CSS视口、每组合一张图；仅工具中允许测试时钟与短闲置。Locust独立Waitress使用community_perf，清理仅性能库合成数据，预认证Cookie/CSRF临时文件在ignored/private并在结束删除。不要同时运行会清理同一测试库的两套测试。按已有结果复用，不为不同报告重复执行。

## 交付边界

最终源码ZIP只含代码、SQL、锁定依赖、测试/部署说明及报告Markdown素材，不包含.env、真实凭据、虚拟环境、工具、缓存或大图。真实Git历史和原始证据在唯一主仓库保留；源码包记录精确提交和远程HEAD。本阶段不生成两份最终Word；十实验素材见final-report-materials.csv，验收后统一汇编。
