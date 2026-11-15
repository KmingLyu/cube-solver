"""FastAPI 應用程式：提供 API 並 serve 靜態前端（web/）。"""

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from cube_solver.core.moves import MOVE_NAMES

WEB_DIR: Path = Path(__file__).resolve().parent.parent / "web"
"""前端靜態檔所在目錄。"""


def create_app() -> FastAPI:
    """建立 FastAPI app。

    用 factory 函式而不是模組層級的全域 app，
    讓 uvicorn 的 reload 模式與測試都能各自建立乾淨的實例。
    """
    app = FastAPI(title="cube-solver")

    @app.get("/meta")
    def meta() -> dict[str, Any]:
        """回傳前端下拉選單需要的資料（M1 為 stub：尚無解法與自訂代號）。"""
        return {
            "methods": [],
            "notations": ["standard"],
            "moves": MOVE_NAMES,
            "tables_ready": True,
        }

    # 靜態檔要最後 mount：掛在 "/" 會接住所有路徑，先註冊的 API 路由才不會被蓋掉
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
