"""system_config 只读仓储（phase2 §2.2 表 24；W1-T05）。

调用方负责 commit/rollback；请求级会话归 T01。本模块不提供 update/emit
（ConfigService 更新归 W2），也不解释配置值语义。
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.system_config import SystemConfig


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
