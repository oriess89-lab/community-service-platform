"""阶段四人工验收反馈的真实浏览器复现/回归；只使用专用测试库。"""
import argparse
import hashlib
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.support.ui import WebDriverWait

from scripts.browser_stage04 import BrowserRun, ROOT, SH, write_json
from scripts.run_stage04 import development_counts
from sqlalchemy import delete, select
from app.models import BookingRecord, BookingSlot, ServiceCategory, ReviewInvitation
from app.domain.booking import Contact, Status
from app.services.booking import BookingService
from datetime import timedelta


def check_layout(item):
    m=item['metrics']
    assert (m['viewport']['width'],m['viewport']['height'])==tuple(item['requested_viewport']), m['viewport']
    assert m['viewport']['scrollWidth']<=m['viewport']['width']
    assert all(button['textLines']==1 for button in m['buttons'])
    assert all(float(control['paddingRight'].removesuffix('px'))>=40 for control in m['selects'])
    assert all(card['tag']=='A' and card['links']==0 and card['href'] for card in m['cardLinks'])
    for i,a in enumerate(m['categories']):
        for b in m['categories'][i+1:]:
            ra,rb=a['rect'],b['rect']
            assert not (min(ra['right'],rb['right'])-max(ra['x'],rb['x'])>1 and min(ra['bottom'],rb['bottom'])-max(ra['y'],rb['y'])>1)


def interactions(run, name):
    d=run.driver; observations=[]
    viewport(d,name,1366,768)
    run.get(f"/services?q=家&category={run.ids['category']}")
    assert len(d.find_elements(By.CSS_SELECTOR,'a.service-card'))==3
    assert d.find_element(By.CSS_SELECTOR,'.category-tabs .selected').get_attribute('aria-current')=='page'
    card=d.find_element(By.CSS_SELECTOR,'a.service-card'); url=card.get_attribute('href')
    d.execute_script("arguments[0].scrollIntoView({block:'center'})",card)
    rect=card.rect
    ActionChains(d).move_to_element_with_offset(card,-rect['width']/2+10,-rect['height']/2+10).click().perform()
    run.wait.until(lambda driver:driver.current_url==url)
    observations.append({'check':'category_and_keyword_combination_and_card_corner_click','passed':True})
    for path in ('/','/services'):
        run.get(path); card=d.find_element(By.CSS_SELECTOR,'a.service-card'); url=card.get_attribute('href')
        d.execute_script('arguments[0].focus()',card); card.send_keys(Keys.ENTER)
        run.wait.until(lambda driver:driver.current_url==url)
    observations.append({'check':'home_and_list_card_keyboard_link','passed':True})
    with run.sessions.begin() as session:
        extra=[ServiceCategory(name=f'补充分类测试{i:02d}') for i in range(18)]
        session.add_all(extra);session.flush(); ids=[row.id for row in extra]
    viewport(d,name,375,667);run.get('/services')
    stress={'browser':name,'requested_viewport':[375,667],'metrics':d.execute_script(METRICS)}
    check_layout(stress)
    assert len({round(a['rect']['y']) for a in stress['metrics']['categories']})>1
    run.screenshot(name+'-375-many-categories')
    observations.append({'check':'many_categories_natural_wrap_no_overlap','passed':True,'metrics':stress['metrics']})
    with run.sessions.begin() as session:session.execute(delete(ServiceCategory).where(ServiceCategory.id.in_(ids)))
    viewport(d,name,1366,768)
    run.get('/admin/bookings'); Select(d.find_element(By.NAME,'status')).select_by_value('confirmed')
    run.wait.until(lambda driver:'status=confirmed' in driver.current_url)
    assert Select(d.find_element(By.NAME,'status')).first_selected_option.get_attribute('value')=='confirmed'
    assert len(d.find_elements(By.CSS_SELECTOR,'tr[data-booking-id]'))==1
    run.screenshot(name+'-status-filter-confirmed')
    observations.append({'check':'admin_status_filter_retained','passed':True})
    with run.sessions() as session:
        asc=session.scalars(select(BookingSlot.id).order_by(BookingSlot.starts_at,BookingSlot.id)).all()
    run.get('/admin/slots?service=preserve')
    assert [int(x.get_attribute('data-slot-id')) for x in d.find_elements(By.CSS_SELECTOR,'tr[data-slot-id]')]==asc
    Select(d.find_element(By.NAME,'sort')).select_by_value('desc');run.click_submit('.sort-toolbar button')
    run.wait.until(lambda driver:'sort=desc' in driver.current_url)
    assert 'service=preserve' in d.current_url
    assert [int(x.get_attribute('data-slot-id')) for x in d.find_elements(By.CSS_SELECTOR,'tr[data-slot-id]')]==list(reversed(asc))
    run.screenshot(name+'-slots-descending')
    observations.append({'check':'slot_default_ascending_descending_stable_ties_query_retained','passed':True,'asc_ids':asc})
    run.logout();run.get('/auth/register')
    password='UatOnlyKeep123!'
    data={'username':'ab','password':password,'confirm_password':password,'email':name+'-uat@example.com','phone':{'chrome':'13700000001','edge':'13700000002','firefox':'13700000003'}[name]}
    run.fill(data)
    d.execute_script("const n=document.querySelector('[name=username]');n.focus();n.blur()")
    assert d.find_element(By.CSS_SELECTOR,'[data-error-for=username]').text
    before_posts=len([r for r in run.proxy.records if r['method']=='POST' and r['path']=='/auth/register'])
    run.click_submit(); assert d.find_element(By.NAME,'password').get_property('value')==password
    assert len([r for r in run.proxy.records if r['method']=='POST' and r['path']=='/auth/register'])==before_posts
    run.screenshot(name+'-register-local-error')
    run.fill({'username':'resident_demo'});run.click_submit()
    run.wait.until(lambda driver:'已被使用' in driver.find_element(By.CSS_SELECTOR,'[data-register-feedback]').text)
    assert d.find_element(By.NAME,'password').get_property('value')==password and d.find_element(By.NAME,'confirm_password').get_property('value')==password
    assert password not in d.page_source
    assert not d.find_element(By.NAME,'password').get_dom_attribute('value')
    assert d.execute_script("const p=arguments[0];return !JSON.stringify({...localStorage,...sessionStorage}).includes(p)",password)
    serializer=run.app.session_interface.get_signing_serializer(run.app)
    for cookie in d.get_cookies():
        if cookie['name']==run.app.config.get('SESSION_COOKIE_NAME','session'):
            assert password not in json.dumps(serializer.loads(cookie['value']))
    run.screenshot(name+'-register-duplicate-retains-dom')
    observations.append({'check':'registration_local_blur_and_duplicate409_preserve_dom_without_html_storage_cookie_echo','passed':True,'password_values_recorded':False})
    run.fill({'username':'uat_'+name+'_user'});run.click_submit()
    run.wait.until(lambda driver:driver.current_url.endswith('/auth/login'))
    assert not d.find_element(By.NAME,'password').get_property('value')
    observations.append({'check':'registration_success200_redirect_and_empty_password','passed':True})
    return observations


