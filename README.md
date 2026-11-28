# 社区便民服务平台

本项目用于软件构造与软件质量保证与测试两门课程的联合实验。两门课程使用同一套系统和真实增量历史，各形成一份包含五次实验的 Word 报告。

当前完成第五阶段的正式重构、系统测试和测试管理素材。两项重构各自217项全量回归通过，同应用版本补充5项安全测试后共222个自动化用例通过；正式九组合均完成业务闭环，七档真实Locust负载满足平均响应≤3秒、错误率≤1%。原56项浏览器黑盒、四个Web集成点及全部历史证据保留，不跨层相加用例数。三库结构001不变，预约仍由管理员手动完成。本阶段等待验收，按要求尚未生成最终两份Word。

## 环境与安装

Windows、Python 3.11、MySQL 8.0。首次安装：

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements.in`/`requirements-dev.in` 记录选型范围；两个 `.txt` 文件锁定实际验证的环境。运行不要求激活 PowerShell 虚拟环境，也不需要修改系统执行策略。

## 启动和检查

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_local --port 5000
```

浏览器打开 `http://127.0.0.1:5000/`。启动器读取现有.env并核对专用数据库身份，以单进程Waitress运行；`/health`仅验证应用存活。停止使用Ctrl+C。[运行、示例数据及隐藏输入管理员创建](docs/lab04-runbook.md)；[最终架构、部署与系统测试命令](docs/final-deployment.md)。

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
```

默认pytest执行无需数据库的124项基线，98项MySQL用例明确跳过。要复现当前222项完整测试与覆盖率，使用：

```powershell
.\.venv\Scripts\python.exe -m scripts.run_stage04 local-regression --coverage
.\.venv\Scripts\python.exe -m scripts.system_browser_stage05
```

该命令显式启用真实community_test，每例清理前核对专用库与身份；只读比较开发库前后计数。每次新建时间戳证据目录，不覆盖旧测试。测试不会清理开发库。现有库和.env已经配置，无需重新创建或重置；结构与示例命令见database/README.md。

历史MySQL初始化与本机密码输入说明见[数据库说明](database/README.md)。当前已有结构与认证，无需重新创建数据库、账号或.env；启动不执行DDL。历史GitHub认证步骤见[环境操作](docs/environment-setup.md)。

## 项目材料

- [第五阶段集中验收、真实性能及九组合结果](docs/stage05-acceptance.md)
- [正式重构前后代码与回归](docs/lab05-refactoring.md)
- [十次实验最终Word素材索引](docs/final-report-materials.csv)
- [系统测试报告素材](reports/testing/lab04.md)
- [测试管理收尾素材](reports/testing/lab05-management.md)

- [最新UAT补充验收（217项/56例、3缺陷与3改进）](docs/uat04-acceptance.md)
- [UAT修复前后实际截图](docs/uat04-gallery.html)

- [第四阶段集中验收](docs/stage04-acceptance.md)
- [31张真实页面截图画廊](docs/stage04-gallery.html)
- [本地运行与人工验收](docs/lab04-runbook.md)
- [第四阶段功能、回归与覆盖率](docs/lab04-test-summary.md)
- [正式Web集成](docs/lab04-integration.md)
- [统一需求与确认规则](docs/requirements.md)
- [优先级与用户故事](docs/user-stories.md)
- [开发过程和目录职责](docs/development-process.md)
- [需求追踪矩阵](docs/traceability.csv)
- [两份指导书原文结构索引](docs/source-inventory.json)
- [总体测试计划](docs/test-plan.md)
- [测试用例清单](docs/test-cases.csv)
- [证据管理](docs/evidence-policy.md)
- [构造实验一报告素材](reports/construction/lab01.md)
- [测试实验五前期素材](reports/testing/lab05-management.md)
- [阶段一验收记录](docs/stage01-acceptance.md)
- [阶段二验收记录](docs/stage02-acceptance.md)
- [模块结构与耦合设计](docs/lab02-module-design.md)
- [TDD与回归证据](docs/lab02-tdd.md)
- [黑盒设计及执行范围](docs/lab02-blackbox.md)
- [白盒准备](docs/lab02-whitebox.md)
- [第三阶段验收入口](docs/stage03-acceptance.md)
- [类模型与数据库设计](docs/lab03-database-design.md)
- [契约及事务](docs/lab03-contracts.md)
- [第三阶段实际测试摘要](docs/lab03-test-summary.md)
- [正式白盒报告依据](docs/lab03-whitebox-formal.md)
- [阶段三集成准备（历史）](docs/lab03-integration-plan.md)

## 增量与安全约束

按实验一至五推进；每阶段完成后等待验收。密码通过本机隐藏输入生成 `.env`，不提交到 Git。开发、自动化测试、性能测试分库分账号；不对无关系统执行测试，不强制推送，不伪造缺陷、截图、测试结果或历史。
