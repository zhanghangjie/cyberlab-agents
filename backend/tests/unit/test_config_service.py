"""ConfigService 单元测试（W1-T04a/T04c；R-024/R-025/R-026；不连接数据库）。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import pytest

from cyberlab.common.config import (
    CONFIG_SPEC, ConfigError, ConfigKeyError, ConfigService, ConfigTypeError,
    _config_value_matches,
)
from cyberlab.main_api import create_app

SEED_PATH = (
    Path(__file__).resolve().parents[2]
    / "alembic" / "versions" / "0002_seed_system_config.py"
)


def _seeds() -> dict[str, Any]:
    """从 0002 种子迁移读取 41 键与 JSON 值（不读 docs 自证，governance §1.3.4）。"""
    module_spec = importlib.util.spec_from_file_location("seed_0002", SEED_PATH)
    assert module_spec is not None and module_spec.loader is not None
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return {key: json.loads(payload) for key, payload in module._SYSTEM_CONFIG_SEEDS}


class FakeConnection:
    """asyncpg 连接替身：返回固定配置行并记录 close。"""

    def __init__(self, rows: list[tuple[str, Any]]) -> None:
        self.rows = rows
        self.closed = False

    async def fetch(self, _query: str) -> list[tuple[str, Any]]:
        return list(self.rows)

    async def add_listener(self, _channel, _callback) -> None:
        pass

    async def fetchval(self, _query: str) -> int:
        return 0

    async def close(self) -> None:
        self.closed = True


def _service(conn: FakeConnection) -> ConfigService:
    async def factory() -> FakeConnection:
        return conn

    return ConfigService(connection_factory=factory)


async def test_load_41_keys() -> None:
    seeds = _seeds()
    service = _service(FakeConnection(list(seeds.items())))
    await service.start()
    try:
        assert len(CONFIG_SPEC) == 41
        assert set(service.snapshot()) == set(seeds)
    finally:
        await service.stop()


async def test_missing_key_fail_fast() -> None:
    rows = [(key, value) for key, value in _seeds().items() if key != "elo.k_factor"]
    conn = FakeConnection(rows)
    with pytest.raises(ConfigError, match="elo.k_factor"):
        await _service(conn).start()
    assert conn.closed


@pytest.mark.parametrize("invalid", ["28800", 1.0, 1.5, True])
async def test_type_mismatch_fail_fast(invalid) -> None:
    seeds = _seeds()
    seeds["auth.jwt_expires_seconds"] = invalid
    conn = FakeConnection(list(seeds.items()))
    with pytest.raises(ConfigError) as exc_info:
        await _service(conn).start()
    message = str(exc_info.value)
    assert "auth.jwt_expires_seconds" in message and "int" in message
    assert "28800" not in message  # 错误信息不含配置值
    assert conn.closed


async def test_reload_invalid_keeps_last_good(caplog, monkeypatch) -> None:
    monkeypatch.setattr("cyberlab.common.config._LOG.disabled", False)
    conn = FakeConnection([*_seeds().items(), ("demo.extra", "secret-value")])
    service = _service(conn)
    await service._reload(conn, 1)
    assert "demo.extra" not in service.snapshot()
    assert "demo.extra" in caplog.text and "secret-value" not in caplog.text
    conn.rows = [(key, value) for key, value in conn.rows if key != "elo.k_factor"]
    with pytest.raises(ConfigError, match="elo.k_factor"):
        await service._reload(conn, 2)
    assert service._cursor == 1 and service.get_int("elo.k_factor") == 32


def test_41_keys_match_phase2_table() -> None:
    seeds = _seeds()
    assert set(CONFIG_SPEC) == set(seeds)
    assert all(_config_value_matches(v, CONFIG_SPEC[k]) for k, v in seeds.items())


async def test_getters_and_snapshot() -> None:
    seeds = _seeds()
    service = _service(FakeConnection(list(seeds.items())))
    await service.start()
    try:
        # 演示键仅覆盖 bool/str getter 分支；启动路径已禁止 CONFIG_SPEC 外的键。
        service._snapshot.update({"demo.flag": True, "demo.name": "x"})
        assert service.get_int("auth.jwt_expires_seconds") == 28800
        assert service.get_float("elo.k_factor") == 32.0
        assert service.get_bool("demo.flag") is True
        assert service.get_str("demo.name") == "x"
        tiers = service.get_json("llm.tier_map")
        tiers["strong"] = "changed"
        assert service.get_json("llm.tier_map")["strong"] == "pro"
        with pytest.raises(TypeError):
            service.snapshot()["demo.name"] = "y"  # type: ignore[index]
        with pytest.raises(ConfigKeyError):
            service.get_str("missing.key")
        with pytest.raises(ConfigTypeError):
            service.get_int("elo.hint_multiplier")
        with pytest.raises(ConfigTypeError):
            service.get_int("demo.flag")
        with pytest.raises(ConfigTypeError):
            service.get_float("demo.flag")
    finally:
        await service.stop()


async def test_unknown_key_fail_fast() -> None:
    rows = [*_seeds().items(), ("demo.extra", "secret-value")]
    conn = FakeConnection(rows)
    with pytest.raises(ConfigError) as exc_info:
        await _service(conn).start()
    message = str(exc_info.value)
    assert "demo.extra" in message
    assert "secret-value" not in message  # 错误信息仅含键名，不含配置值
    assert conn.closed


class FailingFetchConnection(FakeConnection):
    """fetch 失败连接替身：验证 start 在部分失败时仍关闭连接。"""

    async def fetch(self, _query: str) -> list[tuple[str, Any]]:
        raise RuntimeError("fetch failed")


async def test_start_fetch_failure_closes_connection() -> None:
    conn = FailingFetchConnection([])
    with pytest.raises(RuntimeError, match="fetch failed"):
        await _service(conn).start()
    assert conn.closed


@pytest.mark.parametrize("close_error", [None, RuntimeError("close failed")])
async def test_connect_codec_failure_closes_connection(
    monkeypatch: pytest.MonkeyPatch, close_error: Exception | None,
) -> None:
    codec_error = asyncpg.InterfaceError("codec setup failed")
    conn = AsyncMock(spec=asyncpg.Connection)
    conn.set_type_codec.side_effect = codec_error
    conn.close.side_effect = close_error
    monkeypatch.setattr(asyncpg, "connect", AsyncMock(return_value=conn))

    with pytest.raises(asyncpg.InterfaceError) as exc_info:
        await ConfigService().start()

    conn.close.assert_awaited_once_with()
    conn.fetch.assert_not_awaited()
    assert exc_info.value is codec_error


class FakeConfigService:
    """lifespan 注入替身：记录 start/stop，可配置启动失败。"""

    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        if self.failure is not None:
            raise self.failure
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


async def test_lifespan_injection() -> None:
    fake = FakeConfigService()
    app = create_app(lambda: fake)
    async with app.router.lifespan_context(app):
        assert fake.started is True
        assert app.state.config_service is fake
    assert fake.stopped is True


@pytest.mark.parametrize("failure", [ConfigError("drift"), RuntimeError("boom")])
async def test_lifespan_start_failure(failure: Exception) -> None:
    fake = FakeConfigService(failure)
    app = create_app(lambda: fake)
    with pytest.raises(type(failure), match=str(failure)):
        async with app.router.lifespan_context(app):
            pytest.fail("启动失败时不得进入运行段")
    assert fake.started is False
    assert fake.stopped is False
    assert not hasattr(app.state, "config_service")
