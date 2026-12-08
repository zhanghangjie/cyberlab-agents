"""ConfigService 单元测试（W1-T04a/R-025；不连接数据库）。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

from cyberlab.common.config import (
    CONFIG_SPEC, ConfigError, ConfigKeyError, ConfigService, ConfigTypeError,
    config_value_matches,
)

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


async def test_type_mismatch_fail_fast() -> None:
    seeds = _seeds()
    seeds["auth.jwt_expires_seconds"] = "28800"
    conn = FakeConnection(list(seeds.items()))
    with pytest.raises(ConfigError) as exc_info:
        await _service(conn).start()
    message = str(exc_info.value)
    assert "auth.jwt_expires_seconds" in message and "int" in message
    assert "28800" not in message  # 错误信息不含配置值
    assert conn.closed


def test_41_keys_match_phase2_table() -> None:
    seeds = _seeds()
    assert set(CONFIG_SPEC) == set(seeds)
    assert all(config_value_matches(v, CONFIG_SPEC[k]) for k, v in seeds.items())


async def test_getters_and_snapshot() -> None:
    seeds = _seeds()
    rows = [*seeds.items(), ("demo.flag", True), ("demo.name", "x")]
    service = _service(FakeConnection(rows))
    await service.start()
    try:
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
