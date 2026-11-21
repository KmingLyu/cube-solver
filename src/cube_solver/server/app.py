"""FastAPI 應用程式：只做輸入解析、呼叫 `solve()`、包成 JSON；同時 serve 靜態前端。"""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cube_solver import api
from cube_solver.core.facelet import to_cubie
from cube_solver.core.moves import MOVE_NAMES
from cube_solver.errors import (
    InvalidInputError,
    NotationError,
    SolveTimeoutError,
    TablesNotReadyError,
)

WEB_DIR: Path = Path(__file__).resolve().parent.parent / "web"
"""前端靜態檔所在目錄。"""


class SolveRequest(BaseModel):
    """POST /solve 的請求；scramble 與 facelets 二擇一。"""

    scramble: str | None = None
    facelets: str | None = None
    method: str = "optimal"
    strategy: str = "ida"
    notation: str = "standard"
    allowed_moves: str | list[str] | None = None
    allow_rotations: bool = False
    timeout_s: float = Field(default=api.DEFAULT_TIMEOUT_S, gt=0, le=600)


def create_app() -> FastAPI:
    """建立 FastAPI app。

    用 factory 函式而不是模組層級的全域 app，
    讓 uvicorn 的 reload 模式與測試都能各自建立乾淨的實例。
    """
    app = FastAPI(title="cube-solver")

    @app.middleware("http")
    async def revalidate_static(request: Request, call_next):  # type: ignore[no-untyped-def]
        """前端檔案要求瀏覽器每次用 ETag 驗證，改版後不會拿到舊檔。

        vendor 檔案的版本號寫在路徑裡、內容不會變，可以長期快取。
        """
        response = await call_next(request)
        if "/vendor/" in request.url.path:
            response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
        else:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.get("/meta")
    def meta() -> dict[str, Any]:
        """回傳前端下拉選單需要的資料。"""
        return {
            "methods": api.method_infos(),
            "optimal_methods": api.optimal_method_ids(),
            "notations": api.notation_names(),
            "notation_aliases": api.notation_aliases(),
            "moves": MOVE_NAMES,
            "tables_ready": api.tables_ready(),
        }

    # 用 def（不是 async def）：求解是 CPU 密集工作，FastAPI 會把它丟進 threadpool，
    # 不會卡住其他 request（例如 /meta 或靜態檔）。
    @app.post("/solve")
    def solve(req: SolveRequest) -> dict[str, Any]:
        """求解。錯誤對應：422 輸入不合法、408 超時無解、503 表未建立。"""
        has_scramble = bool(req.scramble and req.scramble.strip())
        has_facelets = bool(req.facelets and req.facelets.strip())
        if has_scramble == has_facelets:
            raise HTTPException(422, "scramble 與 facelets 必須二擇一")
        try:
            # facelet 先轉成 CubieCube，避免與打亂序列混淆
            state = to_cubie(req.facelets or "") if has_facelets else (req.scramble or "")
            solution = api.solve(
                state,
                method=req.method,
                notation=req.notation,
                allowed_moves=req.allowed_moves,
                allow_rotations=req.allow_rotations,
                strategy=req.strategy,
                timeout_s=req.timeout_s,
            )
        except NotationError as e:
            raise HTTPException(422, {"message": str(e), "token": e.token}) from e
        except InvalidInputError as e:
            raise HTTPException(422, str(e)) from e
        except SolveTimeoutError as e:
            raise HTTPException(408, str(e)) from e
        except TablesNotReadyError as e:
            raise HTTPException(503, str(e)) from e
        return asdict(solution)

    @app.get("/vendor-config.js", include_in_schema=False)
    def vendor_config() -> Response:
        """告訴前端 web/vendor/ 下有哪些已下載的套件（離線用），沒有就用 CDN。"""
        vendor = WEB_DIR / "vendor"
        packages = sorted(p.name for p in vendor.iterdir() if p.is_dir()) if vendor.is_dir() else []
        body = f"window.CUBING_VENDOR = {json.dumps(packages)};\n"
        return Response(body, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    # 靜態檔要最後 mount：掛在 "/" 會接住所有路徑，先註冊的 API 路由才不會被蓋掉
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
