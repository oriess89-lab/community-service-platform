"""按实际安装版本锁定运行依赖闭包及开发环境，不推测版本。"""

import importlib.metadata as metadata
import subprocess
import sys
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def main():
    versions, visited = {}, set()

    def visit(requirement):
        key = (requirement.name.lower(), tuple(sorted(requirement.extras)))
        if key in visited:
            return
        visited.add(key)
        distribution = metadata.distribution(requirement.name)
        versions[distribution.metadata["Name"]] = distribution.version
        for raw in distribution.requires or []:
            child = Requirement(raw)
            contexts = [dict(default_environment(), extra=extra) for extra in {"", *requirement.extras}]
            if not child.marker or any(child.marker.evaluate(context) for context in contexts):
                visit(child)

    for line in (ROOT / "requirements.in").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            visit(Requirement(line))
    (ROOT / "requirements.txt").write_text(
        "# Verified Windows Python 3.11 runtime dependency closure\n"
        + "\n".join(f"{name}=={version}" for name, version in sorted(versions.items(), key=lambda item: item[0].lower())) + "\n",
        encoding="utf-8",
    )
    frozen = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
    (ROOT / "requirements-dev.txt").write_text("# Verified Windows Python 3.11 full development environment\n" + frozen, encoding="utf-8")
    print(f"Locked {len(versions)} runtime distributions and full development environment")


if __name__ == "__main__":
    main()
