"""从本轮真实日志生成UAT验收索引，不覆盖30329fd历史证据。"""
import csv
import hashlib
import html
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
AFTER='evidence/construction/lab04/uat/20261128-122154-494364-after'
REG='evidence/construction/lab04/runs/20261128-121851-972849-uat04-regression'
BB='evidence/construction/lab04/browser/20261128-122335-661638'

def load(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def write(p,s):
    f=ROOT/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s,encoding='utf-8')
def csv_write(p,rows):
    f=ROOT/p;f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    after=load(AFTER+'/summary.json');reg=load(REG+'/run.json');bb=load(BB+'/summary.json');issues=load('evidence/defects/uat04-lifecycle.json')
    assert reg['passed']==reg['tests']==217 and bb['passed']==bb['total']==56
    assert len(after['records'])==45 and len(after['functional'])==3 and all(x['state']=='closed' for x in issues['issues'])
    for record in (reg,bb,after):
        assert record['development_counts_unchanged']
        for p,h in record['source_sha256'].items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    old=[]
    for p in sorted((ROOT/'evidence/construction/lab04/uat').glob('*-before/summary.json')):
        for row in load(p.relative_to(ROOT).as_posix())['records']:
            m=row['metrics']['viewport']
            if [m['width'],m['height']]==row['requested_viewport']:old.append((p.parent.relative_to(ROOT).as_posix(),row))
    pairs=[]
    for row in after['records']:
        before=next((r for r in old if r[1]['browser']==row['browser'] and r[1]['page']==row['page'] and r[1]['requested_viewport']==row['requested_viewport']))
        pairs.append({'browser':row['browser'],'version':row['version'],'viewport':'×'.join(map(str,row['requested_viewport'])),'page':row['page'],
                      'before':before[0]+'/'+before[1]['screenshot'],'after':AFTER+'/'+row['screenshot'],'status':'通过：实测视口、单行、箭头留白、无标签重叠及横向溢出'})
    csv_write('evidence/construction/lab04/uat/layout-comparison.csv',pairs)
    executions=[]
    for case in bb['cases']:
        row=load(BB+'/'+case['evidence']);assert row['status']=='passed'
        executions.append({'case_id':case['case_id'],'expected':row['expected'],'status':'通过','actual_register_http':row.get('register_post_status',''),
                           'client_rejected':row.get('client_validation_rejected',''),'separate_server_probe':json.dumps(row.get('independent_browser_server_validation_probe'),ensure_ascii=False),
                           'actual_database':json.dumps(row['after'],ensure_ascii=False),'evidence':BB+'/'+case['evidence']})
    csv_write('evidence/testing/lab01/uat04-execution.csv',executions)
    summary={'classification':'第四阶段人工验收后缺陷修复与易用性迭代','baseline':'30329fde9c7a098d183eb4900774cb64edbb7fff',
             'fix_commit':'af5ef27','pytest':{'total':217,'passed':217,'baseline_preserved':208,'new':9},'browser':{'original_cases':56,'passed':56},
             'regression':REG,'browser_evidence':BB,'targeted_ui_evidence':AFTER,'targeted_layout_observations':45,'functional_observations':21,
             'defects':issues,'decision_UAT07':'需求评审完成，方案A保留管理员手动完成；不计缺陷','development_counts_unchanged':True}
    write('evidence/construction/lab04/uat/summary.json',json.dumps(summary,ensure_ascii=False,indent=2))
    grid=[]
    for row in pairs:
        title=f"{row['browser']} · {row['viewport']} · {row['page']}"
        grid.append(f'<article><h2>{html.escape(title)}</h2><div class="pair"><figure><figcaption>修复前</figcaption><a href="../{row["before"]}"><img loading="lazy" src="../{row["before"]}" alt="修复前"></a></figure><figure><figcaption>修复后</figcaption><a href="../{row["after"]}"><img loading="lazy" src="../{row["after"]}" alt="修复后"></a></figure></div></article>')
    for name in ('chrome-register-local-error','chrome-register-duplicate-retains-dom','edge-slots-descending','firefox-375-many-categories'):
        path=AFTER+'/screenshots/'+name+'.png'
        grid.append(f'<article><h2>{html.escape(name)}</h2><a href="../{path}"><img loading="lazy" src="../{path}" alt="额外交互证据"></a></article>')
    write('docs/uat04-gallery.html','<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>UAT修复前后实际截图</title><style>body{font:14px/1.7 "Microsoft YaHei",sans-serif;background:#f8f8f0;color:#334b3b;margin:24px}main{max-width:1300px;margin:auto}article{background:white;border:1px solid #e3ecdd;border-radius:16px;padding:18px;margin:24px 0}h2{font-size:17px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{margin:0}img{width:100%;max-height:500px;object-fit:contain;object-position:top}figcaption{padding:8px 0}@media(max-width:650px){.pair{grid-template-columns:1fr}}</style><main><h1>第四阶段UAT · 真实修复前后对照</h1><p>45组相关页面比较；点击原图查看细节。测试库合成数据。此为缺陷回归，不是正式系统兼容性报告。</p>'+''.join(grid)+'</main></html>')
    rows=[
        ('UAT-01','真实缺陷 #4','修复','输入框width:100%参与flex挤压按钮，桌面缺nowrap','app/static/css/site.css','按钮不收缩且单行，输入可伸缩；375纵向布局'),
        ('UAT-02','真实缺陷 #5','修复','模板category-tabs/selected与CSS已有category-chips/active不对应','app/templates/catalog/list.html;app/static/css/site.css','分类标题、圆角间距和绿色选中；关键词组合及多标签换行通过'),
        ('UAT-03','易用性 IMP-001','完成','原宏含两个局部链接，卡片其余区域无导航','app/templates/macros.html;app/static/css/site.css','单一整卡锚点，无嵌套链接；边角点击及首页/列表键盘Enter通过'),
        ('UAT-04','易用性 IMP-002','完成（保留安全降级限制）','同步POST失败会重绘页面；PasswordField默认不回显密码','app/blueprints/auth.py;app/static/js/site.js;app/templates/auth/register.html','即时/失焦验证、同页异步400/409；当前DOM输入保留，HTML/存储/会话无明文密码；无JS仍安全重绘'),
        ('UAT-05','真实缺陷 #6','修复','共用padding覆盖Bootstrap下拉箭头留白，筛选框无最小宽度','app/templates/admin/bookings.html;app/static/css/site.css','恢复44px右留白和160px最小宽度；筛选及选中保留'),
        ('UAT-06','功能改进 IMP-003','完成','原查询只按开始时间降序，无可选排序和次级键','app/blueprints/admin.py;app/templates/admin/slots.html','默认升序，白名单asc/desc，时间+ID稳定排序，切换保留参数'),
        ('UAT-07','需求评审 DEC-001','评审完成，方案A','时段结束不能证明服务实际完成，需管理员确认真实性','app/templates/feedback/list.html;docs/uat04-feedback.md','保留原状态、时间条件、事务与唯一评价邀请；不引入自动完成')]
    csv_write('docs/uat04-traceability.csv',[{'uat':a,'classification':b,'status':c,'cause_or_decision':d,'files':e,'actual_result':f,'evidence':'evidence/construction/lab04/uat/summary.json'} for a,b,c,d,e,f in rows])
    table='\n'.join(f'| {a} | {b} | {c} | {d} | `{e}` | {f} |' for a,b,c,d,e,f in rows)
    cov=load(REG+'/coverage.json')['totals']
    report=f'''# 第四阶段人工验收补充修复记录

基线30329fd原验收通过，人工操作再发现UI/易用性反馈；本轮保留原208项、56设计、31原图、旧验收包和全部历史。此轮属于人工验收后缺陷修复/易用性迭代，不属于构造实验五正式重构，也不宣称测试实验四正式系统测试完成。

## 七项反馈处理

| 编号 | 性质 | 状态 | 根因/决策 | 修改文件 | 实际结果 |
| --- | --- | --- | --- | --- | --- |
{table}

## 真实视觉与交互证据

打开[修复前后画廊](uat04-gallery.html)。Chrome157、Edge158、Firefox161均在1920×1080、1366×768、375×667真实CSS视口验证服务列表、公告搜索、首页卡片、后台预约、时段五个相关页面，共45组观察；各浏览器另外7项交互检查通过。不是整套系统功能/性能/兼容性测试，只是受影响组件的缺陷回归。

检查了搜索按钮文本行数、下拉右留白、标签包围盒不相交、整页无横向溢出；多分类增加18个合成标签验证自然换行。真实点击卡片边角及键盘Enter检查首页和列表宏。状态confirmed筛选及原selected有效；时段默认升序、降序、同开始时间ID次级排序和查询参数保留均通过。真实截图由浏览器生成并人工查看代表性桌面、手机、下拉和排序结果，不能仅以pytest通过代替视觉检查。

第一次Firefox窄窗实际500px已如实保留，未计为375通过；最终只解除独立自动化浏览器自身chrome最小窗口宽度，不修改被测页面DOM/CSS，实际innerWidth/innerHeight逐页确认为375/667。尝试显示缩放未解决的旧记录未覆盖。工具参数尝试和Firefox换页关闭代理连接的异常不作为产品缺陷；后者由测试代理捕获ConnectionAbortedError，不涉及生产路由。

## 注册体验及安全边界

前端校验用户名、密码强度/长度、确认一致、邮箱和手机，输入/失焦提示；后端Flask-WTF、CSRF、唯一性和哈希仍为最终判断。异步失败保持当前输入DOM，无密码写入localStorage、sessionStorage、Cookie、服务端session、返回HTML或业务日志；后台JSON只返回错误文字/字段名，不返回输入值。三浏览器实际验证客户端拒绝及重复账号409后原密码仍在当前输入框、DOM属性和HTML不回显、存储及解码Cookie不含密码。成功清空密码并跳转登录。

无JS降级仍使用原HTML POST：成功302，字段错误400，重复409，PasswordField不回显；由Flask测试客户端验证。**刷新、离开页面或无JS完整页面重绘后密码不会保留**，这是安全降级限制，未为保留密码持久化秘密。客户端规则仅改善反馈，必要时绕过客户端的测试请求仍被服务器400拒绝，缺CSRF也400。

## 回归与隔离

217/217 pytest通过＝原208＋必要新增9；0失败/错误/跳过。新增覆盖异步成功/非法输入、重复/CSRF/无JS响应、角色注入、哈希/不回显、稳定排序、分类及单链接。证据`{REG}`。语句{cov['covered_lines']}/{cov['num_statements']}={cov['percent_statements_covered']:.2f}%，分支{cov['covered_branches']}/{cov['num_branches']}={cov['percent_branches_covered']:.2f}%，排除行0；仅app Python，CSS/JS由真实浏览器验证，不折算代码覆盖率。

原56例再次56/56通过：注册37、搜索9、预约10，证据`{BB}`。用例输入和预期定义未改，新执行表`evidence/testing/lab01/uat04-execution.csv`。异步有效POST200后页面跳转登录；客户端拒绝的负例另由同一浏览器用相同表单和有效CSRF发出真实HTTP负例，独立验证后端400。日志明确区分UI拒绝和该探测，不说点击本身发出了400。新日志密码输入脱敏，原设计及历史记录保持不变。

旧预约规则、事务、行锁、幂等和四个集成点随原208回归保留，两种真实网络故障也再通过。开发库已经包含本人人工验收数据，测试前后计数完全一致；没有假设它仍为空，也没有写入/清理开发数据。所有自动化写入及清理限定community_test。

## 缺陷与Git

真实缺陷Issue #4、#5、#6各有30329fd修复前证据，修复af5ef27，217/56及相关三浏览器回归后真实关闭；GitHub API状态和验证评论在evidence/defects/github/uat04，原#1～#3与证据保留。3项改进和UAT-07不计产品缺陷；本轮新增3，累计6项真实缺陷已关闭。

真实开发提交：9a08057保存复现，af5ef27修复及改进，后续材料和同步由Git正常提交；完整远程HEAD取证在新验收包FINAL-GIT-VERIFICATION.json。未强推或伪造历史。

## UAT-07决策及未完成事项

需求评审完成，确认方案A保留手动完成：预约结束不等于服务真实完成，管理员确认保证状态真实性并维持后台→评价流程一致。原完成条件、状态表、事务及唯一邀请不变，无自动到期更新、定时器、调度器或页面访问自动完成。用户提示为“服务完成并经管理员确认后，即可提交评价”；后台显示起止时间、当前状态及可执行操作。

本轮无尚未修复的已确认产品缺陷；注册无JS/刷新时的安全限制如上。正式重构、正式系统性能/安全/完整兼容性及最终两份合并Word仍按原阶段授权边界等待，本轮完成后停止验收。
'''
    write('docs/uat04-acceptance.md',report)
    marker='\n## 人工验收后的UAT补充迭代\n'
    note='\n本轮217项自动测试及原56例浏览器回归均通过，三浏览器三尺寸相关布局实测通过。新增3个真实UI缺陷已关闭，3项改进完成；UAT-07评审完成并保留手动机制，不计缺陷。完整根因、修改文件、截图、安全限制与结果见docs/uat04-acceptance.md、docs/uat04-gallery.html及docs/uat04-traceability.csv；不算作正式重构或系统测试。历史统计属于30329fd验收基线，当前补充统计另存，旧原图/日志不覆盖。\n'
    for p in ('docs/stage04-acceptance.md','docs/lab04-ui-design.md','docs/requirements.md','docs/test-plan.md','reports/construction/lab04.md','reports/testing/lab01.md','reports/testing/lab05-management.md'):
        base=(ROOT/p).read_text(encoding='utf-8-sig').split(marker)[0]
        write(p,base+marker+note)
    matrix=list(csv.DictReader((ROOT/'docs/traceability.csv').open(encoding='utf-8-sig',newline='')))
    statuses=load('docs/traceability-status.json')
    selected={f'C4-{n}' for n in (2,3,4,6,7,8)}|{'NFR-UX-01','FR-AUTH-01','FR-CAT-01','FR-ADMIN-01','T1-5','T1-6','T1-7','T5-2','T5-3'}
    for row in matrix:
        if row['requirement_id'] in selected:
            patch={'status':'原验收保留；UAT补充217/56回归和相关布局验证通过，正式重构/系统测试及最终Word仍后续',
                   'artifact':row['artifact']+';docs/uat04-acceptance.md;docs/uat04-traceability.csv','evidence':row['evidence']+';evidence/construction/lab04/uat/summary.json'}
            row.update(patch);statuses[row['requirement_id']]=patch
    assert len(matrix)==178
    csv_write('docs/traceability.csv',matrix)
    write('docs/traceability-status.json',json.dumps(statuses,ensure_ascii=False,indent=2))
    print('UAT report: 217 pytest, 56 original browser cases, 45 targeted layouts, 3 defects closed, 3 improvements, UAT07 decision retained')

if __name__=='__main__':main()
