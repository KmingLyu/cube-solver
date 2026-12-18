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
核心模組 SHALL 都有 pytest。每個 change MUST 依實際修改內容選擇測試，並通過 `uv run ruff check .` 和 `openspec validate --all --strict`。僅下列變更須通過完整測試 `uv run pytest`，混合變更命中任一項即適用。其餘只須通過快速測試 `uv run pytest -m "not slow"`。檔案路徑本身不決定測試範圍。

- 方塊底層運算（排列、方向、轉動、座標編碼）
- 搜尋演算法（搜尋、剪枝、可達性）
- 求解引擎（階段執行、目標與遮罩判定、啟發函數）
- 搜尋資料表（建表、表內容與查表邏輯）
- 解法定義（階段、目標、限定轉法等解法資料）
- 求解流程與運算邏輯（策略、拿法與視角換算、步驟組合、逾時與回退）
- 影響以上行為的執行期依賴變更，或新增、修改、移除慢測試本身

#### Scenario: change 完成
- **WHEN** 修改剪枝、座標編碼、階段判定、查表、解法目標或求解策略中的任一項
- **THEN** 執行完整測試（手動驗收，檢查 tasks 紀錄）

#### Scenario: 介面類 change 完成
- **WHEN** 只改介面、文件、打包、配色或純顯示資料
- **THEN** 執行快速測試（手動驗收，檢查 tasks 紀錄）

#### Scenario: 依行為區分同一模組的修改
- **WHEN** 一個 change 只改 api.py 的記號查詢或打亂文字解析，另一個改同檔的搜尋回退機制
- **THEN** 前者執行快速測試，後者執行完整測試（手動驗收，檢查 tasks 紀錄）

#### Scenario: 記號與求解視角混合變更
- **WHEN** 同時修改群組文字解析和求解用的視角換算
- **THEN** 執行完整測試（手動驗收，檢查 tasks 紀錄）

#### Scenario: 依賴與測試變更
- **WHEN** 更新影響搜尋運算的執行期依賴，或修改 slow 驗收案例
- **THEN** 任一情形均執行完整測試。僅修改開發工具或一般測試則執行快速測試（手動驗收，檢查 tasks 紀錄）
