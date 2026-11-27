# 社区便民服务平台

本项目用于软件构造与软件质量保证与测试两门课程的联合实验。两门课程使用同一套系统和真实增量历史，各形成一份包含五次实验的 Word 报告。

当前已完成构造实验三：复用纯领域规则接入八实体ORM、Repository及真实MySQL事务，完成幂等、并发和回滚验证，保留前两阶段历史。六模块业务页面仍待实验四实现，首页保持建设中。开发/测试结构版本001已初始化，开发库有公开示例目录但没有默认密码账号。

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
.\.venv\Scripts\python.exe -m flask --app app:create_app run --host 127.0.0.1 --port 5000 --no-debugger --no-reload
```

浏览器打开 `http://127.0.0.1:5000/`。`/health` 仅验证应用存活，不探测数据库。停止服务使用 Ctrl+C。后续性能测试使用 Waitress，不把 Flask 开发服务器的结果当成最终性能结论。

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
```

默认pytest仅执行无需数据库的124项基线，MySQL用例明确跳过。要复现第三阶段175项完整测试与覆盖率，使用：

```powershell
.\.venv\Scripts\python.exe -m scripts.run_stage03 local-regression --coverage
```

该命令显式启用真实community_test，每例清理前核对专用库与身份；只读比较开发库前后计数。每次新建时间戳证据目录，不覆盖旧测试。测试不会清理开发库。现有库和.env已经配置，无需重新创建或重置；结构与示例命令见database/README.md。

MySQL 初始化与本机密码输入步骤见 [数据库说明](database/README.md)。现阶段不创建业务表。GitHub 浏览器认证见 [环境操作](docs/environment-setup.md)。

## 项目材料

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
- [集成测试当前进度](docs/lab03-integration-plan.md)

## 增量与安全约束

按实验一至五推进；每阶段完成后等待验收。密码通过本机隐藏输入生成 `.env`，不提交到 Git。开发、自动化测试、性能测试分库分账号；不对无关系统执行测试，不强制推送，不伪造缺陷、截图、测试结果或历史。
