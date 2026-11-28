"""复用已通过的真实证据生成第五阶段集中记录及十实验素材索引。"""
import ast,csv,hashlib,json,re,subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
R1='evidence/construction/lab04/runs/20261128-124001-495727-c5-refactor1'
R2='evidence/construction/lab04/runs/20261128-124253-238691-c5-refactor2'
def load(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def write(p,s):
    f=ROOT/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s,encoding='utf-8')
def csv_write(p,rows):
    f=ROOT/p;f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def latest(pattern):return sorted(ROOT.glob(pattern))[-1].relative_to(ROOT).as_posix()
def code(p,name):
    source=(ROOT/p).read_text(encoding='utf-8-sig');node=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name)
    return '\n'.join(source.splitlines()[node.lineno-1:node.end_lineno])

def main():
    perf_path=latest('evidence/testing/lab04/performance/*/summary.json');perf=load(perf_path)
    browser_path=latest('evidence/testing/lab04/system-browser/*/summary.json');browser=load(browser_path)
    security_path=latest('evidence/testing/lab04/security/*/summary.json');security=load(security_path)
    r1,r2=load(R1+'/run.json'),load(R2+'/run.json')
    assert r1['passed']==r2['passed']==217 and security['new_passed']==5 and browser['passed']==9
    assert all(r['meets_requirements'] for r in perf['results'])
    for record in (r2,security,browser):
        assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in record['source_sha256'].items() if p.startswith('app/'))
    nodes={}
    for source in (R2+'/junit.xml',str(Path(security_path).parent/'junit.xml').replace('\\','/')):
        for n in ET.parse(ROOT/source).getroot().iter('testcase'):
            assert n.find('failure') is None and n.find('error') is None and n.find('skipped') is None
            key=n.attrib['classname']+'::'+n.attrib['name']
            # Historical JUnit URL redaction collapses six distinct guard inputs.
            # Preserve the original XML and distinguish their original execution order.
            if 'REDACTED_DATABASE_URL' in key:
                prefix=key
                ordinal=1+sum(k.startswith(prefix+'::redacted-parameter-') for k in nodes)
                key=prefix+f'::redacted-parameter-{ordinal}'
            assert key not in nodes
            nodes[key]={'node_id':key,'status':'通过','evidence':source}
    assert len(nodes)==222
    csv_write('evidence/construction/lab05/final-automated-inventory.csv',list(nodes.values()))
    csv_write('evidence/testing/lab04/performance/results-final.csv',[{k:r[k] for k in ('scenario','users','spawned_users','run_time_setting','duration_seconds','requests','average_ms','p90_ms','requests_per_second','failures','error_rate','final_bookings','over_capacity_slots','duplicate_active_groups','meets_requirements')} for r in perf['results']])
    csv_write('evidence/testing/lab04/compatibility.csv',[{'browser':r['browser'],'version':r['version'],'width':r['viewport']['width'],'height':r['viewport']['height'],'status':r['status'],'flow':'注册到手动完成及评价完整闭环','screenshot':str(Path(browser_path).parent/r['screenshot']).replace('\\','/'),'evidence':browser_path} for r in browser['records']])
    defect_rows=[]
    modules={1:'在线预约',2:'用户管理',3:'用户管理',4:'服务查询',5:'服务查询',6:'后台管理'}
    for i in range(1,7):
        p=f'evidence/defects/github/stage04/issue-{i}.json' if i<=3 else f'evidence/defects/github/uat04/issue-{i}.json'
        issue=load(p);assert issue['state']=='closed'
        defect_rows.append({'issue':i,'severity':'S2' if i==2 else 'S3','priority':'P1','module':modules[i],'state':issue['state'],'created_at':issue['created_at'],'closed_at':issue['closed_at'],'url':issue['html_url'],'evidence':p})
    csv_write('evidence/construction/lab05/defect-summary.csv',defect_rows)
    coverage=load(str(Path(security_path).parent/'coverage-combined.json').replace('\\','/'))['totals']
    summary={'baseline':'ecfcb4f','refactors':[{'method':'提取函数/消除重复','commit':'ee9ba73','regression':R1,'passed':217},{'method':'提取类（不可变时段变更值对象）','commit':'82a5645','regression':R2,'passed':217}],
             'app_source_commit':'82a564539f6c21e599004f1374cee8824d23b4b1','unique_automated_cases':222,'executed':222,'passed':222,'failed':0,'blocked':0,'not_run':0,
             'historical_browser_cases':56,'system_compatibility':{'total':9,'passed':9,'evidence':browser_path},'performance':perf_path,'security':security_path,
             'defects':{'total':6,'closed':6,'open':0,'S2':1,'S3':5,'P1':6,'module_counts':{'在线预约':1,'用户管理':2,'服务查询':2,'后台管理':1}},
             'coverage':coverage,'release':'建议课程本地演示/源码交付；不外推为生产容量或长期稳定性认证','final_word':'未生成，等待素材验收'}
    write('evidence/construction/lab05/summary.json',json.dumps(summary,ensure_ascii=False,indent=2))
    table='\n'.join(f"| {r['scenario']} | {r['users']} | {r['requests']} | {r['average_ms']:.0f} | {r['p90_ms']:.0f} | {r['requests_per_second']:.2f} | {r['error_rate']:.2%} | 达标 |" for r in perf['results'])
    comp='\n'.join(f"| {r['browser']} {r['version']} | {r['viewport']['width']}×{r['viewport']['height']} | 通过 |" for r in browser['records'])
    write('docs/lab05-refactoring.md',f'''# 两项正式重构记录

基线ecfcb4f与217项已验收测试复用，不把UAT修复或新增功能计为重构。

## R1 提取函数、消除重复

原app/web/common.py的CSRF、通用HTTP和数据库错误处理各自重复JSON/HTML内容协商三元表达式，状态、模板及字典契约分散，修改容易不一致。提取error_response，调用点只提供状态、标题与提示，响应键和HTTP语义不变。原文件与真实diff在evidence/construction/lab05/refactors/R1。

```python
{code('app/web/common.py','error_response')}
```

重构后217/217全量回归通过，证据{R1}，提交ee9ba73。维护同一响应契约的重复分支由3处收敛至1处，不声称获得未经测量的性能提升。

## R2 提取类

AdminService.save_slot混合输入类型/时区转换、历史不可变/容量检查、数据库锁顺序及写入职责。将普通数据及纯校验提取到不可变SlotUpdate值对象；服务继续保持原用户→服务→时段锁顺序，锁内读取真实记录，校验后统一写入。原utc_naive导入名保留兼容；没有改原预约状态表或完成机制，没有将ORM依赖移入领域层。原文件和实际服务diff在refactors/R2，新类为app/domain/slot_edit.py。

```python
{code('app/domain/slot_edit.py','SlotUpdate')}
```

原代码的capacity/active→时间→历史→消耗检查顺序、异常码、事务边界及容量算法保持不变；新对象仅接收普通值与已有Reservation快照，数据库职责留在服务，职责内聚更清楚。重构后217/217完整回归通过，证据{R2}，提交82a5645。核心validate_capacity文件未变，沿用已验收白盒分析，不重复该工作。
''')
    write('reports/construction/lab05.md',f'''# 实验五 软件重构与交付

姓名、学号、班级由本人补充。目的：对实际重复代码和职责混合实施至少两种保持行为的重构，再整合、验证和准备可复现源码交付。

R1提取统一错误响应函数，三处协商分支收敛一处；R2提取不可变SlotUpdate，将输入与约束同数据库事务编排分开。关键前后代码、动机、收益、原始diff和提交见docs/lab05-refactoring.md。两项各自后均217项全量通过，并保留ecfcb4f前基线。UAT功能/修复未计作正式重构。

最终应用版本82a5645，六模块在正式九组合中各完成注册、登录、查询、预约、后台手动确认/完成、唯一邀请与评价闭环；异常接口、归属和角色沿用同版本217项，新安全5项补齐后共222个唯一自动测试ID通过。最终语句覆盖{coverage['covered_lines']}/{coverage['num_statements']}={coverage['percent_statements_covered']:.2f}%，分支{coverage['covered_branches']}/{coverage['num_branches']}={coverage['percent_branches_covered']:.2f}%，零任意排除。

项目概述/模块/架构/数据库及部署复用README、docs/development-process.md、lab02-module-design.md、lab03-database-design.md、database目录与lab04-runbook.md；当前架构补充及最终复现见docs/final-deployment.md。八实体ORM结构001未改，性能库首次实际初始化、测试环境启动及已有CLI测试证明可复现；不为验证重建开发库或重置账号。

交付为小型最终源码ZIP，包含代码、数据库脚本、锁定依赖、项目文档及测试命令；排除.env、真实密码/Token、虚拟环境、工具、浏览器资料和证据大图。完整真实Git历史与原始测试证据保留在主仓库，正常推送后交付清单记录实际HEAD；不强推或重写历史。本阶段仅素材索引，不生成两份最终Word。真实不足：30秒短负载不等于长期生产可靠性，发布建议限课程本地演示。
''')
    write('reports/testing/lab04.md',f'''# 实验四 正式系统测试

姓名、学号、班级由本人补充。环境：Python3.11/MySQL8.0.43、Waitress、Locust2.47、真实Chrome/Edge/Firefox。应用源码为82a5645，当前app哈希与217回归、新安全5例和九组合一致；测试仅写community_test，负载仅写community_perf。旧56黑盒和四接口资料作为历史依据，不充当本阶段正式九组合。

## 功能与兼容性

九个环境组合均通过真实注册到用户评价闭环，同时检查匿名跳转、导航、搜索、详情、预约表单、状态更新、管理员手动完成、邀请唯一及页面无横向溢出；每组合仅一张代表截图。Chrome/Edge已通过结果按同应用字节复用，后续补齐Firefox，不重复成功组合。原始HTTP、实测视口、数据库结果及来源在{browser_path}。

| 浏览器 | 实测CSS视口 | 结果 |
| --- | --- | --- |
{comp}

## 性能

独立Waitress32线程、SQLAlchemy池64（每业务请求可能持有请求会话与事务会话各一个连接），无全局MySQL修改。数据200用户、12服务、300未来时段、每时段200容量；每用户0.5秒节拍，升压50用户/秒，每档运行30秒并等待在途请求排空。六档独立查询/预约加100用户混合，混合任务查询:预约=3:1。认证在200用户预热阶段完成并单独记录，业务指标含升压、业务请求和排空；不把认证混入业务分母。机器配置、真实升压人数、持续时间及原始CSV在{perf_path}。

| 场景 | 实际用户 | 完成请求 | 平均ms | P90ms | 吞吐req/s | 错误率 | 判断 |
| --- | --- | --- | --- | --- | --- | --- | --- |
{table}

每档均平均≤3000ms、错误率≤1%，实际业务拒绝0、系统错误0，超额时段0、重复有效预约0；纯预约及混合的最终成功预约HTTP数量与数据库记录数匹配。原周期CSV在CLI停止排空前可能已写最后快照；未改原CSV，最终表从Locust停止排空后的原始终端汇总提取（平均按其整数ms显示），同时保留周期快照及差异说明，不排除失败或业务拒绝，不重跑相同负载制造结果。

## 安全

新增5个用例实际验证3种SQL注入参数不能登录且服务查询按字面搜索、用户记录不变；预约备注/评价/公告存储XSS经Jinja转义，浏览器另验证脚本不执行；异步注册篡改CSRF返回400且零写入、无密码/Token回显。响应、输入、预期与SQL快照见{security_path}和tests/mysql/test_system_security.py。同应用版本217项中的缺CSRF、角色隔离、停用会话、横向预约/邀请越权、开放重定向、密码哈希与异步不回显直接复用；浏览器真实等待1.2秒在测试专用1秒闲置阈值后跳转登录，正式1800秒未改。安全结论限实际输入，不称为穷尽所有攻击。

## 结果与缺陷

本阶段未发现新的产品缺陷，原Issue1—6全部关闭；工具的JSON视口测量、Selenium共享控制器映射及Firefox JSON预览存储问题另记，不计产品缺陷。没有UI扩展或自动完成任务。功能、性能、九组合和已测安全满足课程要求，建议本地课程交付；短负载和单机环境不能外推生产持续容量。
''')
    management=f'''\n## 第五阶段测试管理收尾\n
范围/策略/资源/进度/风险复用docs/test-plan.md：领域/数据/服务/HTTP自底向上，黑盒、白盒、集成、系统分层；个人承担Scrum各角色，按验收增量推进。当前完成正式重构、九组合、七档真实负载和安全补测。原计划及实际批次保留，不重复抄成多份计划。

唯一自动用例统计主口径为稳定pytest node_id（模块、函数、参数）去重：222总数、222已执行、222通过、0失败、0阻塞、0未执行，通过率100%。217来自最终同版本R2全回归，新增5安全用例独立执行，证据app源码SHA全部一致，避免再次运行同范围；唯一清单evidence/construction/lab05/final-automated-inventory.csv。该数字是可执行自动用例定义，不声称是互不重叠的业务需求数量。

主用例台账26条是用例组索引，参数化实例不能按26原子场景理解。浏览器原56条独立编号历史全部通过；正式系统9项是相同业务在不同浏览器/视口的环境执行，性能7档是负载配置，均另表报告，不与222相加。55纯模块黑盒已包含在原pytest内。跨实验历史20→124→175→208→217及重复执行不累计成新用例。四集成点与22观察点也不额外加总。

缺陷6：S2=1、S3=5，P1=6；用户管理2、服务查询2、在线预约1、后台1；关闭6、未解决0。真实生命周期、创建/关闭UTC、模块、严重度及原始Issue/评论在evidence/construction/lab05/defect-summary.csv；前六个Issue保留，新阶段不制造缺陷。三项易用性改进和UAT-07决策不计缺陷，工具故障亦不计。

质量评价：222自动化、9正式组合、7性能档通过，安全实际负例和越权拒绝符合预期；无未解决产品缺陷。课程本地发布标准达到：P0业务闭环、无开放S1/S2、数据一致、关键性能达标、九组合及指定安全项通过、文档/源码可复现。建议课程本地演示/源码交付；不是生产长期稳定性认证。用户验收后统一生成两份各含五实验的Word，当前不宣称已提交最终Word。

个人总结：从模块规则到事务再到Web及系统，最重要的是统一需求、真实失败及按层证据；避免把测试次数、环境组合与覆盖重叠相加，也不将工具失败冒充缺陷。后续改进以实际风险为依据，当前按时交付优先，不追加无关优化。
'''
    p=ROOT/'reports/testing/lab05-management.md';base=p.read_text(encoding='utf-8-sig').split('\n## 第五阶段测试管理收尾\n')[0];write(p.relative_to(ROOT),base+management)
    matrix=list(csv.DictReader((ROOT/'docs/traceability.csv').open(encoding='utf-8-sig',newline='')));statuses=load('docs/traceability-status.json')
    for row in matrix:
        key=row['requirement_id']
        if key.startswith('C5-'):artifact='reports/construction/lab05.md;docs/lab05-refactoring.md;docs/final-deployment.md'
        elif key.startswith('T4-'):artifact='reports/testing/lab04.md'
        elif key.startswith('T5-'):artifact='reports/testing/lab05-management.md;evidence/construction/lab05/defect-summary.csv'
        else:
            match=re.match(r'([CT])([1-5])-',key)
            if match and (row['kind'] in {'purpose','submission'} or '后续阶段待实施' in row['status']):
                course='construction' if match[1]=='C' else 'testing';lab=int(match[2])
                artifact=f'reports/{course}/lab{lab:02d}.md'
                if course=='testing' and lab==5:artifact='reports/testing/lab05-management.md'
                assert (ROOT/artifact).is_file()
                patch={'status':'已验收阶段成果及报告素材完整保留；最终Word待统一汇编','artifact':artifact,'evidence':row['evidence'] or 'docs/stage05-acceptance.md'}
                row.update(patch);statuses[key]=patch
            continue
        patch={'status':'本阶段实际成果及完整报告素材完成；最终合并Word按用户要求待素材验收后生成','artifact':artifact,'evidence':'docs/stage05-acceptance.md;evidence/construction/lab05/summary.json'}
        row.update(patch);statuses[key]=patch
    for key in ('NFR-PERF-01','NFR-COMPAT-01','NFR-SEC-01','NFR-PROC-01','NFR-TEST-01','US-14'):
        patch={'status':'第五阶段对应实际验证及源码交付准备完成；最终Word待验收','artifact':'docs/stage05-acceptance.md','evidence':'evidence/construction/lab05/summary.json'}
        statuses[key]=patch
        for row in matrix:
            if row['requirement_id']==key:row.update(patch)
    csv_write('docs/traceability.csv',matrix);write('docs/traceability-status.json',json.dumps(statuses,ensure_ascii=False,indent=2))
    cases=list(csv.DictReader((ROOT/'docs/test-cases.csv').open(encoding='utf-8-sig',newline='')))
    for row in cases:
        if row['case_id'].startswith('TC-SYS-'):
            row.update(status='通过：正式系统验证',precondition='最终重构版本，测试/性能专用库',result_source='reports/testing/lab04.md;evidence/construction/lab05/summary.json',actual_result='正式九组合、同版本安全及真实七档性能证据，具体范围详报告')
    csv_write('docs/test-cases.csv',cases)
    indices=[]
    for course in ('construction','testing'):
        for lab in range(1,6):
            path=f'reports/{course}/lab{lab:02d}.md'
            if course=='testing' and lab==5:path='reports/testing/lab05-management.md'
            assert (ROOT/path).is_file()
            indices.append({'course':course,'lab':lab,'report_material':path,'status':'实际素材完成，待统一生成Word','key_assets':'docs/diagrams及对应报告引用的既有真实截图/原始日志；C5/T4/T5见stage05-acceptance.md'})
    csv_write('docs/final-report-materials.csv',indices)
    completion={
        'C5-1':'已识别三处响应重复及save_slot职责混合；lab05-refactoring.md',
        'C5-2':'提取函数、提取类；两次各217/217，真实diff与提交保留',
        'C5-3':'六模块接口整合，最终九组合业务与SQL闭环通过',
        'C5-4':'注册到评价端到端流程9/9，异常流程复用同版本回归',
        'C5-5':'README、架构/模块/数据库及final-deployment.md完整',
        'C5-6':'真实增量提交与正常推送；交付包记录最终HEAD核对',
        'C5-7':'小型源码包：代码、数据库脚本、依赖及部署说明；排除凭据',
        'C5-8':'构造lab05报告素材完成；合并Word按要求待验收后生成',
        'T4-1':'九组合端到端闭环，原56黑盒与异常证据按范围复用',
        'T4-2':'查询/预约各50、100、200，加混合100，共7档真实负载达标',
        'T4-3':'Chrome/Edge/Firefox×三实测视口正式9/9通过',
        'T4-4':'SQLi/XSS/CSRF/闲置/角色与越权实际测试通过',
        'T4-5':'汇总功能、性能、兼容、安全，建议课程本地发布',
        'T4-6':'系统报告素材、原始结果与缺陷记录完成；Word待汇编',
        'T5-1':'原总体计划落实范围、策略、资源、实际进度和风险',
        'T5-2':'6个真实GitHub Issues完整字段及历史证据保留',
        'T5-3':'原始失败→确认→提交修复→回归→关闭，6/6闭环',
        'T5-4':'222唯一自动用例、56浏览器另列；缺陷等级/模块/状态汇总',
        'T5-5':'管理报告素材含环境、执行、缺陷、结论及改进建议',
        'T5-6':'达到课程发布标准；短负载和本地部署适用范围明确',
        'T5-7':'总体计划、缺陷清单、管理报告、个人小结完成；Word待汇编',
    }
    check='\n'.join(f"| {key} | {value} |" for key,value in completion.items())
    write('docs/stage05-acceptance.md',f'''# 第五阶段集中验收

## 1. 指导书逐项状态

| 要求 | 完成状态 |
| --- | --- |
{check}

完整原文及成果路径仍在178条docs/traceability.csv，前四阶段和UAT证据保留；未重复审查已验收阶段。

## 2. 两项正式重构

R1提取统一错误响应函数，去除三处分散协商；提交ee9ba73，217/217。R2提取不可变SlotUpdate类，纯输入/历史/容量约束同锁与写入分开；提交82a5645，217/217。前后源码/diff、动机和收益见docs/lab05-refactoring.md及refactors/R1、R2。UAT修复未计入重构，外部规则不变。

## 3. 最终自动化与业务

同一app字节下，217最终回归＋仅新增5安全例＝222唯一自动node_id全部通过，0失败/阻塞/未执行。原56黑盒按已验收历史复用，不与222相加。最终版本正式九组合均实际注册、登录、查询、预约、管理员手动完成、邀请、评价闭环；用户与角色/异常接口在同版本217中验证。UAT-07手动完成保留，到期访问页面不自动完成。当前覆盖语句{coverage['covered_lines']}/{coverage['num_statements']}={coverage['percent_statements_covered']:.2f}%，分支{coverage['covered_branches']}/{coverage['num_branches']}={coverage['percent_branches_covered']:.2f}%，零排除。原白盒分析保持，无重复计算。

## 4. 实际性能

Waitress32线程/池64，独立community_perf，200用户、12服务、300时段×200容量。每档运行30秒、50用户/秒升压、每用户0.5秒节拍，认证单独预热。原始CSV和停止排空后的终端汇总均保留；以下采用最终完整汇总，解释周期CSV尾流差异，不删失败或业务拒绝。

| 场景 | 实际用户 | 完成请求 | 平均ms | P90ms | req/s | 错误率 | 结论 |
| --- | --- | --- | --- | --- | --- | --- | --- |
{table}

全部平均≤3秒、错误率≤1%；实际业务拒绝0，超额/重复有效预约0，最终成功预约HTTP数与数据库记录一致。机器、持续时间、升压及原始数据：{perf_path}。短时单机结果不等于生产长稳。

## 5. 正式九组合

| 浏览器 | 实测CSS视口 | 结果 |
| --- | --- | --- |
{comp}

每组合仅一张代表截图，HTTP/业务/SQL明细：{browser_path}。旧UAT45观察未直接冒充本次正式测试。工具问题修正后复用同app已完成组合，未重复成功组合；工具失败不计产品缺陷。

## 6. 安全

SQL注入3参数、存储XSS及异步CSRF新5项通过；同时复用相同app的密码/CSRF/角色/横纵向越权/停用/重定向测试。九组合另实际验证浏览器不执行脚本及真实闲置超时。输入、HTTP、SQL证据：{security_path}；只测试本地系统。

## 7. 测试与缺陷统计

可执行自动用例主口径222唯一ID：执行222、通过222、失败0、阻塞0、未执行0、通过率100%。主台账26是分组索引；56浏览器、9环境及7负载配置另列，不能跨层相加为独立业务用例总数。历史重复执行不增加用例数。清单final-automated-inventory.csv可核查。历史JUnit六条数据库隔离参数因URL脱敏重名，清单按原XML顺序补参数序号区分，原始结果不改；依据见tool-incidents.md。

真实产品缺陷总6、关闭6、开放0；S2=1/S3=5，P1=6；模块分布用户2、服务查询2、预约1、后台1。三项易用性与UAT-07不计缺陷。生命周期见evidence/construction/lab05/defect-summary.csv及已有GitHub原始记录。本阶段无新增产品缺陷，不制造Issue。

## 8. 发布建议

功能、指定性能、安全和正式九组合满足课程标准，建议课程本地演示及源码交付；不外推生产容量、长期稳定性或穷尽安全攻击。保留本地单进程会话部署约束。

## 9. Git与交付

真实重构提交ee9ba73、82a5645；后续系统测试/材料由Git继续记录，正常推送后源码包FINAL-GIT-VERIFICATION.json保存最终本地/远程HEAD。源码交付包仅代码/数据库脚本/文档/依赖，不制作阶段大型验收ZIP或HTML画廊。旧历史不覆盖、不强推，不含.env或真实凭据。

## 10. 两份Word准备

十实验素材索引docs/final-report-materials.csv：构造lab01—05、测试lab01—04及lab05-management全部有实质内容。类/ER/流程/白盒图及截图沿用原成果，新系统仅9张代表图，性能使用真实表格/CSV。个人信息留给本人补充。**按要求本阶段未生成最终Word**，等待系统结果和素材验收后各汇编五实验为两份Word。

## 11. 待办与关键路径

本阶段无未解决产品缺陷或未执行的指导书系统测试项；最终Word编制与最终交付需用户验收后授权。运行/架构/初始化见docs/final-deployment.md；重构报告reports/construction/lab05.md；系统reports/testing/lab04.md；管理reports/testing/lab05-management.md；原始总索引evidence/construction/lab05/summary.json。完成后停止等待验收。
''')
    print('Prepared C5/T4/T5 acceptance; 222 unique automated IDs, 9 combinations, 7 loads; Word not generated')

if __name__=='__main__':main()
