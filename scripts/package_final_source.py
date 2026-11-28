"""小型最终源码交付，不是大型阶段验收ZIP；只选源文件并扫描本地秘密。"""
import hashlib,json,re,subprocess,zipfile
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from urllib.parse import quote,quote_plus
from scripts.package_stage04 import ROOT,git

def main():
    assert not git('status','--porcelain','--untracked-files=all')
    head=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/main').split()[0];assert head==remote
    secrets=set();settings=dotenv_values(ROOT/'.env')
    for key in ('DATABASE_URL','TEST_DATABASE_URL','PERF_DATABASE_URL'):
        if settings.get(key):
            password=make_url(settings[key]).password
            if password:secrets.update(v.encode() for v in (password,quote(password,safe=''),quote_plus(password)))
    if settings.get('SECRET_KEY'):secrets.add(settings['SECRET_KEY'].encode())
    files={}
    for name in git('ls-files').splitlines():
        parts=name.split('/')
        if any(p in {'.git','.tools','.venv','__pycache__','private'} or p.startswith('.env') for p in parts):continue
        allowed=name.startswith(('app/','tests/','database/','scripts/','reports/')) or name in {'README.md','requirements.txt','requirements-dev.txt','requirements.in','requirements-dev.in','pyproject.toml','.gitignore','.gitattributes'}
        allowed=allowed or (name.startswith('docs/') and name.endswith(('.md','.csv','.json','.svg')))
        if not allowed or name.lower().endswith(('.png','.jpg','.zip','.pyc')):continue
        body=(ROOT/name).read_bytes()
        assert not any(secret in body for secret in secrets),name
        assert not re.search(rb'(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)',body),name
        files[name]=body
    proof={'repository':git('remote','get-url','origin'),'local_commit':head,'remote_commit':remote,'identical':True,'worktree_clean':True,'no_local_credentials':True}
    files['FINAL-GIT-VERIFICATION.json']=json.dumps(proof,ensure_ascii=False,indent=2).encode()
    files['DELIVERY-README.md']=f'''# 源码交付清单

最终提交{head}，远程main一致。app六模块、tests用例、database结构001/字典、scripts工具、锁定依赖、docs与reports素材。运行看README.md和docs/final-deployment.md。项目凭据在本机隐藏输入，不提供默认管理员密码，不含.env。

证据大图和历史原始日志不嵌入源码包，在原工作区和GitHub同提交历史保留；文档内证据链接需在完整仓库查看。仅课程本地交付，不是生产长期容量认证。两份Word按用户要求等待素材验收后统一生成。
'''.encode()
    files['source-manifest.json']=json.dumps({'commit':head,'files':[{'path':p,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for p,b in files.items()]},ensure_ascii=False,indent=2).encode()
    target=ROOT/'dist/community-service-platform-final-source.zip';target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p,b in files.items():z.writestr('community-service-platform/'+p,b)
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    result={'path':str(target),'commit':head,'remote_identical':True,'files':len(files),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'sensitive_scan':'passed'}
    (ROOT/'dist/final-source-summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True,indent=2))

if __name__=='__main__':main()
