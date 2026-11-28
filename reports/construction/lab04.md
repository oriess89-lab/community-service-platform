# 实验四：用户交互的软件构造

## 实验信息与目的

姓名：________　学号：________　班级：________。个人任务；真实执行时间及版本以证据为准。

将已完成的领域规则、MySQL持久化和事务服务接入完整Web用户交互，掌握用户场景、页面结构、Jinja2继承、Flask-WTF、Flask-Login、反馈设计和集成验证。保持六模块边界，不把SQL事务或另一套预约判断写进路由。

## 环境与用户场景

Windows、Python3.11、Flask3.1.3、MySQL8.0.43、utf8mb4、InnoDB，真实Chrome 157.0.8103.79。依赖和本地Bootstrap复用原锁定环境，无新增安装。普通用户注册登录→查询服务→预约→查看/按规则取消→收到邀请评价；管理员登录→概览/维护目录→确认/拒绝/完成预约→同事务邀请→公告维护。异常处理包含缺项、满额、开始后、无结果、匿名、越权、停用和网络结果不确定。完整角色分析见docs/lab04-ui-design.md。

## 页面结构及实现步骤

先搭建服务端身份、表单和模块路由，继承base.html统一导航、消息与页脚，admin/base.html进一步继承后台导航。再实现完整用户与后台页面、本地静态视觉和提交状态；最后以真实测试库执行Web集成、浏览器原56例和实际页面截图。用户、管理员流程及页面图见docs/diagrams/lab04-*.png与对应SVG；31张运行截图见docs/stage04-gallery.html。

| 模块 | 已实现功能 | 关键源码 |
| --- | --- | --- |
| 用户管理 | 注册登录退出、资料、唯一性、密码哈希、闲置和停用 | `app/blueprints/auth.py` |
| 服务查询 | 分类、字面关键词、详情、北京时间时段及剩余名额 | `app/blueprints/catalog.py` |
| 在线预约 | 提交、本人记录、取消、防重复与幂等结果查询 | `app/blueprints/booking.py` |
| 公告资讯 | 已发布列表/详情/字面搜索、空状态、草稿404 | `app/blueprints/news.py` |
| 反馈评价 | 本人邀请、1—5分、提交一次、历史查询、归属检查 | `app/blueprints/feedback.py` |
| 后台管理 | 概览、用户停用恢复、分类/服务/时段管理、预约表驱动、公告维护 | `app/blueprints/admin.py` |

样式主色#527D60、浅绿#E3ECDD、暖黄#F0DDA6、背景#F8F8F0、深绿文字#334B3B；圆角、间距、字段和状态标签统一。首页包含品牌、欢迎区、入口、热门服务和公告。移动端折叠菜单、单列表单，后台表格容器滚动；代表分辨率已截图，九组合测试留待系统阶段。

## 表单处理及关键代码

注册四字段与确认密码完整校验，预约隐藏ID/逻辑请求键及联系人/手机/备注经Flask-WTF校验。前端原生校验改善交互，服务端最终判定；CSRF全局启用，Jinja自动转义，RuleViolation映射中文业务原因。所有状态操作POST，危险操作确认，按钮加载及防重复；预约sessionStorage保存原请求键和内容，网络失败可查询再重试。

以下为实际BookingForm（与源码一致）：

```python
class BookingForm(FlaskForm):
    service_id = HiddenField(validators=[required, Regexp(r"^[1-9][0-9]*$")])
    slot_id = HiddenField(validators=[required, Regexp(r"^[1-9][0-9]*$")])
    request_key = HiddenField(validators=[required, Regexp(r"^[A-Za-z0-9_-]{8,64}$")])
    name = StringField("联系人", filters=[strip], validators=[required, Length(max=255, message="联系人最多255个字符。")])
    phone = StringField("联系电话", filters=[strip], validators=[required, phone_rule])
    notes = TextAreaField("备注（选填）", filters=[strip], validators=[Length(max=500, message="备注最多500个字符。")])
```

## 会话及访问控制

Flask-Login服务端加载当前用户且检查active；操作者从current_user取得，不相信actor_id/user_id/role表单。后台装饰器与业务服务双重管理员检查；预约和邀请检查归属。线程安全活动表持有随机sid、用户ID及monotonic最后活动时刻，正式闲置1800秒。真实浏览器测试仅将独立测试配置缩短2秒，实际等待2.266秒后跳转登录，Cookie有效期不变；另外测试持续活动后超时边界。当前本地单进程Waitress，重启旧会话失效。

安全跳转实际实现：

```python
def safe_next(value):
    if not isinstance(value, str):
        return None
    decoded = unquote(value)
    try:
        parsed = urlsplit(decoded)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded or any(ord(char) < 32 for char in decoded):
        return None
    return value
```

## 事务一致性与交互集成结果

后台预约状态委托已有BookingService.transition，复用表驱动规则、完成与邀请原子提交。新管理服务按用户→服务→时段顺序加锁，容量不得低于包括completed的已消耗数；历史时段时间/归属不变，停用/下架保留历史。UTC与Asia/Shanghai由表单、数据库和页面实际核对。

208/208自动测试通过（原175＋新增33），0错误/跳过；原56例浏览器56/56通过，四个指定Web集成点全部有HTTP、sid/CSRF与实际数据库快照，22个观察点是用例细化索引。两种真实网络故障均按原键重试且仅一条预约。另有后台真实表单管理、停用恢复、真实闲置及畸形next浏览器观察。证据：evidence/construction/lab04/runs/20261127-210955-836378-acceptance-with-http-db-evidence、evidence/construction/lab04/browser/20261127-205558-131414，详细表见docs/lab04-test-summary.md及evidence/testing/lab01、lab03。

## 实际问题、处理及总结

Windows参数化测试名称含URL分隔符，保存证据时错误：仅修正工具文件名后重跑，失败日志保留；Selenium视口导致按钮点击拦截，未发出POST，调整原生窗口并滚动后真实点击解决，不当作产品缺陷。真实DEF-003是合法凭据加畸形next触发urlsplit异常：两条失败保留，提交6f09544捕获解析异常，208项回归后Issue #3真实关闭，浏览器再验证正常站内返回。

本实验表明交互不仅是页面展示，身份、字段、网络不确定结果与事务状态必须贯通。原领域层无需重写即可被Web层复用；层次分离让错误定位和回归更清晰。当前覆盖率语句93.65%、分支81.89%，零任意排除；新增Web路径的未覆盖风险如实列出，后续系统测试继续验证。本报告素材完整，最终按课程要求与其他四次实验合并Word。

## 人工验收后的UAT补充迭代

本轮217项自动测试及原56例浏览器回归均通过，三浏览器三尺寸相关布局实测通过。新增3个真实UI缺陷已关闭，3项改进完成；UAT-07评审完成并保留手动机制，不计缺陷。完整根因、修改文件、截图、安全限制与结果见docs/uat04-acceptance.md、docs/uat04-gallery.html及docs/uat04-traceability.csv；不算作正式重构或系统测试。历史统计属于30329fd验收基线，当前补充统计另存，旧原图/日志不覆盖。
