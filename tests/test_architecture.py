"""架構規則：核心不得依賴 web 套件（NFR-4）。"""

import ast
from pathlib import Path

import cube_solver

PACKAGE_DIR = Path(cube_solver.__file__).parent
WEB_PACKAGES = {"fastapi", "starlette", "uvicorn"}
# 只有這些位置可以 import web 套件
ALLOWED = {PACKAGE_DIR / "server", PACKAGE_DIR / "__main__.py"}


def _is_allowed(path: Path) -> bool:
    return any(path == a or a in path.parents for a in ALLOWED)


def test_core_does_not_import_web_packages() -> None:
    """掃描 server/ 與 __main__.py 以外的所有模組。"""
    offenders: list[str] = []
    for path in PACKAGE_DIR.rglob("*.py"):
        if _is_allowed(path):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            offenders += [f"{path.name}: {n}" for n in names if n.split(".")[0] in WEB_PACKAGES]
    assert offenders == []
