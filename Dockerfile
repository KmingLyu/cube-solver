# 魔術方塊求解器（NFR-3）：docker compose up -d 即可執行
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# 先只複製相依清單並安裝套件：原始碼改動時這一層可以沿用快取
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# 再複製原始碼並安裝專案本身
COPY src ./src
RUN uv sync --frozen --no-dev

# build 時下載 cubing.js 到 web/vendor/，image 本身即可離線使用
RUN uv run --no-sync cube-solver vendor

ENV HOST=0.0.0.0 \
    PORT=8000 \
    OPEN_BROWSER=false \
    DATA_DIR=/app/data \
    NUMBA_CACHE_DIR=/app/data/numba-cache

EXPOSE 8000
VOLUME ["/app/data"]

# 啟動時先建表（已存在就直接讀檔），再啟動 server
CMD ["uv", "run", "--no-sync", "cube-solver"]
