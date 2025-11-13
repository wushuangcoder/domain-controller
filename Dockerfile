# ========== 构建阶段 ==========
FROM python:3.12-slim AS builder

# 安装 ca-certificates 和 curl（slim 镜像默认没有）
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*


# 安装 uv（官方脚本）
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:$PATH"

WORKDIR /app

# 仅复制依赖文件（最大化层缓存）
COPY pyproject.toml uv.lock ./
COPY src/ ./src/

# 安装生产依赖到 .venv
RUN uv sync --frozen --no-dev

# ========== 运行阶段 ==========
FROM python:3.12-slim


ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app

# 从构建阶段复制虚拟环境
COPY --from=builder /app/.venv ./.venv

COPY src/ ./src/
COPY pyproject.toml ./
RUN mkdir -p /app/config
RUN mkdir -p /app/logs

# 激活虚拟环境
ENV PATH="/app/.venv/bin:$PATH"

CMD ["domain-controller"]