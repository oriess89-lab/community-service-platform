# 第一阶段验收记录

本阶段完成构造实验一的基础工程、需求与过程材料，并启动测试实验五的前期管理。没有实现实验二及之后的预约规则、持久化或完整业务页面。已完成的本地工作与尚需人工完成的账号配置分别列示。

## 已完成工作

| 本阶段要求 | 实际状态 | 关键材料 |
| --- | --- | --- |
| 项目环境及依赖 | 项目内Python3.11虚拟环境已建立；依赖安装、检查、锁定完成 | requirements.txt、requirements-dev.txt、evidence/environment/dependency-install.txt |
| 统一规格和业务规则 | 已建立用户确认基线，包含最新五项技术补充 | docs/requirements.md |
| 六模块及优先级 | 完成模块范围、P0/P1和必须交付说明 | docs/requirements.md、docs/user-stories.md |
| 开发过程比较及选型 | 已说明增量与瀑布差异及课程适用性 | docs/development-process.md |
| Scrum及个人实践 | 角色、活动、产物及个人简化方式已说明，无虚构协作 | docs/development-process.md |
| 用户故事与验收 | 14条故事、验收条件和阶段对应 | docs/user-stories.md |
| 追踪矩阵 | 178行：原文目的/要求/提交/通用项133行，确认规格与故事45行；含71条原文编号要求 | docs/traceability.csv、docs/source-inventory.json |
| Flask基础工程 | 工厂、六个空业务Blueprint、首页、存活检查、CLI及模板继承已建立 | app/、README.md |
| 基础测试与真实启动 | 20项pytest通过；HTTP首页及health为200；三浏览器启动通过 | evidence/construction/lab01/ |
| Git初始化与提交 | 本地main、唯一origin已建立；实际提交以git-history为准 | docs/git-history.txt、.git/ |
| 总体测试计划 | 范围、方法、资源、进度、风险、统计口径、准入退出已建立 | docs/test-plan.md、docs/test-cases.csv |
| 报告素材与证据 | 构造一七项结构、测试五前期八项结构、原始证据已保存 | reports/construction/lab01.md、reports/testing/lab05-management.md |

## 需求矩阵本阶段状态

| 原文编号 | 状态 | 验证 |
| --- | --- | --- |
| C1-1 | 已落实 | 六模块及优先级文档、用户故事审查 |
| C1-2 | 已落实 | 开发过程比较与选型说明审查 |
| C1-3 | 已落实 | Scrum说明、个人方式及14条故事审查 |
| C1-4 | 已落实 | 工程结构、20项基础测试、真实HTTP与浏览器启动 |
| C1-5 | 本地提交完成；远程同步待认证 | 首次提交及后续证据提交见git-history |
| C1-6 | 报告素材完成；最终合并Word待后续编制 | reports/construction/lab01.md |
| C1目的及四项提交材料 | 本阶段已形成，最终Word仍需统一汇编 | 目录说明、故事、真实提交、小结 |
| T5-1 | 前期测试计划已完成，持续更新 | docs/test-plan.md |
| T5-2、T5-3 | 模板及生命周期已建立；真实Issue待实际缺陷及认证 | .github/ISSUE_TEMPLATE/bug_report.md、evidence/defects |
| T5-4 | 已建立统计口径，当前只统计基础测试 | JUnit、summary.json、test-cases.csv |
| T5-5—T5-7 | 前期素材已建立，最终报告/质量评价待系统测试 | reports/testing/lab05-management.md |
| C2—C5、T1—T4业务实验 | 未开始；等待对应增量 | 不提前填写通过 |

## 实际测试结果

2026-11-26 23:06:55 +08:00的pytest批次收集20项，20通过、0失败、0跳过，用时0.33秒。原始JUnit和控制台日志在evidence/construction/lab01/baseline；summary.json从JUnit解析生成，未手工填造。11组基础用例映射到20个含参数化实例，其余业务设计清单均未执行。pip check返回No broken requirements found。

2026-11-26 23:07:25至23:08:54 +08:00，在5051端口启动了真实Flask进程。首页与health均HTTP200；health明确返回not_configured和application_liveness_only，不声称MySQL账号已连接。进程验证后已停止。

