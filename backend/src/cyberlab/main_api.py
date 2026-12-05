"""CyberLab API 极简入口（本批仅提供 /healthz；模块名按 phase2 §1.5 契约）。

本模块不连接数据库即可启动；/healthz 每次以 SELECT 1 探测 DB 状态。
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from cyberlab.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """应用生命周期：退出时释放连接池，避免进程关闭后连接残留。"""
    yield
    await engine.dispose()


app = FastAPI(title="CyberLab API", version="0.1.0", lifespan=lifespan)


async def _probe_db() -> None:
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


@app.get("/healthz")
async def healthz() -> dict[str, object]:
    """存活探针（phase2 §1.2 统一命名）：进程存活即 ok=true；db 字段独立反映数据库可达性。"""
    db_status = "down"
    try:
        await asyncio.wait_for(_probe_db(), timeout=2.0)
        db_status = "up"
    except Exception as exc:  # noqa: BLE001 - 健康检查必须吞掉所有探测异常
        logger.warning("health db probe failed: %s", type(exc).__name__)
    return {"ok": True, "db": db_status}
