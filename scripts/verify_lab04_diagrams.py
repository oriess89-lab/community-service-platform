"""工程图独立渲染检查；不启动业务服务器，不接触数据库。"""
import json
import os
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(SE_CACHE_PATH=str(ROOT / ".tools/selenium"), SE_AVOID_STATS="true", SE_OFFLINE="true", NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
drivers = sorted((ROOT / ".tools/selenium/chromedriver").rglob("chromedriver.exe"))
driver = webdriver.Chrome(service=Service(str(drivers[-1])), options=options)
records = []
try:
    for name, width, height in (("lab04-user-flow", 1120, 1200), ("lab04-admin-flow", 1120, 1110), ("lab04-pages", 1440, 1110)):
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        driver.get((ROOT / f"docs/diagrams/{name}.svg").as_uri())
        assert driver.find_elements("tag name", "svg")
        driver.save_screenshot(str(ROOT / f"docs/diagrams/{name}.png"))
        records.append({"source": f"docs/diagrams/{name}.svg", "image": f"docs/diagrams/{name}.png", "viewport": [width, height]})
finally:
    driver.quit()
(ROOT / "evidence/construction/lab04/diagram-render.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print("Rendered three actual engineering diagrams; no business/database tests rerun")
