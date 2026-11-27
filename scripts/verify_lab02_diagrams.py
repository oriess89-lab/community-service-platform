"""现有Chrome无头渲染本地SVG，输出供报告使用的真实图像。"""
import json
import os
from pathlib import Path

from selenium import webdriver

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(SE_CACHE_PATH=str(ROOT / ".tools/selenium"), SE_AVOID_STATS="true", NO_PROXY="localhost,127.0.0.1")
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
driver = webdriver.Chrome(options=options)
result = []
try:
    for name, width, height in (("module-structure", 1220, 650), ("capacity-flow", 920, 880)):
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        driver.get((ROOT / f"docs/diagrams/{name}.svg").as_uri())
        assert driver.find_elements("tag name", "svg")
        driver.save_screenshot(str(ROOT / f"docs/diagrams/{name}.png"))
        result.append({"source": f"docs/diagrams/{name}.svg", "image": f"docs/diagrams/{name}.png", "width": width, "height": height})
finally:
    driver.quit()
(ROOT / "evidence/construction/lab02/diagram-render.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
