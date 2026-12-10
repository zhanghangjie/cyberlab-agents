"""ConfigService：41 键 system_config 类型化只读快照（W1-T04a/T04c；R-024~R-026）。

启动时整表校验；变更事件触发全量热加载。effect_scope 由消费方解释（phase2 §5.13）。
"""
from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import logging
from collections.abc import Awaitable, Callable, Iterable, Mapping
from types import MappingProxyType
from typing import Any

import asyncpg

from cyberlab.db.session import DATABASE_URL

_LOG = logging.getLogger(__name__)
_POLL_SECONDS = 1

# 键 → 期望类型；严格按 0002 种子字面量推导（R-024 ⑤），值不变。
CONFIG_SPEC: Mapping[str, type] = MappingProxyType({
    "evaluation.web_weights": dict, "evaluation.log_weights": dict, "evaluation.engagement": dict,
    "evaluation.process_penalty": dict, "evaluation.log_match": dict,
    "evaluation.min_available_components": int, "elo.k_factor": int,
    "elo.hint_multiplier": float, "elo.initial": float, "elo.level_thresholds": list,
    "scenario.default_difficulty_elo": int, "session.max_active_per_student": int,
    "sandbox.start_timeout_seconds": int, "sandbox.lease_ttl_seconds": int,
    "sandbox.lease_max_seconds": int, "sandbox.heartbeat_grace_seconds": int,
    "sandbox.reconcile_interval_seconds": int, "sandbox.default_limits": dict,
    "quota.max_range_per_student": int, "quota.max_code_exec_per_student": int,
    "quota.max_host_sandboxes": int, "llm.token_budget_per_session": int,
    "llm.soft_threshold_ratio": float, "llm.circuit_breaker": dict, "llm.tier_map": dict,
    "auth.jwt_expires_seconds": int, "auth.password_min_length": int,
    "tutor.hint_cooldown_seconds": int, "tutor.hint_max_level": int,
    "tutor.recent_messages": int, "terminal.ticket_ttl_seconds": int,
    "range.cookie_ttl_seconds": int, "range.body_limit_bytes": int,
    "range.upstream_timeout_seconds": int, "grading.deadline_days": int,
    "csv.import_max_rows": int, "rate_limit.window_seconds": int,
    "rate_limit.login_per_minute": int, "rate_limit.flag_per_minute": int,
    "rate_limit.tutor_per_minute": int, "rate_limit.code_per_minute": int,
})


class ConfigError(Exception):
    """配置加载/校验失败；消息只含键名与期望类型，不含配置值。"""


class ConfigKeyError(ConfigError):
    """未知配置键（内部异常，不加入 ApiError 码表）。"""


class ConfigTypeError(ConfigError):
    """类型不符（内部异常，不加入 ApiError 码表）。"""


def _config_value_matches(value: Any, expected: type) -> bool:
    """bool 不满足 int/float；float 接受 int（与 get_float 语义一致）。"""
    if expected is bool:
        return isinstance(value, bool)
    if expected is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, expected)


def _validate(rows: Iterable[tuple[str, Any]], *, startup: bool) -> dict[str, Any]:
    values = {key: copy.deepcopy(value) for key, value in rows}
    missing = [key for key in CONFIG_SPEC if key not in values]
    unknown = [key for key in values if key not in CONFIG_SPEC]
    if unknown and not startup:
        _LOG.warning("忽略额外配置键: %s", ", ".join(unknown))
        values = {key: value for key, value in values.items() if key in CONFIG_SPEC}
        unknown = []
    invalid = [
        f"{key} 期望 {CONFIG_SPEC[key].__name__}" if startup else key
        for key, value in values.items()
        if key in CONFIG_SPEC and not _config_value_matches(value, CONFIG_SPEC[key])
    ]
    if not missing and not unknown and not invalid:
        return values
    problems = []
    if missing:
        problems.append("缺失键: " + ", ".join(missing))
    if unknown:
        problems.append("未知键: " + ", ".join(unknown))
    if invalid:
        problems.append("类型不符: " + ", ".join(invalid))
    raise ConfigError("; ".join(problems))


def _asyncpg_dsn(dsn: str) -> str:
    """SQLAlchemy async DSN → asyncpg DSN（含口令，禁止写日志）。"""
    prefix = "postgresql+asyncpg://"
    return "postgresql://" + dsn[len(prefix):] if dsn.startswith(prefix) else dsn


