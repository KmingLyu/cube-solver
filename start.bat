@echo off
REM 魔術方塊求解器：Windows 一鍵啟動（NFR-2）
REM   start.bat         用 uv 啟動（沒有 uv 會自動安裝，Python 也由 uv 自動下載）
REM   start.bat docker  用 Docker Compose 啟動
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if /i "%~1"=="docker" goto docker

REM 1. 檢查 uv；沒有就用官方 PowerShell 腳本安裝
where uv >nul 2>nul
if errorlevel 1 (
    echo [cube-solver] 找不到 uv，正在安裝...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if errorlevel 1 goto fail
    REM 安裝程式會把 uv 放在使用者目錄，這個視窗的 PATH 還沒更新，手動加上
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)

REM 2. 依 .python-version 與 uv.lock 建立環境
uv sync
if errorlevel 1 goto fail

REM 3. 建表 -> 啟動 server -> 開瀏覽器
uv run cube-solver
if errorlevel 1 goto fail
goto end

:docker
docker compose up -d
if errorlevel 1 goto fail
echo [cube-solver] 已啟動，請開啟 http://localhost:8000
goto end

:fail
echo [cube-solver] 啟動失敗，請查看上方訊息。
pause
exit /b 1

:end
endlocal