| 浏览器 | 实际运行版本 | 基础页启动 | 实际viewport |
| --- | --- | --- | --- |
| Chrome | 157.0.8103.79 | 通过 | 1340×612 |
| Edge | 158.0.4370.33 | 通过 | 1332×624 |
| Firefox | 161.0 | 通过 | 1366×683 |

三个桌面截图文件名中的1366x768表示请求设置的窗口尺寸，并非实际内容viewport。Selenium/browser受窗口边框及缩放影响，真实viewport已记录在run.json。Chrome额外以CDP设置375×667 viewport完成基础页无横向溢出检查并截图。此处不算正式完整九组合兼容性验收。Firefox安装与Selenium自动管理得到的运行版本应以run.json为准。

真实截图在evidence/construction/lab01/20261126-230725，已经检查桌面和移动端基础页面。验证时未连接数据库、未创建业务表、未执行性能或业务安全验收。

## 运行命令

在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app run --host 127.0.0.1 --port 5000 --no-debugger --no-reload
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
```

第一条在独立终端运行，浏览器访问http://127.0.0.1:5000/；其余在另一终端执行。自动复核真实进程及浏览器可执行`.\.venv\Scripts\python.exe scripts\verify_stage01.py --browsers`，会新建证据批次而不覆盖原始截图。

## Git和材料保存

远程为https://github.com/oriess89-lab/community-service-platform.git，使用真实main提交，不改时间、不强推。安装的GitHub CLI为2.106.0，官方资产摘要已验证，位于被忽略的.tools。当前认证检查明确返回未登录，远程推送未完成。本地提交、证据与后续git-history更新保留为真实历史。

基础运行发生于首次提交前，run.json明确记录pre-commit工作树。baseline/verified-code-sha256.json记录app和tests文件摘要，与包含这些文件的首次提交建立对应，不虚构运行时已有提交ID。环境、依赖、测试、截图、需求和报告材料均在本项目内保存。

## 尚未完成及人工操作

MySQL服务已验证运行且握手版本8.0.43，但专用账号权限、建库及三套账号登录尚待用户在本机终端完成。操作见database/README.md。应用没有使用root，也没有未经用户输入密码就创建数据库。GitHub认证见docs/environment-setup.md；用户完成后才验证并正常推送。

上述人工项不阻塞当前无数据库基础工程验收，但必须在后续持久化阶段前解决。首次依赖下载被沙箱网络阻止，后经授权完成；根目录误建虚拟环境已清理并重建至项目内。没有把环境问题当产品缺陷，也未制造Issue。

## 下一步

等待用户验收本阶段，不进入构造实验二。通过后才针对预约核心规则开展真实TDD，继续补充模块结构图、耦合分析、具体黑白盒用例及证据。

## 2026年11月27日收尾补充

用户已原则验收第一阶段并授权收尾后进入实验二。现有GitHub认证核验有效，账号oriess89-lab具备push权限，Issues启用，未创建验证用的虚假Issue。审计两条完整提交历史、71个唯一blob，无禁止目录或本机密码/令牌命中，.env、.tools、.venv均被忽略。首次正常推送后，本地与远程main均为2ababdc41da3534378a24b28cf7d33a40abb79fd，见evidence/environment/github-sync/20261127-144731.json。

三套数据库均通过现有账号只读连接、SELECT 1及授权检查，版本8.0.43、utf8mb4；每个账号只获对应库权限，开发账号无DROP，test/perf账号仅在各自库获DROP。六次跨库USE全部被1044拒绝，未执行任何业务写入、建库或密码更改，见evidence/environment/mysql-isolation.json。此前“待认证/待配置”为历史快照，当前已解决，原始证据保留。

已重新检查需求、过程说明、14条故事、测试计划及两份前期报告素材正文，均包含实质内容。20项原测试继续定位为基础工程与基线测试；三浏览器首页访问仅为工具环境验证，不作为完整功能或兼容性结论。最终Word汇编与之后的业务实验仍按对应阶段完成。
