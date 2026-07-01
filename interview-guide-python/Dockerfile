# ==============================================================================
# 第一阶段：构建环境 (Builder Stage)
# 作用：安装系统依赖和 Python 依赖，编译 asyncpg 等需要 C 扩展的包
# ==============================================================================
FROM python:3.12-slim AS builder

# 配置国内镜像源加速 apt/pip 下载
# 使用清华大学镜像源 (Debian Trixie)
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources \
    && sed -i 's|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources

# 安装编译 asyncpg / psycopg 所需的系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 配置 pip 国内镜像源
RUN pip config set global.index-url http://mirrors.aliyun.com/pypi/simple \
    && pip config set global.trusted-host mirrors.aliyun.com

# 创建虚拟环境，确保依赖隔离
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# 1. 优先复制依赖定义文件
# 技巧：利用 Docker 缓存层机制，只要 pyproject.toml 不变，依赖层就会被缓存
COPY pyproject.toml .

# 2. 安装项目依赖到虚拟环境
# 创建空包避免 pip install -e . 失败（源码还没复制进来）
RUN mkdir -p app && touch app/__init__.py && \
    pip install --no-cache-dir -e . && \
    rm -rf app

# ==============================================================================
# 第二阶段：运行环境 (Runtime Stage)
# 作用：使用精简的运行时环境，只包含必要的系统库
# ==============================================================================
FROM python:3.12-slim

# 配置国内镜像源加速 apt 下载
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources \
    && sed -i 's|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources

# 安装运行时系统依赖
# libpq5: asyncpg 运行时需要 PostgreSQL 客户端库
# libpango-1.0-0 / libgdk-pixbuf2.0-0 / libffi8 / libcairo2 / libpangocairo-1.0-0: WeasyPrint PDF 导出依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libffi8 \
    libcairo2 \
    libpangocairo-1.0-0 \
    openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*

# 从 builder 阶段复制虚拟环境
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# 复制应用源码
COPY app/ app/
COPY scripts/ scripts/

# 创建非 root 用户运行应用
RUN useradd --create-home --shell /bin/bash appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

# 启动 FastAPI 应用
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
