"""已真实验证后的缺陷评论/关闭与状态取证；不涉及改进项和业务决策项。"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GH = ROOT / '.tools/gh/bin/gh.exe'
REPO = 'oriess89-lab/community-service-platform'
records = json.loads((ROOT/'evidence/defects/uat04-issues.json').read_text(encoding='utf-8'))
folder = ROOT/'evidence/defects/github/uat04'
folder.mkdir(exist_ok=True)
for record in records:
    number=str(record['issue'])
    def call(*args):return subprocess.check_output([str(GH),*args],cwd=ROOT,stderr=subprocess.PIPE).decode('utf-8').strip()
    initial=json.loads(call('api',f'repos/{REPO}/issues/{number}'))
    if initial['state']!='closed':
        print(call('issue','comment',number,'--repo',REPO,'--body-file',str(ROOT/'evidence/defects/UAT04-verification.md')),flush=True)
        call('issue','close',number,'--repo',REPO,'--reason','completed')
    issue=json.loads(call('api',f'repos/{REPO}/issues/{number}'))
    assert issue['state']=='closed'
    comments=json.loads(call('api',f'repos/{REPO}/issues/{number}/comments'))
    data={key:issue[key] for key in ('number','title','state','created_at','closed_at','html_url','body')}
    data['comments']=[{key:item[key] for key in ('html_url','body','created_at')} for item in comments]
    (folder/f'issue-{number}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    path=ROOT/f"evidence/defects/{record['record']}.md"
    content=path.read_text(encoding='utf-8').replace('状态：已复现，等待修复与回归。',f"状态：已修复、217项及56例回归通过，Issue #{number}已真实关闭。")
    content=content.split('\n## 真实修复验证\n')[0]+f"\n## 真实修复验证\n\n提交af5ef27；完整217项、原56例及三浏览器三尺寸相关页面回归通过，见UAT04-verification.md。Issue：{issue['html_url']}，关闭时间{issue['closed_at']}（GitHub原始UTC）。原始修复前证据保留，未将改进或需求评审计为缺陷。\n"
    path.write_text(content,encoding='utf-8')
    record.update(state=issue['state'],closed_at=issue['closed_at'],fix_commit='af5ef27')
    print('verified closed',number,flush=True)
(ROOT/'evidence/defects/uat04-lifecycle.json').write_text(json.dumps({'product_defects':3,'improvements':3,'review_decisions':1,'previous_closed_preserved':[1,2,3],'issues':records},ensure_ascii=False,indent=2),encoding='utf-8')
