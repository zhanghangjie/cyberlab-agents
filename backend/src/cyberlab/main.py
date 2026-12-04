"""CyberLab API 极简入口（本批仅提供 /health）。

本模块不连接数据库即可启动；/health 每次以 SELECT 1 探测 DB 状态。
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI
from sqlalchemy import text

from cyberlab.db.session import engine

logger = logging.getLogger(__name__)

app = FastAPI(title="CyberLab API", version="0.1.0")


async def _probe_db() -> None:
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


@app.get("/health")
async def health() -> dict[str, object]:
    """存活探针：进程存活即 ok=true；db 字段独立反映数据库可达性。"""
    db_status = "down"
    try:
        await asyncio.wait_for(_probe_db(), timeout=2.0)
        db_status = "up"
    except Exception as exc:  # noqa: BLE001 - 健康检查必须吞掉所有探测异常
        logger.warning("health db probe failed: %s", type(exc).__name__)
    return {"ok": True, "db": db_status}
