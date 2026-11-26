# 社区便民服务平台

本项目用于软件构造与软件质量保证与测试两门课程的联合实验。两门课程使用同一套系统和真实增量历史，各形成一份包含五次实验的 Word 报告。

当前为构造实验一：提供可启动的 Flask 基础工程、六模块边界、已确认需求和测试管理材料。注册、查询、预约等业务尚未实现；首页明确标注建设中。数据库未配置时可启动，不代表已通过数据库连接验证。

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

## 增量与安全约束

按实验一至五推进；每阶段完成后等待验收。密码通过本机隐藏输入生成 `.env`，不提交到 Git。开发、自动化测试、性能测试分库分账号；不对无关系统执行测试，不强制推送，不伪造缺陷、截图、测试结果或历史。
