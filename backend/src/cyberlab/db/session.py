"""异步数据库引擎与会话工厂（SQLAlchemy 2.0 + asyncpg）。

连接串读取环境变量 ``CYBERLAB_DATABASE_URL``；未设置时使用本地开发默认值。
生产环境由 Docker secrets 注入（禁止在代码/镜像中固化口令）。
"""
from __future__ import annotations

import os
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# 本地开发默认值：无口令，按需通过 CYBERLAB_DATABASE_URL 覆盖。
DEFAULT_DATABASE_URL = "postgresql+asyncpg://cyberlab_api@localhost:5432/cyberlab"

DATABASE_URL = os.environ.get("CYBERLAB_DATABASE_URL", DEFAULT_DATABASE_URL)

engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)

SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：每请求一个 AsyncSession，退出时自动关闭。"""
    async with SessionFactory() as session:
        yield session
