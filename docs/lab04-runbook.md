# 第四阶段本地运行与操作验收

## 使用现有配置启动

保留已有虚拟环境、三个数据库和本地.env，不需要重新安装或配置密码。以下命令在本机PowerShell运行：

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
.\.venv\Scripts\python.exe -m scripts.serve_local --port 5000
```

打开 http://127.0.0.1:5000/ 。启动器只读取既有.env，验证当前环境、数据库及项目专用账号后，以单进程、六线程Waitress启动；控制台只显示库名/账号/本地地址，不显示密码或连接串。默认development应显示community_dev/community_app。Ctrl+C停止。现有Flask命令仍可用于调试：

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app run --host 127.0.0.1 --port 5000 --no-debugger --no-reload
```

如当前PowerShell曾为测试设置APP_ENV，先明确选择本地人工验收环境，再启动：

```powershell
$env:APP_ENV = 'development'
```

本地启动器交付命令已实际在testing/community_test启动并返回HTTP200，见evidence/construction/lab04/local-launch.json；没有使用开发库执行自动化写入测试。

## 公开示例目录

开发库已有阶段三的公开示例分类、服务、时段和公告，没有默认密码账号。需要补充日期时可执行下列可重复命令，它仅补公开目录，保留已有记录：

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app seed-demo --base-date 2026-11-28 --days 2
```

选择尚未开始的时段；页面和表单为北京时间，数据库为UTC。已有结构版本001无需重新建表，启动不执行DDL；不存在DROP、重置账号或覆盖.env操作。需要更多未来时段也可由管理员在后台创建。

## 安全创建管理员

在本机运行可信CLI：

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app create-admin
```

依次输入自选用户名、邮箱、手机号，再按隐藏密码提示输入及确认密码。用户名3—20位英文字母/数字/下划线；密码8—32位且含字母和数字，邮箱及11位大陆手机号必须唯一。密码不要放在命令行、聊天、截图或仓库中。该命令不生成默认密码，也不要求root；公开注册只能创建普通用户。重复资料被拒绝，不会覆盖或提升已有账号。

## 人工操作验收顺序

1. 首页浏览服务与公告；查看分类、搜索和详情，选择未来时段。
2. 注册本人选择的普通测试账号并登录，修改个人资料；按字段提示验证错误反馈。
3. 提交一条预约，在本人详情和列表查看待处理状态；开始前可取消，再选择时段预约。
4. 退出后使用本机CLI创建的管理员登录，后台查到同一预约，确认或拒绝。已确认预约只在开始后允许完成；可以提前创建临近当前时间的时段，等待开始后完成，不能修改已有预约时段的时间绕过规则。
5. 用户重新登录可查看已完成及评价邀请，提交一次1—5分评价并查看历史。再次提交或访问他人的预约/邀请会被拒绝。
6. 后台新增/修改分类与服务、时段、公告，尝试下架和恢复；停用用户后其旧会话不能继续受保护操作。容量不可低于已消耗数，已完成仍计入。
7. 窄屏使用导航按钮；失败和空状态可查看验收画廊，真实网络故障复现用测试脚本，不在开发页面加入公开故障按钮。

## 复现自动化证据

以下脚本显式验证community_test与community_test_runner，测试前后清理会删除该专用测试库的合成数据；不会清理开发库。不要在同一个测试库同时运行两套会清理数据的测试。

```powershell
.\.venv\Scripts\python.exe -m scripts.run_stage04 local-regression --coverage
.\.venv\Scripts\python.exe -m scripts.browser_stage04 --gallery
```

第一条为pytest完整回归；第二条执行原56例、额外UI观察、截图及流程图渲染。Chrome使用现有缓存驱动，测试进程创建合成账号并在完成后清理，不为本地开发库设置公开演示密码。会话测试允许独立缩短配置，正式闲置仍1800秒。每次新建时间戳证据目录，不覆盖历史。

## 审阅材料

docs/stage04-acceptance.md为15项验收入口；docs/stage04-gallery.html提供31张真实截图；docs/lab04-test-summary.md有范围、覆盖率、并发与问题。dist/第四阶段验收材料.zip仅收集本阶段审阅文件及核心Web实现，使用原项目启动运行。
