# 第四阶段集中验收记录

> 最新人工验收补充见[UAT验收记录](uat04-acceptance.md)和[修复前后截图](uat04-gallery.html)：217项及原56例回归通过；本文件主体保留30329fd验收基线，旧统计和原图不覆盖。

本阶段完成构造实验四的实现与报告素材、测试实验一正式浏览器执行、测试实验三正式Web集成，并持续管理真实缺陷。全量208/208、原56浏览器例56/56通过；没有提前执行实验五正式重构，也没有宣称系统测试完成。

## 1. C4-1—C4-8逐项状态

| 编号 | 指导书内容 | 实际状态 | 关键材料 |
| --- | --- | --- | --- |
| C4-1 | 角色与典型场景 | 完成 | `docs/lab04-ui-design.md` |
| C4-2 | 页面结构、导航与跳转 | 完成 | `docs/diagrams/lab04-pages.png` |
| C4-3 | Flask/Jinja核心页面 | 完成（六模块） | `app/blueprints` |
| C4-4 | 表单验证与成功错误反馈 | 完成 | `app/web/forms.py` |
| C4-5 | 会话、Flask-Login与访问控制 | 完成 | `app/web/security.py` |
| C4-6 | 成功、失败与加载反馈 | 完成 | `app/static/js/site.js` |
| C4-7 | 跳转、提交与会话集成测试 | 完成 | `evidence/testing/lab03/web-integration.csv` |
| C4-8 | 实验报告 | 完整素材完成，最终合并Word待全部实验后汇编 | `reports/construction/lab04.md` |

报告是完整素材，个人信息由本人填写；两门课各五实验合并Word仍在最终交付阶段生成，不能把素材完成说成已提交Word。

## 2. 六模块功能

| 模块 | 已实现功能 | 关键源码 |
| --- | --- | --- |
| 用户管理 | 注册登录退出、资料、唯一性、密码哈希、闲置和停用 | `app/blueprints/auth.py` |
| 服务查询 | 分类、字面关键词、详情、北京时间时段及剩余名额 | `app/blueprints/catalog.py` |
| 在线预约 | 提交、本人记录、取消、防重复与幂等结果查询 | `app/blueprints/booking.py` |
| 公告资讯 | 已发布列表/详情/字面搜索、空状态、草稿404 | `app/blueprints/news.py` |
| 反馈评价 | 本人邀请、1—5分、提交一次、历史查询、归属检查 | `app/blueprints/feedback.py` |
| 后台管理 | 概览、用户停用恢复、分类/服务/时段管理、预约表驱动、公告维护 | `app/blueprints/admin.py` |

完整函数/路由与验证对应见lab04-module-functions.csv。

## 3. 用户流程及页面结构

`docs/lab04-ui-design.md`说明角色、典型与异常流程、模板继承及交互设计。`docs/diagrams/lab04-user-flow.png`、`lab04-admin-flow.png`、`lab04-pages.png`为与实际代码对应的三张图，均保留可编辑SVG。没有重新设计实验三数据库。

## 4. 实际页面截图

打开[截图画廊](stage04-gallery.html)，或[Markdown画廊](stage04-gallery.md)。共31张：含首页全页、注册登录、搜索、详情时段、预约表单/状态/成功、公告、邀请与评价、资料、六项后台、权限失败、空状态、真实闲置提示及375×667代表性页面。截图来自testing/community_test实际运行；没有设计稿或真实个人资料。

## 5. 表单、会话和安全

Flask-WTF全局CSRF，字段错误宏，后端最终验证，密码哈希；密码不trim。Flask-Login与线程安全sid活动表实现真正1800秒闲置超时，静态请求不续期，测试配置可缩短。当前本地单进程Waitress，重启旧sid失效；多进程共享会话不是本次部署范围。current_user决定actor_id/role，资源归属及后台角色均由服务端校验；停用账号不再访问受保护功能。next检查协议、主机、反斜线、控制字符和解析异常；Jinja自动转义；异常中文呈现，不公开SQL/连接串/堆栈。修改状态仅POST；详情为GET，GET退出/取消405。

## 6. 管理操作与事务一致性

后台状态变更仅调用BookingService.transition，复用原状态表。用户ID升序→服务ID升序→时段→记录，容量调整取得真实行锁后调用count_occupied。completed继续消耗名额，容量不能低于消耗；历史时段禁止改变时间/服务归属；服务/时段下架不删除历史，已有预约仍按规则处理。UTC存储与北京时间输入/输出已通过真实UI建时段及数据库检查。并发管理测试没有越过开发库权限，也没有DROP。

## 7. 原56例黑盒执行

