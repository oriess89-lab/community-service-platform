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
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.support.ui import WebDriverWait

from scripts.browser_stage04 import BrowserRun, ROOT, SH, write_json
from scripts.run_stage04 import development_counts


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
        scale = 4/3 if width < 500 else 1
        with driver.context(driver.CONTEXT_CHROME):
            driver.execute_script("Services.prefs.setCharPref('layout.css.devPixelsPerPx',arguments[0])", str(scale))
        driver.set_window_size(max(500,round(width*scale)), round(height*scale)+150)
        for _ in range(5):
            actual = driver.execute_script("return {width:innerWidth,height:innerHeight}")
            size = driver.get_window_size()
            driver.set_window_size(max(500,size["width"]+round((width-actual["width"])*scale)), size["height"]+round((height-actual["height"])*scale))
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
    try:
        run = BrowserRun(folder)
        original = run.driver
        run.reset()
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
                    # A genuine admin login, no invented signed session.
                    if not driver.find_elements(By.CSS_SELECTOR, "[data-logout]"):
                        run.login(admin=True)
                    for path, page in (("/admin/bookings", "admin-bookings"), ("/admin/slots", "admin-slots")):
                        run.get(path)
                        item = {"browser": name, "version": driver.capabilities.get("browserVersion"), "page": page, "requested_viewport": [width,height], "metrics": driver.execute_script(METRICS)}
                        shot = f"{name}-{width}x{height}-{page}.png"
                        driver.save_screenshot(str(run.shots / shot)); item["screenshot"] = "screenshots/"+shot
                        records.append(item)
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
               "database": "community_test", "development_counts_unchanged": before==after, "development_before":before,"development_after":after,"records":records}
    write_json(folder / "summary.json", summary)
    print("Evidence:",folder.relative_to(ROOT),flush=True)
    assert before == after


if __name__ == "__main__":
    main()
