# architecture

## Purpose

整體架構限制：演算法核心與介面解耦，解法只是資料。程式風格與開發流程見 `AGENTS.md`，架構總覽與名詞見 `docs/architecture.md`。

## Requirements

### Requirement: 核心與介面解耦
`src/cube_solver/` 核心（`core/`、`notation/`、`tables/`、`search/`、`engine/`、`methods/`、`api.py`）MUST NOT import PySide6、pyqtgraph、OpenGL 或任何介面套件，可以單獨在 Jupyter 或 CLI 使用。只有 `gui/` 與 `__main__.py` 可以 import 介面套件；介面層只透過 `api.py` 使用演算法。

#### Scenario: 核心不依賴 web 套件
- **WHEN** 檢查核心模組的 import
- **THEN** 不含 FastAPI 或任何 web 套件

#### Scenario: 核心不依賴介面套件
- **WHEN** 檢查 `gui/` 與 `__main__.py` 以外所有模組的 import
- **THEN** 不含 PySide6、pyqtgraph、OpenGL 或其他介面套件

#### Scenario: 介面只透過 api.py 使用演算法
- **WHEN** 檢查 `gui/` 的 import
- **THEN** 只從核心 import `api`、`notation` 與 `core` 中的資料型別，不直接 import `search/`、`engine/`、`tables/`

### Requirement: 演算法用 Python
演算法 SHALL 用 Python 撰寫：優先可讀性，加上 type hints 與 docstring；只有效能瓶頸才用 numpy / numba，且 MUST NOT 改變介面。

#### Scenario: 效能優化不改介面
- **WHEN** 以 numba 加速某個搜尋函式
- **THEN** `solve()` 與 API 的介面不變，既有測試全數通過

### Requirement: 套件清單
執行期套件 SHALL 限於 numpy、numba、sympy、pyyaml、pyside6、pyqtgraph、PyOpenGL、platformdirs；開發用 pytest、pytest-qt、ruff、pyinstaller。引入其他套件前 MUST 先徵得使用者同意。

#### Scenario: 新增套件
- **WHEN** 實作需要清單以外的套件
- **THEN** 先詢問使用者，同意後再更新本清單

#### Scenario: 不再依賴 web 套件
- **WHEN** 檢查 `pyproject.toml` 的依賴
- **THEN** 不含 fastapi、uvicorn、httpx

### Requirement: 可測試
核心模組 SHALL 都有 pytest。每個 change 完成時 `ruff check` MUST 全綠；有修改演算法核心（`src/cube_solver/` 中 `gui/` 與 `__main__.py` 以外的程式碼，或 `methods/presets/*.yaml`）的 change 要 `uv run pytest` 全綠，沒有修改核心的介面類 change 只需 `uv run pytest -m "not slow"` 全綠。

#### Scenario: change 完成
- **WHEN** 一個修改演算法核心的 change 標記完成
- **THEN** `uv run pytest` 與 `ruff check` 都通過

#### Scenario: 介面類 change 完成
- **WHEN** 一個只修改介面、文件、打包或資料檔的 change 標記完成
- **THEN** `uv run pytest -m "not slow"` 與 `ruff check` 都通過（手動驗收：依 tasks 的紀錄）