注册37/37、搜索9/9、预约10/10，合计56/56通过，0失败/阻塞/未执行。原设计定义未改，只更新status/actual/evidence，原基线另存并保留Git历史。完整输入、预期、实际、HTTP/网络、DB及截图见`evidence/testing/lab01/execution.csv`及`evidence/construction/lab04/browser/20261127-205558-131414`。55条纯模块黑盒和pytest重叠，不能另加。

## 8. 真实网络异常与幂等

请求未到服务器：CDP实际离线，代理无预约POST，DB0；恢复查询未找到，刷新仍原键，重试DB1。写入成功但响应丢失：本地受控代理读取上游成功响应后关闭TCP，浏览器Network.loadingFailed，故障时DB1；查询找到，原键重试返回同一预约，仍DB1。故障控制只在测试Python进程，无生产公开故障入口；没有把后端错误码当网络故障。

## 9. 四集成点

用户身份→预约、服务/时段→预约、预约记录→后台、后台完成→评价邀请/评价均通过Web及浏览器闭环。22个验收观察点含正常、匿名、缺项、失效/不存在、权限、CSRF、重复等，详见lab04-integration.md和`evidence/testing/lab03/web-integration.csv`。逐请求日志实际记录HTTP、重定向、sid、CSRF是否提交及响应后的SQL行，不保存Token值。

## 10. 全量回归

208项通过、0失败/错误/跳过＝原175＋新增33；124项纯领域/基础工程＋84项真实MySQL/CLI/Web/管理服务及并发。最新批次`evidence/construction/lab04/runs/20261127-210955-836378-acceptance-with-http-db-evidence`，父提交66956ed6d59b4c9feabee7ac0ac8ccb189cb5228，实际app/tests哈希在run.json；浏览器批次父提交66956ed6d59b4c9feabee7ac0ac8ccb189cb5228。两批源码均与当前文件校验一致。开发库前后各表计数相同，测试仅写清community_test。

## 11. 当前覆盖率

所有app Python：语句1356/1448=93.65%；分支303/370=81.89%；零排除行。coverage组合指标91.25%不混称语句率。预约领域153/153语句、66/66分支不变；原正式白盒快照保留，不重复白盒工作。HTML/CSS/JS、独立浏览器不在此分母。范围与未覆盖位置详见lab04-test-summary.md。

## 12. GitHub与缺陷

真实增量：efb745b六模块、0672036补充异常复现、6f09544修复Issue #3、66956ed记录浏览器与208项回归、7027d23完成正式报告和集中证据；真实历史快照见evidence/construction/lab04/git-history.json，后续同步凭证提交由Git继续记录。Issue #3保留2失败→修复→回归→真实关闭；#1/#2仍关闭。状态见evidence/defects/stage04-lifecycle.json及github/stage04。已正常推送，Git内公开同步与完整历史审计快照分别是evidence/environment/stage04-github-sync.json、stage04-git-audit.json；最新最终HEAD核对在验收包FINAL-GIT-VERIFICATION.json及本机ignored的local-verification/github-sync/latest.json，避免提交包含自身哈希的逻辑矛盾。不强推、不伪造历史、不改仓库设置。

## 13. 报告与追踪

构造实验四：reports/construction/lab04.md；测试实验一：reports/testing/lab01.md；测试实验三：reports/testing/lab03.md；测试实验五持续管理：reports/testing/lab05-management.md。需求矩阵docs/traceability.csv及status.json逐条更新，C4、T1、T3本阶段有实证；T5仍持续。历史TDD、175项基线、Issue #1/#2及白盒证据均保留。

## 14. 本地运行与操作验收

按[本地验收说明](lab04-runbook.md)使用现有.env启动，公开示例数据可重复初始化，管理员密码在本机隐藏输入，不提供默认密码。交付启动器已在明确testing/community_test环境实际启动、返回HTTP200并停止自建进程；证据local-launch.json。浏览器功能测试服务器同样明确连接测试库。

## 15. 未完成事项与边界

当前阶段未发现尚未修复的产品缺陷。正式两种重构、50/100/200并发性能、完整三浏览器九组合兼容性、正式系统安全测试、最终质量评价及两份合并Word仍待后续阶段。没有用单元/浏览器功能成功代替系统测试结论。本地会话为单进程方案。第四阶段完成即停止，等待用户验收，未经授权不进入实验五及测试实验四。

## 人工验收后的UAT补充迭代

本轮217项自动测试及原56例浏览器回归均通过，三浏览器三尺寸相关布局实测通过。新增3个真实UI缺陷已关闭，3项改进完成；UAT-07评审完成并保留手动机制，不计缺陷。完整根因、修改文件、截图、安全限制与结果见docs/uat04-acceptance.md、docs/uat04-gallery.html及docs/uat04-traceability.csv；不算作正式重构或系统测试。历史统计属于30329fd验收基线，当前补充统计另存，旧原图/日志不覆盖。
