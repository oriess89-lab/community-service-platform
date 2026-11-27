"""启动交付命令在明确测试环境的实际存活验证，不进行数据清理或开发库写入。"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    environment = dict(os.environ, APP_ENV="testing", PYTHONUTF8="1")
    process = subprocess.Popen([sys.executable, "-m", "scripts.serve_local", "--port", "5059"], cwd=ROOT, env=environment,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    report = {"environment": "testing", "database": "community_test", "port": 5059, "mutations": "none"}
    try:
        for _ in range(40):
            if process.poll() is not None:
                raise RuntimeError("Owned local launcher exited unexpectedly")
            try:
                with opener.open("http://127.0.0.1:5059/health", timeout=1) as response:
                    report.update(http=response.status, health=json.load(response))
                break
            except OSError:
                time.sleep(.2)
        else:
            raise RuntimeError("Owned local launcher was not ready")
        assert report["http"] == 200
    finally:
        process.terminate()
        try:
            stdout, _stderr = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill(); stdout, _stderr = process.communicate()
        # Only whitelisted startup identity lines enter public evidence.
        report["startup"] = [line for line in stdout.splitlines() if line.startswith(("environment=testing database=community_test account=community_test_runner@127.0.0.1", "Open http://127.0.0.1:5059/"))]
    assert len(report["startup"]) == 2
    (ROOT / "evidence/construction/lab04/local-launch.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("PASS: delivered local launcher started in testing/community_test and returned HTTP 200; owned process stopped")


if __name__ == "__main__":
    main()
