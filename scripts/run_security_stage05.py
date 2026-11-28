"""同一最终应用版本复用217项回归，仅执行5项新增安全测试并合并覆盖率。"""
import hashlib,json,os,re,subprocess,sys
from datetime import datetime,timedelta,timezone
from pathlib import Path
from xml.etree import ElementTree as ET
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'evidence/testing/lab04/security'/datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
folder.mkdir(parents=True)
baseline=ROOT/'evidence/construction/lab04/runs/20261128-124253-238691-c5-refactor2'
prior=json.loads((baseline/'run.json').read_text(encoding='utf-8'))
for name,digest in prior['source_sha256'].items():
    if name.startswith('app/'):assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
command=[sys.executable,'-m','pytest','tests/mysql/test_system_security.py','-v',f'--junitxml={folder/"junit.xml"}',
         '--cov=app','--cov-branch','--cov-append',f'--cov-report=json:{folder/"coverage-combined.json"}','--cov-report=term-missing']
p=subprocess.run(command,cwd=ROOT,env=dict(os.environ,COMMUNITY_MYSQL_TESTS='1',PYTHONUTF8='1',STAGE04_EVIDENCE_DIR=str(folder)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8')
secrets=[];settings=dotenv_values(ROOT/'.env')
for key in ('DATABASE_URL','TEST_DATABASE_URL','PERF_DATABASE_URL'):
    if settings.get(key):
        secrets.append(settings[key]);password=make_url(settings[key]).password
        if password:secrets.append(password)
if settings.get('SECRET_KEY'):secrets.append(settings['SECRET_KEY'])
def redact(text):
    for secret in secrets:text=text.replace(secret,'<redacted-local-secret>')
    return re.sub(r'mysql\+pymysql://[^\s\)\"\']+','<redacted-url>',text)
(folder/'pytest.txt').write_text(redact(p.stdout),encoding='utf-8')
(folder/'junit.xml').write_text(redact((folder/'junit.xml').read_text(encoding='utf-8')),encoding='utf-8')
cases=list(ET.parse(folder/'junit.xml').getroot().iter('testcase'))
result={'parent_commit':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),'reused_217_baseline':str(baseline.relative_to(ROOT)),
        'new_tests':len(cases),'new_passed':sum(t.find('failure') is None and t.find('error') is None and t.find('skipped') is None for t in cases),
        'pytest_exit_code':p.returncode,'database':'community_test','source_sha256':{n:h for n,h in prior['source_sha256'].items() if n.startswith('app/')},
        'reused_security_cases':['CSRF missing','idle active/expiry','disabled account','role isolation','booking/invitation ownership','unsafe next','password hash/no echo','duplicate registration'],
        'coverage_scope':'217 baseline plus new security cases, same app source; previous JSON snapshots preserved'}
(folder/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result|{'source_sha256':'omitted from console'},ensure_ascii=True))
print('Evidence:',folder.relative_to(ROOT))
raise SystemExit(p.returncode)
