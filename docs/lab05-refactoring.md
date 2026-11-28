# 两项正式重构记录

基线ecfcb4f与217项已验收测试复用，不把UAT修复或新增功能计为重构。

## R1 提取函数、消除重复

原app/web/common.py的CSRF、通用HTTP和数据库错误处理各自重复JSON/HTML内容协商三元表达式，状态、模板及字典契约分散，修改容易不一致。提取error_response，调用点只提供状态、标题与提示，响应键和HTTP语义不变。原文件与真实diff在evidence/construction/lab05/refactors/R1。

```python
def error_response(status, title, text):
    """统一HTTP错误的内容协商，保持JSON键及HTML模板契约。"""
    if json_request():
        return jsonify(ok=False, message=text), status
    return render_template("error.html", code=status, title=title, message=text), status
```

重构后217/217全量回归通过，证据evidence/construction/lab04/runs/20261128-124001-495727-c5-refactor1，提交ee9ba73。维护同一响应契约的重复分支由3处收敛至1处，不声称获得未经测量的性能提升。

## R2 提取类

AdminService.save_slot混合输入类型/时区转换、历史不可变/容量检查、数据库锁顺序及写入职责。将普通数据及纯校验提取到不可变SlotUpdate值对象；服务继续保持原用户→服务→时段锁顺序，锁内读取真实记录，校验后统一写入。原utc_naive导入名保留兼容；没有改原预约状态表或完成机制，没有将ORM依赖移入领域层。原文件和实际服务diff在refactors/R2，新类为app/domain/slot_edit.py。

```python
class SlotUpdate:
    service_id: int
    starts_at: datetime
    ends_at: datetime
    capacity: int
    active: bool

    @classmethod
    def from_input(cls, service_id, starts_at, ends_at, capacity, active):
        if type(capacity) is not int or capacity < 0 or type(active) is not bool:
            raise RuleViolation("INVALID_CAPACITY")
        start, end = utc_naive(starts_at), utc_naive(ends_at)
        if start >= end:
            raise RuleViolation("INVALID_TIME_RANGE")
        return cls(service_id, start, end, capacity, active)

    def validate_existing(self, slot_id, service_id, starts_at, ends_at, reservations):
        if reservations and (service_id != self.service_id or starts_at != self.starts_at or ends_at != self.ends_at):
            raise RuleViolation("SLOT_HAS_HISTORY")
        consumed = count_occupied(reservations, slot_id) if slot_id else 0
        if self.capacity < consumed:
            raise RuleViolation("CAPACITY_BELOW_OCCUPIED")
```

原代码的capacity/active→时间→历史→消耗检查顺序、异常码、事务边界及容量算法保持不变；新对象仅接收普通值与已有Reservation快照，数据库职责留在服务，职责内聚更清楚。重构后217/217完整回归通过，证据evidence/construction/lab04/runs/20261128-124253-238691-c5-refactor2，提交82a5645。核心validate_capacity文件未变，沿用已验收白盒分析，不重复该工作。
