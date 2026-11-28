"""Locust真实HTTP关键操作；认证在独立预热阶段完成，不混入业务操作分母。"""
import json
import os
import uuid

from locust import HttpUser, constant_pacing, events, task
from locust import stats as locust_stats

locust_stats.CSV_STATS_INTERVAL_SEC = 1
DATA = json.load(open(os.environ['COMMUNITY_PERF_AUTH'],encoding='utf-8'))
COUNTER = iter(range(len(DATA['users'])))
PEAK = 0


@events.spawning_complete.add_listener
def spawned(user_count, **kwargs):
    global PEAK
    PEAK=max(PEAK,user_count)


@events.quitting.add_listener
def save_observation(environment, **kwargs):
    with open(os.environ['COMMUNITY_PERF_OBSERVATION'],'w',encoding='utf-8') as f:
        json.dump({'requested_users':int(os.environ['COMMUNITY_PERF_USERS']),'spawned_users':PEAK,
                   'business_rejections':getattr(environment,'business_rejections',0)},f)


class CommunityUser(HttpUser):
    wait_time = constant_pacing(.5)

    def on_start(self):
        self.index=next(COUNTER)
        self.identity=DATA['users'][self.index]
        self.client.cookies.update(self.identity['cookies'])
        self.iteration=0
        self.operation_count=0

    def query(self):
        with self.client.get('/services',params={'q':'性能服务'},name='/services [query]',catch_response=True) as r:
            if r.status_code!=200 or 'service-card' not in r.text:r.failure(f'query HTTP {r.status_code}')

    def booking(self):
        slot=DATA['slots'][(self.index+self.iteration)%len(DATA['slots'])]
        key=f"pf_{os.environ['COMMUNITY_PERF_LABEL']}_{self.index}_{self.iteration}_{uuid.uuid4().hex[:16]}"
        self.iteration+=1
        with self.client.post('/bookings/new',name='/bookings/new [create]',data={
            'csrf_token':self.identity['csrf'],'service_id':slot['service_id'],'slot_id':slot['id'],
            'request_key':key,'name':'性能测试住户','phone':'13800138000','notes':'合成负载数据'},
            headers={'Accept':'application/json','X-Requested-With':'XMLHttpRequest'},catch_response=True) as r:
            try:body=r.json()
            except ValueError:body={}
            if r.status_code!=200 or body.get('ok') is not True:
                if r.status_code==409:self.environment.business_rejections=getattr(self.environment,'business_rejections',0)+1
                r.failure(f"booking HTTP {r.status_code} code={body.get('code','none')}")

    @task
    def operation(self):
        scenario=os.environ['COMMUNITY_PERF_SCENARIO']
        if scenario=='query':self.query()
        elif scenario=='booking':self.booking()
        elif self.operation_count%4==0:
            self.booking()
        else:
            self.query()
        self.operation_count+=1