class ConfigService:
    """全量加载并热更新 41 键快照；getter 同步读取内存。"""

    def __init__(
        self, dsn: str | None = None, *,
        connection_factory: Callable[[], Awaitable[Any]] | None = None,
    ) -> None:
        self._dsn = dsn or DATABASE_URL
        self._connection_factory = connection_factory or self._connect
        self._snapshot: dict[str, Any] = {}
        self._cursor = 0
        self._connection: Any = None
        self._task: asyncio.Task[None] | None = None
        self._lifecycle = asyncio.Lock()

    async def _connect(self) -> Any:
        conn = await asyncpg.connect(_asyncpg_dsn(self._dsn))
        try:
            await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
        except BaseException:
            # 编解码器初始化失败或被取消时，连接仍由此处清理。
            with contextlib.suppress(Exception):
                await conn.close()
            raise
        return conn

    async def start(self) -> None:
        """校验首份快照，再以独立监听连接开始热加载。"""
        async with self._lifecycle:
            if self._task is None:
                wake = asyncio.Event()
                self._connection = await self._listen(wake, startup=True)
                self._task = asyncio.create_task(self._watch(wake, self._connection))

    async def _listen(self, wake: asyncio.Event, *, startup: bool = False) -> Any:
        conn = await self._connection_factory()
        try:
            await conn.add_listener("cyberlab_events", lambda *_: wake.set())
            if startup:
                await self._reload(conn, startup=True)
        except BaseException:
            with contextlib.suppress(Exception):
                await conn.close()
            raise
        return conn

    async def _reload(self, conn: Any, seq: int | None = None, *, startup: bool = False) -> None:
        if seq is None:
            # Read configuration in a fresh statement after the committed watermark.
            seq = await conn.fetchval("SELECT COALESCE(MAX(seq), 0) FROM events")
        rows = await conn.fetch("SELECT config_key, config_json FROM system_config")
        self._snapshot = _validate(((row[0], row[1]) for row in rows), startup=startup)
        self._cursor = seq

    async def _watch(self, wake: asyncio.Event, conn: Any) -> None:
        needs_full_reload = False
        delay = 1
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(wake.wait(), _POLL_SECONDS)
            wake.clear()
            try:
                if conn.is_closed():
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 30)
                    conn = self._connection = await self._listen(wake)
                    needs_full_reload = True
                    delay = 1
                seq = None
                if not needs_full_reload:
                    seq = await conn.fetchval(
                        "SELECT MAX(seq) FROM events WHERE seq > $1 AND event_type = $2",
                        self._cursor, "system.config_updated",
                    )
                if needs_full_reload or seq is not None:
                    await self._reload(conn, seq)
                    needs_full_reload = False
            except ConfigError as exc:
                _LOG.warning("配置重载失败: %s", exc)
            except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError, ValueError, RecursionError):
                _LOG.warning("配置监听或数据库读取失败，将重试")

    async def stop(self) -> None:
        async with self._lifecycle:
            if self._task is not None:
                self._task.cancel()
                try:
                    with contextlib.suppress(asyncio.CancelledError):
                        await self._task
                finally:
                    with contextlib.suppress(Exception):
                        await self._connection.close()
                    self._task = self._connection = None

    def get_int(self, key: str) -> int:
        return self._typed(key, int)

    def get_float(self, key: str) -> float:
        return float(self._typed(key, float))

    def get_bool(self, key: str) -> bool:
        return self._typed(key, bool)

    def get_str(self, key: str) -> str:
        return self._typed(key, str)

    def get_json(self, key: str) -> Any:
        """返回深拷贝；调用方修改不影响内部快照。"""
        return copy.deepcopy(self._lookup(key))

    def snapshot(self) -> Mapping[str, Any]:
        """只读不可变副本；整份替换，读方不会看到半成品。"""
        return MappingProxyType(copy.deepcopy(self._snapshot))

    def _lookup(self, key: str) -> Any:
        try:
            return self._snapshot[key]
        except KeyError:
            raise ConfigKeyError(f"未知配置键: {key}") from None

    def _typed(self, key: str, expected: type) -> Any:
        value = self._lookup(key)
        if not _config_value_matches(value, expected):
            raise ConfigTypeError(
                f"配置键 {key} 类型不符：期望 {expected.__name__}，实际 {type(value).__name__}"
            )
        return value
