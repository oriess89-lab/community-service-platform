"""正式九组合系统测试：每组合真实注册到评价闭环，仅一张代表性截图。"""
import argparse,hashlib,json,shutil,subprocess,sys,time
from datetime import datetime,timedelta
from urllib.parse import urlsplit,quote
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from app.models import BookingRecord,ReviewInvitation
from scripts.browser_stage04 import BrowserRun,ROOT,SH,write_json
from scripts.browser_uat04 import viewport,other_driver
from scripts.run_stage04 import development_counts


def logout(run):
    button=run.driver.find_element(By.CSS_SELECTOR,'[data-logout] button')
    if not button.is_displayed():
        run.driver.find_element(By.CSS_SELECTOR,'[data-menu-toggle]').click()
        run.wait.until(lambda d:d.find_element(By.CSS_SELECTOR,'[data-menu-toggle]').get_attribute('aria-expanded')=='true')
    button.click();run.wait.until(lambda d:not d.find_elements(By.CSS_SELECTOR,'[data-logout]'))


def action(run,booking_id,target):
    button=run.driver.find_element(By.CSS_SELECTOR,f'tr[data-booking-id="{booking_id}"] [data-target="{target}"]')
    run.driver.execute_script("arguments[0].scrollIntoView({block:'center',inline:'center'})",button)
    button.click();run.driver.switch_to.alert.accept()
    run.wait.until(lambda d:'预约状态已更新' in d.find_element(By.TAG_NAME,'main').text)
    run.wait.until(lambda d:d.execute_script('return document.readyState')=='complete')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--resume-latest',action='store_true');parser.add_argument('--browser',choices=['all','chrome','edge','firefox'],default='all');args=parser.parse_args()
    if args.browser=='all':
        for index,name in enumerate(('chrome','edge','firefox')):
            command=[sys.executable,'-m','scripts.system_browser_stage05','--browser',name]
            if index or args.resume_latest:command.append('--resume-latest')
            subprocess.run(command,cwd=ROOT,check=True)
        return
    folder=ROOT/'evidence/testing/lab04/system-browser'/datetime.now(SH).strftime('%Y%m%d-%H%M%S');folder.mkdir(parents=True)
    before=development_counts();run=BrowserRun(folder);original=run.driver;records=[]
    if args.browser!='chrome':
        original.quit();original=other_driver(args.browser);run.driver=original;run.wait=WebDriverWait(original,15)
    # Selenium's Chromium subclasses may mutate shared command mappings.
    original.command_executor._commands=dict(original.command_executor._commands)
    if args.resume_latest:
        baseline=json.loads((ROOT/'evidence/construction/lab04/runs/20261128-124253-238691-c5-refactor2/run.json').read_text(encoding='utf-8'))
        assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in baseline['source_sha256'].items() if p.startswith('app/'))
        checkpoint=sorted((ROOT/'evidence/testing/lab04/system-browser').glob('*/partial.json'))[-1]
        records=json.loads(checkpoint.read_text(encoding='utf-8'))
        for record in records:
            shutil.copyfile(checkpoint.parent/record['screenshot'],folder/record['screenshot'])
            record['reused_from']=checkpoint.relative_to(ROOT).as_posix()
    try:
        for name in (args.browser,):
            d=original
            d.command_executor._commands=dict(d.command_executor._commands)
            try:
                for width,height in ((1920,1080),(1366,768),(375,667)):
                    if any(r['browser']==name and r['viewport']=={'width':width,'height':height} for r in records):continue
                    run.driver=original;run.reset();run.driver=d;run.wait=WebDriverWait(d,15)
                    viewport(d,name,width,height)
                    run.get('/bookings');assert urlsplit(d.current_url).path=='/auth/login'
                    assert d.execute_script('return innerWidth===arguments[0]&&innerHeight===arguments[1]',width,height)
                    run.get('/auth/register');username=f'system_{name}_{width}'
                    password='SysFixture123!'
                    run.fill({'username':username,'password':password,'confirm_password':password,'email':username+'@example.com','phone':f'1370000000{len(records)}'})
                    run.click_submit();run.wait.until(lambda d:urlsplit(d.current_url).path=='/auth/login')
                    run.fill({'username':username,'password':password});run.click_submit();run.wait.until(lambda d:urlsplit(d.current_url).path=='/')
                    pages=[]
                    for path in ('/','/auth/profile','/announcements','/services'):
                        run.get(path);assert d.execute_script('return document.documentElement.scrollWidth<=innerWidth');pages.append(path)
                    payload='<script>window.__system_xss=1</script>'
                    run.get('/services?q='+quote(payload,safe=''));assert d.execute_script('return typeof window.__system_xss')=='undefined'
                    run.get('/services');run.fill({'q':'家'});run.click_submit();run.wait.until(lambda d:'q=' in d.current_url)
                    assert len(d.find_elements(By.CSS_SELECTOR,'a.service-card'))==3
                    card=d.find_element(By.CSS_SELECTOR,'a.service-card');card.send_keys(Keys.ENTER)
                    run.wait.until(lambda d:d.find_elements(By.CSS_SELECTOR,'.slot-card'))
                    d.find_element(By.CSS_SELECTOR,'a[href^="/bookings/new"]').click();run.wait.until(lambda d:d.find_elements(By.CSS_SELECTOR,'[data-booking-form]'))
                    run.fill({'name':'系统测试住户','phone':'13800138000','notes':'真实系统测试闭环'})
                    booking_id=run.submit_booking();logout(run);run.login(admin=True)
                    run.get('/admin/bookings');action(run,booking_id,'confirmed')
                    run.clock=run.ids['end']+timedelta(hours=1)
                    run.get('/admin/bookings')
                    with run.sessions() as session:
                        assert session.get(BookingRecord,booking_id).status=='confirmed'
                        assert not session.query(ReviewInvitation).count()  # 到期/GET不自动完成。
                    action(run,booking_id,'completed');logout(run)
                    run.get('/auth/login');run.fill({'username':username,'password':password});run.click_submit();run.wait.until(lambda d:urlsplit(d.current_url).path=='/')
                    run.get(f'/bookings/{booking_id}');assert '已完成' in d.find_element(By.TAG_NAME,'main').text
                    run.get('/reviews');d.find_element(By.CSS_SELECTOR,'a[href^="/reviews/"]').click()
                    run.fill({'score':'5','content':'真实系统闭环评价'});run.click_submit();run.wait.until(lambda d:urlsplit(d.current_url).path=='/reviews')
                    final=run.snapshot();assert final['bookings']==final['occupied']==final['invitations']==final['reviews']==1
                    assert d.execute_script('return document.documentElement.scrollWidth<=innerWidth')
                    run.screenshot(f'{name}-{width}x{height}-system')
                    item={'browser':name,'version':d.capabilities.get('browserVersion'),'viewport':d.execute_script('return {width:innerWidth,height:innerHeight}'),
                          'status':'passed','flow':['anonymous redirect','register','login','home/profile/news','search','service/slot','booking','admin confirm','no automatic completion','admin complete','invitation','review'],
                          'pages':pages,'database':final,'screenshot':f'screenshots/{name}-{width}x{height}-system.png','http':list(run.proxy.records),'xss_browser_execution':'not executed'}
                    if not records:
                        run.app.config['IDLE_TIMEOUT_SECONDS']=1;run.get('/auth/profile');time.sleep(1.2);run.get('/bookings')
                        assert urlsplit(d.current_url).path=='/auth/login';run.app.config['IDLE_TIMEOUT_SECONDS']=1800
                        item['real_idle_timeout']={'test_seconds':1,'waited_seconds':1.2,'cookie_expiry_changed':False,'redirect':'/auth/login'}
                    records.append(item);write_json(folder/'partial.json',records);print(name,width,'system passed',flush=True)
            finally:
                if d is not original:d.quit()
    finally:
        run.driver=original;run.close()
    after=development_counts();assert after==before
    write_json(folder/'summary.json',{'parent_commit':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),'database':'community_test',
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'app').rglob('*.py')},
        'scope':'formal system compatibility and business flow','passed':len(records),'total':9,'development_counts_unchanged':True,'records':records})
    print('Evidence:',folder.relative_to(ROOT))

if __name__=='__main__':main()
