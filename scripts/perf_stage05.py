"""一次批量执行六档独立业务负载及一档混合；原始Locust统计全部保留。"""
import csv
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from pathlib import Path

import psutil
import requests
from sqlalchemy import func,select,text
from werkzeug.security import generate_password_hash
from app import models
from app.extensions import db
from app.models import User,ServiceCategory,ServiceItem,BookingSlot,BookingRecord,Review,ReviewInvitation
from app.persistence import checked_engine,session_factory
from app.schema import initialize_schema
from scripts.database_guard import validate_cleanup_target

ROOT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:5065'
PASSWORD='PerfFixture123!'

def json_write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    stamp=datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
    folder=ROOT/'evidence/testing/lab04/performance'/stamp;folder.mkdir(parents=True)
    engine=checked_engine('performance');validate_cleanup_target(engine.url,'performance','community_perf')
    schema=initialize_schema(engine,'performance');sessions=session_factory(engine)
    with engine.begin() as c:
        for table in reversed(db.metadata.sorted_tables):
            if table.name!='schema_versions':c.execute(table.delete())
    fixture_hash=generate_password_hash(PASSWORD)
    with sessions.begin() as session:
        users=[User(username=f'perf_{i:03}',email=f'perf{i}@example.com',phone=str(13620000000+i),password_hash=fixture_hash) for i in range(200)]
        session.add_all(users);category=ServiceCategory(name='性能测试目录');session.add(category);session.flush()
        services=[ServiceItem(category_id=category.id,name=f'性能服务{i:02}',description='本地独立性能库合成目录') for i in range(12)]
        session.add_all(services);session.flush()
        base=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(days=1)
        slots=[BookingSlot(service_id=services[i%12].id,starts_at=base+timedelta(minutes=30*i),ends_at=base+timedelta(minutes=30*(i+1)),capacity=200) for i in range(300)]
        session.add_all(slots);session.flush()
        slot_data=[{'id':s.id,'service_id':s.service_id} for s in slots]
    private=ROOT/'evidence/private/perf-auth.json';private.parent.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,APP_ENV='performance',PYTHONUTF8='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
    server_log=(folder/'server.txt').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-m','scripts.perf_server'],cwd=ROOT,env=env,stdout=server_log,stderr=subprocess.STDOUT)
    rows=[]
    try:
        for _ in range(80):
            try:
                if requests.get(BASE+'/health',timeout=1).status_code==200:break
            except requests.RequestException:time.sleep(.2)
        else:raise RuntimeError('Owned performance server not ready')
        started=time.monotonic()
        def authenticate(i):
            client=requests.Session();client.trust_env=False
            r=client.get(BASE+'/auth/login',timeout=30)
            token=re.search(r'name="csrf_token"[^>]*value="([^"]+)"',r.text)[1]
            r=client.post(BASE+'/auth/login',data={'csrf_token':token,'username':f'perf_{i:03}','password':PASSWORD},timeout=60)
            if r.status_code!=200 or '/auth/login' in r.url:raise RuntimeError('Performance preauthentication failed')
            csrf=re.search(r'name="csrf_token"[^>]*value="([^"]+)"',r.text)[1]
            return {'cookies':client.cookies.get_dict(),'csrf':csrf}
        with ThreadPoolExecutor(max_workers=8) as workers:auth=list(workers.map(authenticate,range(200)))
        json_write(private,{'users':auth,'slots':slot_data})
        for scenario,count in [(s,n) for s in ('query','booking') for n in (50,100,200)]+[('mixed',100)]:
            label=f'{scenario}_{count}';prefix=folder/label
            with sessions.begin() as session:
                session.execute(delete(Review));session.execute(delete(ReviewInvitation));session.execute(delete(BookingRecord))
            run_env=dict(env,COMMUNITY_PERF_AUTH=str(private),COMMUNITY_PERF_SCENARIO=scenario,COMMUNITY_PERF_USERS=str(count),
                         COMMUNITY_PERF_LABEL=label,COMMUNITY_PERF_OBSERVATION=str(folder/(label+'-users.json')))
            command=[sys.executable,'-m','locust','-f','scripts/perf_locust.py','--headless','--host',BASE,'--users',str(count),
                     '--spawn-rate','50','--run-time','30s','--stop-timeout','15','--csv',str(prefix),'--csv-full-history','--only-summary','--exit-code-on-error','1']
            t=time.monotonic();p=subprocess.run(command,cwd=ROOT,env=run_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8')
            (folder/(label+'-locust.txt')).write_text(p.stdout,encoding='utf-8')
            stats=list(csv.DictReader(Path(str(prefix)+'_stats.csv').open(encoding='utf-8-sig')))
            total=next(r for r in stats if r['Type']=='' or r['Name']=='Aggregated')
            observation=json.loads((folder/(label+'-users.json')).read_text())
            with engine.connect() as c:
                records=c.scalar(text('SELECT COUNT(*) FROM booking_records'))
                over=c.scalar(text("SELECT COUNT(*) FROM (SELECT s.id FROM booking_slots s JOIN booking_records b ON b.slot_id=s.id AND b.status IN ('pending','confirmed','completed') GROUP BY s.id,s.capacity HAVING COUNT(*)>s.capacity) x"))
                duplicates=c.scalar(text('SELECT COUNT(*) FROM (SELECT slot_id,active_user_id FROM booking_records WHERE active_user_id IS NOT NULL GROUP BY slot_id,active_user_id HAVING COUNT(*)>1) x'))
            requests_count=int(total['Request Count']);fails=int(total['Failure Count'])
            result={'scenario':scenario,'users':count,'spawned_users':observation['spawned_users'],'duration_seconds':round(time.monotonic()-t,2),
                    'run_time_setting':30,'spawn_rate':50,'requests':requests_count,'failures':fails,'average_ms':float(total['Average Response Time']),
                    'p90_ms':float(total['90%']),'requests_per_second':float(total['Requests/s']),'error_rate':fails/requests_count if requests_count else 1,
                    'business_rejections':observation['business_rejections'],'exit_code':p.returncode,'final_bookings':records,'over_capacity_slots':over,'duplicate_active_groups':duplicates}
            result['meets_requirements']=result['average_ms']<=3000 and result['error_rate']<=.01 and observation['spawned_users']==count and not over and not duplicates
            rows.append(result);print(json.dumps(result),flush=True)
        json_write(folder/'summary.json',{'recorded_at':datetime.now(timezone.utc).isoformat(),'parent_commit':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),
             'os':platform.platform(),'python':platform.python_version(),'logical_cpus':psutil.cpu_count(),'memory_gib':round(psutil.virtual_memory().total/2**30,1),
             'database':'community_perf','schema':schema,'server':{'waitress_threads':32,'sqlalchemy_pool_size':64,'max_overflow':0},
             'fixture':{'users':200,'services':12,'slots':300,'capacity_each':200},'preauthentication_seconds':round(time.monotonic()-started-sum(r['duration_seconds'] for r in rows),2),
             'measurement_scope':'HTTP business operations including ramp; preauthentication recorded separately; all HTTP failures and business refusals remain failures in raw Locust statistics',
             'think_time':'constant_pacing 0.5 seconds per user','results':rows})
    finally:
        server.terminate()
        try:server.wait(timeout=5)
        except subprocess.TimeoutExpired:server.kill();server.wait()
        server_log.close()
        if private.resolve().is_relative_to((ROOT/'evidence/private').resolve()):private.unlink(missing_ok=True)
        engine.dispose()
    print('Evidence:',folder.relative_to(ROOT))
    return 0 if all(r['meets_requirements'] for r in rows) else 1

if __name__=='__main__':
    from sqlalchemy import delete
    raise SystemExit(main())
