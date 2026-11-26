"""启动真实本地进程并验证HTTP及三浏览器工具链，保留原始结果。"""

import argparse
import importlib.metadata as metadata
import json
import os
import platform
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TIMEZONE = timezone(timedelta(hours=8), name="Asia/Shanghai")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browsers", action="store_true")
    parser.add_argument("--port", type=int, default=5051)
    args = parser.parse_args()
    stamp = datetime.now(LOCAL_TIMEZONE).strftime("%Y%m%d-%H%M%S")
    evidence = ROOT / "evidence/construction/lab01" / stamp
    evidence.mkdir(parents=True, exist_ok=False)
    result = {"started_at": datetime.now(LOCAL_TIMEZONE).isoformat(),
              "stage": "construction-lab01", "business_implemented": False,
              "version_context": "pre-commit working tree; see docs/git-history.txt for committed mapping",
              "python": sys.version, "os": platform.platform(), "browsers": [], "http": {}}
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", APP_ENV="testing", SE_CACHE_PATH=str(ROOT / ".tools/selenium"),
               SE_AVOID_STATS="true", NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PERF_DATABASE_URL", "SECRET_KEY", "IDLE_TIMEOUT_SECONDS"):
        env.pop(key, None)
    # 避免自动读取用户本地.env，基础验证不接触任何数据库。
    env["FLASK_SKIP_DOTENV"] = "1"
    process = None
    log = (evidence / "server.txt").open("w", encoding="utf-8")
    try:
        command = [sys.executable, "-m", "flask", "--app", "app:create_app", "run", "--host", "127.0.0.1",
                   "--port", str(args.port), "--no-debugger", "--no-reload"]
        result["command"] = command
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        base = f"http://127.0.0.1:{args.port}"
        for _ in range(80):
            if process.poll() is not None:
                raise RuntimeError("Owned Flask server exited before readiness")
            try:
                with opener.open(base + "/health", timeout=1) as response:
                    result["http"]["health"] = {"status": response.status, "body": json.load(response)}
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Owned Flask server did not become ready")
        with opener.open(base, timeout=5) as response:
            page = response.read().decode("utf-8")
            assert response.status == 200 and "平台建设中" in page
            result["http"]["home"] = {"status": response.status, "six_modules": page.count('class="module-card h-100"') == 6}
        if args.browsers:
            from selenium import webdriver
            from selenium.webdriver.common.by import By
            # 各个驱动以本进程环境获取缓存及代理设置，启动子进程不继承数据库配置。
            os.environ.update(SE_CACHE_PATH=env["SE_CACHE_PATH"], SE_AVOID_STATS="true",
                              NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
            for name, factory in (("chrome", webdriver.Chrome), ("edge", webdriver.Edge), ("firefox", webdriver.Firefox)):
                driver, item = None, {"name": name}
                try:
                    options = {"chrome": webdriver.ChromeOptions, "edge": webdriver.EdgeOptions,
                               "firefox": webdriver.FirefoxOptions}[name]()
                    options.add_argument("-headless" if name == "firefox" else "--headless=new")
                    if name == "firefox":
                        candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Mozilla Firefox/firefox.exe",
                                      Path("C:/Program Files/Mozilla Firefox/firefox.exe"),
                                      ROOT / ".tools/firefox/firefox.exe"]
                        for candidate in candidates:
                            if candidate.is_file():
                                options.binary_location = str(candidate)
                                break
                    driver = factory(options=options)
                    driver.set_page_load_timeout(30)
                    driver.set_window_size(1366, 768)
                    driver.get(base)
                    assert "便民服务" in driver.find_element(By.TAG_NAME, "h1").text
                    assert len(driver.find_elements(By.CLASS_NAME, "module-card")) == 6
                    screenshot = f"{name}-1366x768.png"
                    driver.save_screenshot(str(evidence / screenshot))
                    item.update(status="passed", version=driver.capabilities.get("browserVersion"),
                                title=driver.title, screenshot=screenshot,
                                viewport=driver.execute_script("return {width:innerWidth,height:innerHeight}"))
                    if name == "chrome":
                        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 667, "deviceScaleFactor": 1, "mobile": True})
                        driver.get(base)
                        assert driver.execute_script("return document.documentElement.scrollWidth <= innerWidth")
                        driver.save_screenshot(str(evidence / "chrome-mobile-375x667.png"))
                        item["mobile_foundation_layout"] = "passed"
                except Exception as error:
                    # Selenium异常只处理无凭据的基础页/驱动操作。
                    item.update(status="failed", error_type=type(error).__name__, error=str(error)[:2500])
                finally:
                    if driver:
                        driver.quit()
                    result["browsers"].append(item)
        result["status"] = "passed" if all(item["status"] == "passed" for item in result["browsers"]) else "partial"
    except Exception as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        log.close()
        result["finished_at"] = datetime.now(LOCAL_TIMEZONE).isoformat()
        (evidence / "run.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"evidence": str(evidence), **result}, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
