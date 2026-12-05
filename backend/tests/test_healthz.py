"""main_api /healthz 集成测试：引擎必须绑定临时库，严禁探测配置库（Q1/R-008）。"""
from __future__ import annotations

import asyncio
import sys

import httpx


def _purge_cyberlab_modules() -> None:
    """清理全部 cyberlab 模块，确保任何已持有 engine 的模块都按临时库重新导入（R-008）。"""
    for name in [
        module for module in sys.modules
        if module == "cyberlab" or module.startswith("cyberlab.")
    ]:
        sys.modules.pop(name, None)


def test_healthz_reports_db_up_against_temp_database(  # noqa: ANN001
    migrated_database, monkeypatch
) -> None:
    """先指向临时库再 import main_api；期望 200 + {"ok": true, "db": "up"}。"""
    monkeypatch.setenv("CYBERLAB_DATABASE_URL", migrated_database.url)
    _purge_cyberlab_modules()

    try:
        from cyberlab import main_api

        async def _request() -> httpx.Response:
            try:
                transport = httpx.ASGITransport(app=main_api.app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://testserver"
                ) as client:
                    return await client.get("/healthz")
            finally:
                # 释放连接池，确保 fixture teardown 的 DROP DATABASE 不被残留连接阻塞。
                await main_api.engine.dispose()

        response = asyncio.run(_request())
    finally:
        _purge_cyberlab_modules()

    assert response.status_code == 200
    assert response.json() == {"ok": True, "db": "up"}
