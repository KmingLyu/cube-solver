"""M1：FastAPI 伺服器與靜態前端的驗收測試。"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cube_solver.server.app import WEB_DIR, create_app

# 本檔多處用測試專用的 cross 解法（只做十字）
pytestmark = pytest.mark.usefixtures("cross_preset")


@pytest.fixture
def client() -> TestClient:
    """建立測試用的 FastAPI client。"""
    return TestClient(create_app())


def test_index_serves_twisty_player(client: TestClient) -> None:
    """首頁要是 HTML，並放一個 twisty-player 顯示 3D 方塊。"""
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "<twisty-player" in resp.text


def test_static_assets_are_served(client: TestClient) -> None:
    """app.js 與 style.css 能被瀏覽器取得。"""
    for path in ("/app.js", "/cubing-loader.js", "/style.css", "/vendor-config.js"):
        assert client.get(path).status_code == 200


def test_meta(client: TestClient) -> None:
    """GET /meta 回傳 spec 第 6 節的欄位。"""
    resp = client.get("/meta")
    assert resp.status_code == 200
    data = resp.json()
    lbl_stages = [
        "底層十字",
        "底層角塊",
        "中層邊塊",
        "頂層十字",
        "頂層角塊方向",
        "頂層角塊位置",
        "頂層邊塊位置",
    ]
    assert {"id": "lbl", "name": "LBL", "stages": lbl_stages} in data["methods"]
    assert data["notations"][0] == "standard"
    assert data["tables_ready"] is True
    assert len(data["moves"]) == 18
    assert data["moves"][:3] == ["U", "U2", "U'"]


def test_timeout_not_in_ui_and_default_is_generous() -> None:
    """時限不在 UI 上設定；程式預設 60 秒，足夠分階段解法跑完。"""
    import inspect

    from cube_solver import api
    from cube_solver.server.app import SolveRequest

    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert 'id="timeout"' not in html
    assert inspect.signature(api.solve).parameters["timeout_s"].default == 60
    assert SolveRequest.model_fields["timeout_s"].default == 60


def test_meta_optimal_methods(client: TestClient) -> None:
    """/meta 列出可證明最短的解法（只有一段且是整顆復原），前端據此說明超時的意義。"""
    data = client.get("/meta").json()
    assert data["optimal_methods"] == ["optimal"]


def test_meta_notation_aliases(client: TestClient) -> None:
    """前端取得可用代號，用於隨機打亂與現有解法的記號切換。"""
    data = client.get("/meta").json()
    assert data["notation_aliases"]["standard"] == {}
    assert data["notation_aliases"]["mine"]["Sx"] == ["R", "U", "R'", "U'"]
    assert "Mx" not in data["notation_aliases"]["mine"]


def test_meta_reloads_notation_aliases(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """修改 YAML 後重新取得設定，就能讀到新代號，不需要重啟。"""
    from cube_solver.notation import mapping

    preset = tmp_path / "chinese.yaml"
    preset.write_text('name: chinese\naliases:\n  右上: "R U"\n', encoding="utf-8")
    monkeypatch.setattr(mapping, "PRESET_DIR", tmp_path)
    assert client.get("/meta").json()["notation_aliases"]["chinese"] == {"右上": ["R", "U"]}
    preset.write_text('name: chinese\naliases:\n  右: "R"\n', encoding="utf-8")
    assert client.get("/meta").json()["notation_aliases"]["chinese"] == {"右": ["R"]}


def _web_text() -> str:
    """把 web/ 下所有 html/js 文字串起來，方便檢查。"""
    files = [*WEB_DIR.glob("*.html"), *WEB_DIR.glob("*.js")]
    return "\n".join(Path(f).read_text(encoding="utf-8") for f in files)


def test_cubing_version_is_pinned_in_one_place() -> None:
    """cubing.js 版本號必須鎖死（x.y.z），且只寫在一處（NFR-5）。"""
    text = _web_text()
    versions = re.findall(r"CUBING_VERSION\s*=\s*\"([^\"]+)\"", text)
    assert len(versions) == 1
    assert re.fullmatch(r"\d+\.\d+\.\d+", versions[0])
    # CDN 網址不得出現未鎖定版本的 cubing（例如 cubing@latest 或沒有 @）
    assert "cubing@latest" not in text
    assert not re.search(r"npm/cubing(?!@)", text)


def test_import_map_loader_runs_before_modules() -> None:
    """import map 必須在任何 module script 之前建立，否則瀏覽器會忽略它。"""
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert html.index("cubing-loader.js") < html.index('type="module"')


def test_solve_cross_endpoint(client: TestClient) -> None:
    resp = client.post("/solve", json={"scramble": "R U F D2 L B2", "method": "cross"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["method"] == "cross"
    assert data["stages"][0]["name"] == "Cross"
    assert data["total_length"] == data["stages"][0]["length"] <= 8
    assert data["scramble_standard"] == "R U F D2 L B2"


def test_solve_errors(client: TestClient) -> None:
    # 打亂與 facelet 二擇一
    assert client.post("/solve", json={"method": "cross"}).status_code == 422
    # 未定義的代號：指出 token
    resp = client.post("/solve", json={"scramble": "R Q", "method": "cross"})
    assert resp.status_code == 422
    assert resp.json()["detail"]["token"] == "Q"
    # 不合法的 facelet
    resp = client.post("/solve", json={"facelets": "U" * 54, "method": "cross"})
    assert resp.status_code == 422
    # 不存在的解法
    assert client.post("/solve", json={"scramble": "R", "method": "nope"}).status_code == 422


def test_vendor_config(client: TestClient) -> None:
    resp = client.get("/vendor-config.js")
    assert resp.status_code == 200
    assert "window.CUBING_VENDOR" in resp.text


def test_vendor_reads_pinned_versions_from_loader() -> None:
    """vendor 指令沿用 cubing-loader.js 中的版本號（單一設定處）。"""
    from cube_solver.server.vendor import pinned_versions

    versions = pinned_versions()
    assert set(versions) == {"cubing", "three", "random-uint-below"}
    assert all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions.values())


def test_static_files_are_revalidated(client: TestClient) -> None:
    assert client.get("/app.js").headers["cache-control"] == "no-cache"