METRICS = r"""
const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}};
const buttons=[...document.querySelectorAll('.search-bar button')].map(e=>{
 const r=document.createRange();r.selectNodeContents(e);return {text:e.textContent,rect:rect(e),textLines:r.getClientRects().length,whiteSpace:getComputedStyle(e).whiteSpace,flexShrink:getComputedStyle(e).flexShrink}});
const categories=[...document.querySelectorAll('.category-tabs a')].map(e=>({text:e.textContent,rect:rect(e),display:getComputedStyle(e).display,padding:getComputedStyle(e).padding,background:getComputedStyle(e).backgroundColor}));
const selects=[...document.querySelectorAll('main select')].map(e=>{const c=document.createElement('canvas').getContext('2d'),s=getComputedStyle(e);c.font=s.font;return {name:e.name,text:e.selectedOptions[0]?.text,rect:rect(e),paddingRight:s.paddingRight,paddingLeft:s.paddingLeft,textWidth:c.measureText(e.selectedOptions[0]?.text||'').width}});
return {viewport:{width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth},buttons,categories,selects,cardLinks:[...document.querySelectorAll('.service-card')].map(e=>({tag:e.tagName,links:e.querySelectorAll('a').length,href:e.getAttribute('href')}))};
"""


def viewport(driver, name, width, height):
    if name != "firefox":
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": width < 600})
    else:
        scale = 1
        with driver.context(driver.CONTEXT_CHROME):
            driver.execute_script("Services.prefs.setCharPref('layout.css.devPixelsPerPx',arguments[0])", str(scale))
            driver.execute_script("document.documentElement.style.setProperty('min-width','0px','important');document.documentElement.style.setProperty('min-height','0px','important')")
        driver.set_window_size(width, height+150)
        for _ in range(5):
            actual = driver.execute_script("return {width:innerWidth,height:innerHeight}")
            size = driver.get_window_size()
            driver.set_window_size(size["width"]+round((width-actual["width"])*scale), size["height"]+round((height-actual["height"])*scale))
            if driver.execute_script("return innerWidth===arguments[0]&&innerHeight===arguments[1]", width, height):
                break


