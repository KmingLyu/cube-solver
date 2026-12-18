# AGENTS.md

本專案是 3x3 魔術方塊自動求解器：全部用 Python 實作的桌面程式（演算法 + PySide6 介面 + pyqtgraph 3D 動畫），以 PyInstaller 打包成 Mac／Windows 安裝檔。

**規格用 OpenSpec 管理：[`openspec/specs/`](openspec/specs/) 是唯一的規格來源，開始任何工作前先讀相關的 capability。**
架構總覽、名詞、里程碑歷史與待確認事項在 [`docs/architecture.md`](docs/architecture.md)（不含規範性需求）。

## 工作方式

- 所有變更都以 OpenSpec change 進行，一次只做一個 change
- 規格沒寫的事先問使用者，不自行發揮
- 每個 change：
  1. `/opsx:propose <名稱>` 產生 proposal、design、tasks 與差異規格（`ADDED` / `MODIFIED` / `REMOVED Requirements`），給使用者確認後才實作
  2. `/opsx:apply` 實作：先寫測試（Scenario → pytest），再寫程式
  3. 依下方「測試範圍」選擇測試指令，在 tasks 記錄原因和結果。測試及 `uv run ruff check .` 都要通過。
  4. 更新 `README.md`（必要時也更新 `docs/architecture.md`）
  5. `/opsx:archive` 把差異併回 `openspec/specs/`，並確認 `openspec validate --all --strict` 通過
  6. 一個 change 一個 commit，訊息開頭寫 change 名稱，例如 `desktop-app: PySide6 介面`

## 測試範圍

預設只跑 `uv run pytest -m "not slow"`。依實際改動對照 [architecture 的「可測試」白名單](openspec/specs/architecture/spec.md#requirement-可測試)，只有命中任一項才跑 `uv run pytest`，混合變更也適用。

- 完整測試涵蓋方塊底層運算、搜尋演算法、求解引擎、搜尋資料表、解法定義、求解流程與運算邏輯，以及影響上述行為的執行期依賴或慢測試本身的變更。
- 只改群組語法、代號對照、介面、文件、打包或一般測試時跑快速測試。同一檔案中，改代號查詢跑快速測試，改求解視角換算或搜尋策略跑完整測試。

## 程式風格

- Python 3.12、全面 type hints、公開函式寫 docstring
- 註解與 docstring 用繁體中文，識別字用英文
- 可讀性優先（使用者藉此學習 Python）：演算法關鍵步驟註解說明「為什麼」
- 格式與 lint 用 ruff；不引入 `openspec/specs/architecture` 未列的套件，需要時先問

## 架構原則

- `src/cube_solver/` 核心不得 import 介面套件（PySide6、pyqtgraph、OpenGL）；只有 `gui/` 與 `__main__.py` 可以
- `gui/` 只透過 `api.py` 使用演算法，不直接 import `search/`、`engine/`、`tables/`
- 核心只認 18 種面轉；記號轉換（自訂代號、x/y/z）全部在 `notation/` 層
- 解法只是資料：`engine/`、`search/`、`core/` 中不得出現任何解法名稱（如 cfop、roux），也不得有針對特定解法的分支；解法只存在於 `methods/presets/*.yaml`

## 禁止事項

- 不得修改或刪除已通過的測試來讓新程式通過
- 不得在求解時建表（表只在啟動階段或 `build-tables` 建立）
- 不得把 `data/` 或 `.venv` 進版控
- 效能優化不得改變 `solve()` 的介面

## 常用指令

```bash
uv run cube-solver                # 開啟桌面程式（建表 → 主視窗）
uv run cube-solver build-tables   # 只建表
uv run cube-solver --self-test    # 不開視窗的自我測試
uv run pytest                     # 完整測試（命中白名單時執行）
uv run pytest -m "not slow"       # 預設快速測試
uv run ruff check .               # lint
bash packaging/build_macos.sh     # Mac 打包（.app、.dmg）
openspec list               # 進行中的 change
openspec validate --all --strict   # 檢查規格格式
```
