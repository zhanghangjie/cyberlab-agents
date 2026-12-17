"""CyberLab API 入口（/healthz、/api/v1/auth 路由与 lifespan 启动校验；模块名按 phase2 §1.5 契约）。

导入本模块不连接数据库；但应用启动（lifespan）要求 DB 可达且 41 键
system_config 校验通过，否则启动失败。/healthz 每次以 SELECT 1 探测 DB 状态。
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from cyberlab.api.middleware.errors import install_error_handlers
from cyberlab.api.v1.admin_quotas import router as admin_quotas_router
from cyberlab.api.v1.admin_sandboxes import router as admin_sandboxes_router
from cyberlab.api.v1.admin_system_config import router as admin_config_router
from cyberlab.api.v1.admin_users import router as admin_users_router
from cyberlab.api.v1.admin_weights import router as admin_weights_router
from cyberlab.api.v1.assignments import router as assignments_router
from cyberlab.api.v1.auth import router, validate_jwt_key
from cyberlab.api.v1.classes import router as classes_router
from cyberlab.api.v1.evaluations import review_router
from cyberlab.api.v1.evaluations import router as evaluations_router
from cyberlab.api.v1.events import router as events_router
from cyberlab.api.v1.reports import router as reports_router
from cyberlab.api.v1.sandboxes import router as sandboxes_router
from cyberlab.api.v1.scenarios import router as scenarios_router
from cyberlab.api.v1.sessions import router as sessions_router
from cyberlab.common.config import ConfigService
from cyberlab.db.session import engine
from cyberlab.ops_logging import install_exception_log_redaction

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    validate_jwt_key()
    factory = getattr(app.state, "config_service_factory", ConfigService)
    config_service = factory()
    await config_service.start()
    app.state.config_service = config_service
    try:
        yield
    finally:
        await config_service.stop()
        await engine.dispose()


def create_app(config_service_factory: Callable[[], ConfigService] = ConfigService) -> FastAPI:
    application = FastAPI(title="CyberLab API", version="0.1.0", lifespan=lifespan, debug=False)
    application.state.config_service_factory = config_service_factory
    install_error_handlers(application)
    application.include_router(admin_quotas_router, prefix="/api/v1")
    application.include_router(admin_sandboxes_router, prefix="/api/v1")
    application.include_router(admin_config_router, prefix="/api/v1")
    application.include_router(admin_users_router, prefix="/api/v1")
    application.include_router(admin_weights_router, prefix="/api/v1")
    application.include_router(assignments_router, prefix="/api/v1")
    application.include_router(router, prefix="/api/v1")
    application.include_router(classes_router, prefix="/api/v1")
    application.include_router(evaluations_router, prefix="/api/v1")
    application.include_router(review_router, prefix="/api/v1")
    application.include_router(events_router, prefix="/api/v1")
    application.include_router(reports_router, prefix="/api/v1")
    application.include_router(sandboxes_router, prefix="/api/v1")
    application.include_router(scenarios_router, prefix="/api/v1")
    application.include_router(sessions_router, prefix="/api/v1")
    return application


install_exception_log_redaction()
app = create_app()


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
