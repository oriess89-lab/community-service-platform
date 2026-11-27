import json
import os
from pathlib import Path

from selenium import webdriver

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(SE_CACHE_PATH=str(ROOT / ".tools/selenium"), SE_AVOID_STATS="true", NO_PROXY="localhost,127.0.0.1")
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
driver = webdriver.Chrome(options=options)
records = []
try:
    for name in ("lab03-classes", "lab03-er"):
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 1120, "height": 1060, "deviceScaleFactor": 1, "mobile": False})
        driver.get((ROOT / f"docs/diagrams/{name}.svg").as_uri())
        assert driver.find_elements("tag name", "svg")
        driver.save_screenshot(str(ROOT / f"docs/diagrams/{name}.png"))
        records.append({"source": f"docs/diagrams/{name}.svg", "image": f"docs/diagrams/{name}.png", "size": [1120, 1060]})
finally:
    driver.quit()
(ROOT / "evidence/construction/lab03/diagram-render.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print("Rendered two actual local engineering diagrams with existing Chrome")
