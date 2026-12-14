"""Configuration rows and immutable revisions in one PostgreSQL statement snapshot."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime

from typing import Protocol, runtime_checkable

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.config.codec import decode, encode
from cyberlab.common.config.seed_digests import SEED_DIGESTS
from cyberlab.common.config.validation import validate_value
from cyberlab.db.models.system_config import SystemConfig
from cyberlab.events.types import effect_scope, revision_value


@runtime_checkable
class SystemConfigRepositoryProtocol(Protocol):
    """system_config 只读仓储接口。"""

    async def get_all(self) -> list[SystemConfig]: ...
    async def get(self, config_key: str) -> SystemConfig | None: ...


class SystemConfigRepository:
    """读取 41 行种子配置；不 commit/rollback，不提供写入方法。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_all(self) -> list[SystemConfig]:
        result = await self._session.execute(
            select(SystemConfig).order_by(SystemConfig.config_key)
        )
        return list(result.scalars().all())

    async def get(self, config_key: str) -> SystemConfig | None:
        return await self._session.get(SystemConfig, config_key)


_SNAPSHOT = text("""
    SELECT c.config_key, c.config_json::text AS val, c.updated_by, c.updated_at,
           e.event_type, e.actor_id, e.visibility, e.session_id, e.created_at, e.payload_json::text AS payload
    FROM system_config c LEFT JOIN events e ON e.aggregate_type='system_config'
      AND e.aggregate_id=c.config_key AND e.event_type IN ('system.config_revision','system.config_updated')
    WHERE c.config_key = ANY(:keys) ORDER BY c.config_key COLLATE "C", e.seq
""")


class ConfigConflict(Exception):
    """Untrusted, missing or inconsistent configuration."""


@dataclass
class Entry:
    value: object
    updated_by: str | None
    updated_at: datetime
    history: list = field(default_factory=list)

    @property
    def version(self):
        return len(self.history) + 1


def _require(ok):
    if not ok:
        raise ConfigConflict()


def _read(key, rows):
    first = rows[0]
    item = Entry(decode(first.val), first.updated_by, first.updated_at)
    validate_value(key, item.value, history=True)
    if first.event_type is None:
        _require(item.updated_by is None)
    else:
        _require(len(rows) % 2 == 0)
        for rev, audit in zip(rows[::2], rows[1::2]):
            _require(rev.event_type == "system.config_revision" and audit.event_type == "system.config_updated")
            _require(rev.actor_id and rev.actor_id == audit.actor_id and rev.created_at == audit.created_at)
            _require(all(e.session_id is None and e.visibility == "admin" for e in (rev, audit)))
            data = decode(rev.payload)
            _require(isinstance(data, dict) and data.get("version") == item.version)
            _require(decode(audit.payload) == dict(config_key=key, effect_scope=effect_scope(key), updated_by=rev.actor_id))
            item.history.append(revision_value(key, data))
        _require(item.updated_by == rows[-1].actor_id and item.updated_at == rows[-1].created_at)
    initial = item.history[0] if item.history else item.value
    _require(hashlib.sha256(encode(initial).encode()).hexdigest() == SEED_DIGESTS[key])
    return item


async def lock_keys(db: AsyncSession, keys: set[str]) -> None:
    await db.execute(text('SELECT config_key FROM system_config WHERE config_key = ANY(:keys) '
                          'ORDER BY config_key COLLATE "C" FOR UPDATE'), {"keys": sorted(keys)})


async def snapshot(db: AsyncSession, keys: set[str]) -> dict[str, Entry]:
    grouped = {}
    for row in await db.execute(_SNAPSHOT, {"keys": sorted(keys)}):
        grouped.setdefault(row.config_key, []).append(row)
    _require(grouped.keys() == keys)
    try:
        return {key: _read(key, rows) for key, rows in grouped.items()}
    except (ValueError, TypeError, KeyError, RecursionError):
        raise ConfigConflict() from None


async def update(db: AsyncSession, key: str, value, actor_id: str) -> datetime:
    return await db.scalar(text("""
        UPDATE system_config SET config_json=CAST(:val AS jsonb), updated_by=:actor,
            updated_at=statement_timestamp() WHERE config_key=:key RETURNING updated_at
    """), {"key": key, "val": encode(value), "actor": actor_id})
