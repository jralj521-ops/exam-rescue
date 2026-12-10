# 期末急救站 —— 生产镜像
# 纯标准库，没有 pip install，所以镜像很小、构建很快

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    HOST=0.0.0.0

WORKDIR /app

# 只有三个 Python 文件和静态资源，全部是 COPY，无需构建依赖
COPY server.py engine.py llm.py ./
COPY static ./static

# 数据目录（Railway Volume 挂载在 /app/data）。
# 注意：Volume 挂载目录由 root 拥有，容器须以 root 运行，
# 否则应用无法写入 /app/data/app.db（sqlite3.OperationalError）。
RUN mkdir -p /app/data

EXPOSE 8000

# 容器自己会报告是否活着，平台据此判断要不要重启
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3).status == 200 else 1)"

CMD ["python3", "server.py"]
# 期末急救站 —— 生产镜像
# 纯标准库，没有 pip install，所以镜像很小、构建很快

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    HOST=0.0.0.0

WORKDIR /app

# 只有三个 Python 文件和静态资源，全部是 COPY，无需构建依赖
COPY server.py engine.py llm.py ./
COPY static ./static

# 数据目录 + 非 root 用户
RUN mkdir -p /app/data \
 && useradd --create-home --uid 10001 appuser \
 && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# 容器自己会报告是否活着，平台据此判断要不要重启
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3).status == 200 else 1)"

CMD ["python3", "server.py"]
