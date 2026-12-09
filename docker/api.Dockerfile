# CyberLab API / worker / migrate 共用镜像（phase2 §1.2；OPS-W1-01）
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend/src \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend

# 非 root 运行（W1 验收 a）
RUN groupadd --gid 10001 cyberlab \
 && useradd --uid 10001 --gid cyberlab --no-create-home --shell /usr/sbin/nologin cyberlab

# 仅安装后端锁定的依赖（业务代码随 COPY backend/ 进入）
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY backend/ /app/backend/
COPY docker/entrypoint.sh /app/docker/entrypoint.sh
RUN chmod +x /app/docker/entrypoint.sh && chown -R cyberlab:cyberlab /app

USER cyberlab

# 单 worker；migrate 通过 compose command 覆盖为 alembic upgrade head
CMD ["uvicorn", "cyberlab.main_api:app", "--host", "0.0.0.0", "--port", "8000"]
