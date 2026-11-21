"""架構規則：核心不得依賴 web 或介面套件；介面只透過 api 使用演算法。"""

import ast
from pathlib import Path

import cube_solver

PACKAGE_DIR = Path(cube_solver.__file__).parent
WEB_PACKAGES = {"fastapi", "starlette", "uvicorn"}
GUI_PACKAGES = {"PySide6", "pyqtgraph", "OpenGL", "shiboken6"}
# 只有這些位置可以 import 介面套件
ALLOWED = {PACKAGE_DIR / "gui", PACKAGE_DIR / "__main__.py"}
# 介面層不可以直接碰的核心模組（要透過 api）
ALGORITHM_MODULES = {"search", "engine", "tables"}


def _is_allowed(path: Path) -> bool:
    return any(path == a or a in path.parents for a in ALLOWED)


def _imports(path: Path) -> list[str]:
    """一個檔案 import 的模組名稱。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_core_does_not_import_web_packages() -> None:
    """整個套件都不再使用 web 套件（HTTP API 已移除）。"""
    offenders = [
        f"{path.name}: {n}"
        for path in PACKAGE_DIR.rglob("*.py")
        for n in _imports(path)
        if n.split(".")[0] in WEB_PACKAGES
    ]
    assert offenders == []


def test_core_does_not_import_gui_packages() -> None:
    """掃描 gui/ 與 __main__.py 以外的所有模組：不得 import 介面套件。"""
    offenders = [
        f"{path.name}: {n}"
        for path in PACKAGE_DIR.rglob("*.py")
        if not _is_allowed(path)
        for n in _imports(path)
        if n.split(".")[0] in GUI_PACKAGES
    ]
    assert offenders == []


def test_gui_uses_api_not_algorithms() -> None:
    """gui/ 只透過 api 使用演算法，不直接 import search／engine／tables。"""
    offenders = [
        f"{path.name}: {n}"
        for path in (PACKAGE_DIR / "gui").rglob("*.py")
        for n in _imports(path)
        if n.startswith("cube_solver.") and n.split(".")[1] in ALGORITHM_MODULES
    ]
    assert offenders == []


def test_no_web_dependencies() -> None:
    """pyproject.toml 不再依賴 fastapi、uvicorn、httpx。"""
    text = (PACKAGE_DIR.parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    for name in ("fastapi", "uvicorn", "httpx"):
        assert f'"{name}' not in text
