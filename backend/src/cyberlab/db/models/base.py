"""SQLAlchemy declarative base（25 张表共用）。"""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """平台 ORM 元数据基类；Alembic 通过 Base.metadata 读取模型。"""
