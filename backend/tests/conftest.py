"""backend/tests 共享 fixture：迁移契约测试临时库隔离（phase2 §2.4.10 / R-008）。

机制（用户 2026-12-05 批准的方案 A）：
1. 从 ``CYBERLAB_DATABASE_URL`` 解析管理连接参数；
2. 管理连接以 autocommit 执行 ``CREATE DATABASE "<base>_test_<随机后缀>" TEMPLATE template0``，
   得到空库（不得以配置库为模板复制数据）；
3. 迁移与全部校验都在该临时库执行；
4. 测试结束（含失败路径）在 ``finally`` 中 ``DROP DATABASE`` 本进程创建的库；
5. 严禁对配置库执行 ``downgrade``；downgrade 验证只在临时库执行后再 DROP；
6. 含口令 DSN 不写入日志、断言消息或测试报告。
"""
from __future__ import annotations

import asyncio
import os
import secrets
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL, make_url

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(BACKEND_ROOT, "alembic.ini")

# 连接参数只在本模块内部使用；禁止在失败消息中输出 repr(URL)（可能含口令）。
ConnectKwargs = dict[str, object]


@dataclass(frozen=True)
class TempDatabase:
    """一次测试独占的临时库；测试只允许通过该对象访问。

    ``url``/``connect_kwargs`` 含口令，``repr=False`` 保证 pytest 调试输出
    （如 ``--showlocals``）与失败报告不泄漏 DSN。
    """

    name: str
    url: str = field(repr=False)
    connect_kwargs: ConnectKwargs = field(repr=False)


def _connect_kwargs(url: URL) -> ConnectKwargs:
    """SQLAlchemy URL -> asyncpg.connect 参数（保留配置库的账号/主机/端口）。"""
    return {
        "user": url.username,
        "password": url.password,
        "host": url.host or "localhost",
        "port": url.port or 5432,
        "database": url.database,
    }


def _quote_identifier(name: str) -> str:
    """双引号标识符；CREATE/DROP DATABASE 不能使用绑定参数。"""
    return '"' + name.replace('"', '""') + '"'


def _unique_temp_name(base: str) -> str:
    """``<base>_test_<12位随机hex>``，截断到 PostgreSQL 标识符上限 63 字节。"""
    suffix = f"_test_{secrets.token_hex(6)}"
    if len(base) + len(suffix) <= 63:
        return f"{base}{suffix}"
    return f"{base[: 63 - len(suffix)]}{suffix}"


async def _create_database(kwargs: ConnectKwargs, name: str) -> None:
    """autocommit 连接执行 CREATE DATABASE（不得在事务块内执行）。"""
    connection = await asyncpg.connect(**kwargs)
    try:
        await connection.execute(
            f"CREATE DATABASE {_quote_identifier(name)} TEMPLATE template0"
        )
    finally:
        await connection.close()


async def _drop_database(kwargs: ConnectKwargs, name: str) -> None:
    """autocommit 连接执行 DROP DATABASE；FORCE 清理残留连接（PostgreSQL 16）。"""
    connection = await asyncpg.connect(**kwargs)
    try:
        await connection.execute(
            f"DROP DATABASE IF EXISTS {_quote_identifier(name)} WITH (FORCE)"
        )
    finally:
        await connection.close()


def _configured_database_name() -> str | None:
    """当前 CYBERLAB_DATABASE_URL 指向的配置库名；缺失时返回 None。"""
    raw = os.environ.get("CYBERLAB_DATABASE_URL", "").strip()
    if not raw:
        return None
    return make_url(raw).database


def run_alembic(db_url: str, action: str, revision: str) -> None:
    """在指定库执行 alembic 动作（upgrade/downgrade/stamp）。

    仅通过 ``CYBERLAB_DATABASE_URL`` 临时注入目标 DSN；调用方必须传入临时库 URL。
    ``downgrade`` 额外执行 R-008 运行时护栏：目标库名必须与配置库名不同。
    """
    if action == "downgrade":
        target_name = make_url(db_url).database
        configured_name = _configured_database_name()
        if not target_name or not configured_name or target_name == configured_name:
            raise RuntimeError(
                "拒绝 downgrade：目标库必须是非配置库的临时库（phase2 §2.4.10）"
            )

    config = Config(ALEMBIC_INI)
    config.set_main_option("sqlalchemy.url", db_url)
    previous = os.environ.get("CYBERLAB_DATABASE_URL")
    os.environ["CYBERLAB_DATABASE_URL"] = db_url
    try:
        getattr(command, action)(config, revision)
    finally:
        if previous is None:
            os.environ.pop("CYBERLAB_DATABASE_URL", None)
        else:
            os.environ["CYBERLAB_DATABASE_URL"] = previous


@pytest.fixture(scope="session")
def configured_database_url() -> str:
    """测试配置库 DSN；缺失或不可解析时明确失败（不得跳过变绿）。"""
    raw = os.environ.get("CYBERLAB_DATABASE_URL", "").strip()
    if not raw:
        pytest.fail(
            "CYBERLAB_DATABASE_URL 未设置：契约迁移测试需要可创建临时库的 PostgreSQL DSN"
            "（phase2 §2.4.10；CI backend-tests 注入 postgres:16 服务）",
            pytrace=False,
        )
    try:
        url = make_url(raw)
    except Exception as exc:  # noqa: BLE001 - 只输出异常类型，避免回显含口令 DSN
        pytest.fail(
            f"CYBERLAB_DATABASE_URL 无法解析：{type(exc).__name__}", pytrace=False
        )
    if not url.drivername.startswith("postgresql") or not url.database:
        pytest.fail(
            "CYBERLAB_DATABASE_URL 必须是含数据库名的 PostgreSQL DSN", pytrace=False
        )
    return raw


@pytest.fixture()
def migrated_database(configured_database_url: str) -> Iterator[TempDatabase]:
    """创建唯一临时库并在其中 ``alembic upgrade head``；结束后 DROP。"""
    admin_url = make_url(configured_database_url)
    assert admin_url.database is not None  # configured_database_url 已校验
    config_name = admin_url.database
    temp_name = _unique_temp_name(config_name)
    assert temp_name != config_name, "临时库名不得等于配置库名"

    admin_kwargs = _connect_kwargs(admin_url)
    temp_url = admin_url.set(database=temp_name).render_as_string(hide_password=False)
    temp_kwargs = _connect_kwargs(make_url(temp_url))

    created = False
    try:
        asyncio.run(_create_database(admin_kwargs, temp_name))
        created = True
        run_alembic(temp_url, "upgrade", "head")
        yield TempDatabase(name=temp_name, url=temp_url, connect_kwargs=temp_kwargs)
    finally:
        if created:
            asyncio.run(_drop_database(admin_kwargs, temp_name))


@pytest.fixture()
def alembic_runner() -> Callable[[str, str, str], None]:
    """返回 ``run_alembic(db_url, action, revision)``，供重放/回滚用例调用。"""
    return run_alembic


@pytest.fixture()
def query(migrated_database: TempDatabase) -> Callable[..., list[asyncpg.Record]]:
    """对临时库执行只读查询；每次调用独立连接，避免残留连接阻塞 DROP。"""

    def _run(sql: str, *args: object) -> list[asyncpg.Record]:
        async def _inner() -> list[asyncpg.Record]:
            connection = await asyncpg.connect(**migrated_database.connect_kwargs)
            try:
                return await connection.fetch(sql, *args)
            finally:
                await connection.close()

        return asyncio.run(_inner())

    return _run
