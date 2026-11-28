"""人工反馈已实际复现后创建三个真实缺陷；改进与需求决策不创建缺陷。"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GH = ROOT / ".tools/gh/bin/gh.exe"
REPO = "oriess89-lab/community-service-platform"
path = ROOT / "evidence/defects/uat04-issues.json"
records = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
for number, uat, title in ((4,"UAT-01","服务搜索按钮桌面换行"),(5,"UAT-02","服务分类标签黏连及选中状态缺失"),(6,"UAT-05","后台状态下拉框文字与箭头留白冲突")):
    if any(row["uat"] == uat for row in records):
        continue
    url = subprocess.check_output([str(GH),"issue","create","--repo",REPO,"--title",f"[S3/P1] {uat} {title}","--body-file",str(ROOT/f"evidence/defects/DEF-{number:03d}.md")],cwd=ROOT,stderr=subprocess.PIPE).decode().strip()
    records.append({"uat":uat,"record":f"DEF-{number:03d}","url":url,"issue":int(url.rsplit('/',1)[-1])})
    path.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
    print(uat,url,flush=True)
