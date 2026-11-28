"""仅打包本轮UAT补充材料，保留原第四阶段验收ZIP。"""
import csv
import hashlib
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, quote_plus

from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from scripts.package_stage04 import ROOT, git


def main():
    assert not git('status','--porcelain','--untracked-files=all'), 'Commit real results before packaging'
    head=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/main').split()[0]
    assert head==remote
    summary=json.loads((ROOT/'evidence/construction/lab04/uat/summary.json').read_text(encoding='utf-8'))
    assert summary['pytest']['passed']==217 and summary['browser']['passed']==56
    assert not git('diff','30329fd','HEAD','--name-only','--','app/domain/booking.py','app/services/booking.py','app/models/entities.py')
    paths=set()
    def add(name):
        p=ROOT/name
        assert p.is_file() and p.resolve().is_relative_to(ROOT.resolve()),name
        paths.add(p.relative_to(ROOT).as_posix())
    for name in ('docs/uat04-acceptance.md','docs/uat04-feedback.md','docs/uat04-traceability.csv','docs/uat04-test-cases.csv','docs/uat04-gallery.html','docs/stage04-acceptance.md','docs/lab04-ui-design.md','docs/requirements.md','docs/traceability.csv','docs/lab04-runbook.md','reports/construction/lab04.md','reports/testing/lab01.md','reports/testing/lab05-management.md','tests/mysql/test_uat04.py','scripts/browser_uat04.py','scripts/browser_stage04.py'):
        add(name)
    for name in git('diff','30329fd','HEAD','--name-only','--','app').splitlines():add(name)
    for directory in (summary['regression'],summary['browser_evidence'],'evidence/defects/github/uat04'):
        for p in (ROOT/directory).rglob('*'):
            if p.is_file() and 'htmlcov' not in p.parts:add(p.relative_to(ROOT).as_posix())
    for name in ('DEF-004.md','DEF-005.md','DEF-006.md','UAT04-verification.md','uat04-lifecycle.json','uat04-issues.json'):
        add('evidence/defects/'+name)
    add('evidence/testing/lab01/uat04-execution.csv')
    add('evidence/construction/lab04/uat/summary.json')
    add('evidence/construction/lab04/uat/layout-comparison.csv')
    comparisons=list(csv.DictReader((ROOT/'evidence/construction/lab04/uat/layout-comparison.csv').open(encoding='utf-8-sig',newline='')))
    for row in comparisons:
        add(row['before']);add(row['after'])
        add(Path(row['before']).parent.parent.as_posix()+'/summary.json')
    for p in (ROOT/summary['targeted_ui_evidence']).rglob('*'):
        if p.is_file():add(p.relative_to(ROOT).as_posix())
    secrets=set();settings=dotenv_values(ROOT/'.env')
    for key in ('DATABASE_URL','TEST_DATABASE_URL','PERF_DATABASE_URL'):
        if settings.get(key):
            password=make_url(settings[key]).password
            if password:secrets.update(x.encode() for x in (password,quote(password,safe=''),quote_plus(password)))
    if settings.get('SECRET_KEY'):secrets.add(settings['SECRET_KEY'].encode())
    payload={}
    for name in sorted(paths):
        assert not any(p.startswith('.env') or p in {'.tools','.venv','.git','private','__pycache__'} for p in name.split('/'))
        body=(ROOT/name).read_bytes()
        if any(s in body for s in secrets):raise RuntimeError('Secret matched; value hidden: '+name)
        if re.search(rb'(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)',body):raise RuntimeError('Credential pattern; content hidden: '+name)
        payload[name]=body
    proof={'recorded_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),'repository':git('remote','get-url','origin'),'local_commit':head,'remote_commit':remote,'identical':True,'worktree_clean':True,'baseline_30329fd_preserved':True,'core_state_and_transaction_sources_unchanged':True}
    payload['FINAL-GIT-VERIFICATION.json']=json.dumps(proof,ensure_ascii=False,indent=2).encode()
    payload['README-审阅导航.md']=f'''# 第四阶段人工验收补充修复包

先阅读docs/uat04-acceptance.md，再打开docs/uat04-gallery.html查看45组真实修复前后对照及额外交互截图。原30329fd、原208测试/56设计/31截图及旧验收ZIP仍保留，本包不替代原历史材料。

本轮217项pytest、原56例真实浏览器均通过；3个真实缺陷#4/#5/#6已关闭，3个易用性/功能改进完成；UAT-07需求评审完成，保留管理员手动完成，不计缺陷。没有进入正式重构或正式系统测试。

三浏览器与三实测CSS视口的相关页面共45组、21项额外交互观察不可加到217或56的测试总数。Firefox窄窗通过独立浏览器chrome限制调整得到真实375×667；没有注入被测应用布局。原失败的500px尝试保留在项目历史，画廊仅引用实际匹配尺寸的对照。

注册失败仅保留当前输入DOM。无JS/刷新/离开页面不回填密码；后端CSRF/验证/唯一性/哈希保持。包不含.env或真实凭据、工具/虚拟环境/开发库导出；只含本轮材料与变更源码，运行使用原项目。

最终正常推送版本{head}，远程与本地一致，见FINAL-GIT-VERIFICATION.json。manifest.json提供逐文件SHA256；旧dist/第四阶段验收材料.zip不被覆盖。
'''.encode()
    manifest={'package_id':'community-uat04-review','commit':head,'files':[{'path':p,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for p,b in payload.items()]}
    payload['manifest.json']=json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    directory=ROOT/'dist';directory.mkdir(exist_ok=True)
    target=directory/'第四阶段补充修复验收材料.zip'
    if target.exists():
        with zipfile.ZipFile(target) as z:assert json.loads(z.read('UAT04/manifest.json'))['package_id']==manifest['package_id']
    candidate=directory/'uat04-review.tmp.zip'
    with zipfile.ZipFile(candidate,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p,b in payload.items():z.writestr('UAT04/'+p,b)
    with zipfile.ZipFile(candidate) as z:
        assert z.testzip() is None
        for r in manifest['files']:assert hashlib.sha256(z.read('UAT04/'+r['path'])).hexdigest()==r['sha256']
    candidate.replace(target)
    record={'archive':str(target),'files':len(payload),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'head':head,'remote_identical':True,'secret_scan':'passed','crc_and_hashes':'passed'}
    (directory/'uat04-package-summary.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=True,indent=2))

if __name__=='__main__':main()
