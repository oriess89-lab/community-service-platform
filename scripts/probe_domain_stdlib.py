"""可使用python -I -S运行，证明领域文件只需标准库，不依赖数据库。"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("isolated_booking", ROOT / "app/domain/booking.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
assert module.validate_capacity(2, 1) == 1
assert module.count_occupied((module.Reservation(1, 1, 10, module.Status.COMPLETED),), 10) == 1
assert "flask" not in sys.modules and "sqlalchemy" not in sys.modules
print(json.dumps({"status": "passed", "capacity_result": 1, "completed_occupancy": 1,
                  "flask_loaded": False, "sqlalchemy_loaded": False,
                  "command_mode": "python -I -S; source loaded directly with stdlib importlib"}, indent=2))