def other_driver(name):
    if name == "edge":
        options = webdriver.EdgeOptions(); options.add_argument("--headless=new")
        path = sorted((ROOT / ".tools/selenium/msedgedriver").rglob("msedgedriver.exe"))[-1]
        driver = webdriver.Edge(service=EdgeService(str(path)), options=options)
    else:
        options = webdriver.FirefoxOptions(); options.add_argument("-headless")
        options.binary_location = str(sorted((ROOT / ".tools/selenium/firefox").rglob("firefox.exe"))[0])
        path = sorted((ROOT / ".tools/selenium/geckodriver").rglob("geckodriver.exe"))[-1]
        driver = webdriver.Firefox(service=FirefoxService(str(path), log_output=os.devnull, service_args=["--allow-system-access"]), options=options)
    driver.set_window_size(1920, 1200)
    driver.set_page_load_timeout(25)
    return driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("before", "after"))
    parser.add_argument("--browsers", default="chrome,edge,firefox")
    args = parser.parse_args()
    folder = ROOT / "evidence/construction/lab04/uat" / f"{datetime.now(SH).strftime('%Y%m%d-%H%M%S-%f')}-{args.phase}"
    folder.mkdir(parents=True)
    before = development_counts()
    run, original = None, None
    records = []
    functional = []
    try:
        run = BrowserRun(folder)
        original = run.driver
        run.reset()
        if args.phase=='after':
            for index,user in enumerate((run.ids['user'],run.ids['other'])):
                booking=BookingService(run.sessions).create(user,run.ids['service'],run.ids['slot'],Contact('合成验收住户','13800138000'),f'uat_fixture_{index:03d}',run.clock)
                if index==1:BookingService(run.sessions).transition(run.ids['admin'],booking.booking_id,Status.CONFIRMED,run.clock)
            with run.sessions.begin() as session:
                for hours in (3,4):session.add(BookingSlot(service_id=run.ids['service'],starts_at=run.ids['start'].replace(tzinfo=None),ends_at=(run.ids['start']+timedelta(hours=hours)).replace(tzinfo=None),capacity=1))
        for name in args.browsers.split(","):
            driver = original if name == "chrome" else other_driver(name)
            run.driver, run.wait = driver, WebDriverWait(driver, 15)
            try:
                for width, height in ((1920,1080),(1366,768),(375,667)):
                    viewport(driver, name, width, height)
                    for path, page in (("/services", "services"), ("/announcements", "news"), ("/", "home")):
                        run.get(path)
                        item = {"browser": name, "version": driver.capabilities.get("browserVersion"), "page": page, "requested_viewport": [width,height], "metrics": driver.execute_script(METRICS)}
                        shot = f"{name}-{width}x{height}-{page}.png"
                        driver.save_screenshot(str(run.shots / shot)); item["screenshot"] = "screenshots/"+shot
                        records.append(item)
                        if args.phase=='after':check_layout(item)
                    # A genuine admin login, no invented signed session.
                    if not driver.find_elements(By.CSS_SELECTOR, "[data-logout]"):
                        run.login(admin=True)
                    for path, page in (("/admin/bookings", "admin-bookings"), ("/admin/slots", "admin-slots")):
                        run.get(path)
                        item = {"browser": name, "version": driver.capabilities.get("browserVersion"), "page": page, "requested_viewport": [width,height], "metrics": driver.execute_script(METRICS)}
                        shot = f"{name}-{width}x{height}-{page}.png"
                        driver.save_screenshot(str(run.shots / shot)); item["screenshot"] = "screenshots/"+shot
                        records.append(item)
                        if args.phase=='after':check_layout(item)
                if args.phase=='after':functional.append({'browser':name,'checks':interactions(run,name)})
                print(name, args.phase, "layout observations saved", flush=True)
            finally:
                if driver is not original:
                    driver.quit()
    finally:
        if run:
            run.driver = original
            run.close()
    after = development_counts()
    summary = {"phase": args.phase, "parent_commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT).decode().strip(),
               "source_sha256": {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/"app").rglob("*") if p.is_file() and "__pycache__" not in p.parts},
               "database": "community_test", "development_counts_unchanged": before==after, "development_before":before,"development_after":after,"records":records,'functional':functional,
               'scope':'UAT defect regression for affected pages; not formal system compatibility testing', 'firefox_viewport_method':'test browser chrome minimum width removed; application DOM/CSS unchanged by viewport tool'}
    write_json(folder / "summary.json", summary)
    print("Evidence:",folder.relative_to(ROOT),flush=True)
    assert before == after


if __name__ == "__main__":
    main()
