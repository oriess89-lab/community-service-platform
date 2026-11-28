"""从Locust停止并排空请求后的原始终端汇总校准周期CSV尾部差异，不重跑负载。"""
import json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
folder=sorted((ROOT/'evidence/testing/lab04/performance').glob('*/summary.json'))[-1].parent
path=folder/'summary.json';summary=json.loads(path.read_text(encoding='utf-8'))
for row in summary['results']:
    text=(folder/f"{row['scenario']}_{row['users']}-locust.txt").read_text(encoding='utf-8')
    final=re.search(r'^\s+Aggregated\s+(\d+)\s+(\d+)\([^)]*\)\s*\|\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\|\s*([\d.]+)',text,re.M)
    percentile=next(line for line in text.splitlines() if line.strip().startswith('Aggregated') and '|' not in line)
    assert final
    row['periodic_csv_snapshot']={key:row[key] for key in ('requests','failures','average_ms','p90_ms','requests_per_second')}
    row.update(requests=int(final[1]),failures=int(final[2]),average_ms=float(final[3]),max_ms=float(final[5]),
               p90_ms=float(percentile.split()[5]),requests_per_second=float(final[7]),statistics_source='raw terminal final summary after graceful drain; average printed to integer ms')
    row['error_rate']=row['failures']/row['requests']
    row['meets_requirements']=row['average_ms']<=3000 and row['error_rate']<=.01 and row['spawned_users']==row['users'] and row['over_capacity_slots']==row['duplicate_active_groups']==0
    if row['scenario']=='booking':assert row['final_bookings']==row['requests']-row['failures']
    booking=re.search(r'^POST\s+/bookings/new \[create\]\s+(\d+)\s+(\d+)\(',text,re.M)
    if booking:
        row['final_successful_booking_http_requests']=int(booking[1])-int(booking[2])
        assert row['final_bookings']==row['final_successful_booking_http_requests']
    print(row['scenario'],row['users'],row['requests'],row['average_ms'],row['p90_ms'],row['meets_requirements'])
summary['statistics_note']='Original periodic CSV snapshot may precede graceful in-flight completion; retain it unchanged, report final terminal aggregated metrics including drain, reconcile successful booking requests with DB rows. No failures or business refusals are excluded.'
path.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
