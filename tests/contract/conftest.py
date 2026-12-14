"""tests/contract 自包含 PG 夹具（R-019；不 import backend/tests/conftest.py）。

护栏（无覆盖开关）：库名以 _test 结尾、host 仅回环/CI 服务名、集群无其他库；随机口令不恢复；
临时库 owner=migrate；migrate 真实 DSN 跑 Alembic 至 0003 及新增的 0004；业务角色真实 DSN；结束 DROP；
不 DROP 预存角色；错误消息不含口令。
"""
from __future__ import annotations

import asyncio
import os
import secrets
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import URL, make_url

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = REPO_ROOT / "backend" / "alembic.ini"
SERVICE_ROLES = ("cyberlab_migrate", "cyberlab_api", "cyberlab_worker",
                 "cyberlab_llm_gateway", "cyberlab_sandbox_manager")
BUSINESS_ROLES = SERVICE_ROLES[1:]
ALLOWED_TEST_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})
ALLOWED_CLUSTER_DATABASES = frozenset({"template0", "template1", "postgres"})
ROLE_ATTRS = {"rolcanlogin": True, "rolsuper": False, "rolcreatedb": False,
              "rolcreaterole": False, "rolreplication": False, "rolbypassrls": False}
ConnectKwargs = dict[str, object]


@dataclass(frozen=True)
class ContractDatabase:
    revision: str
    role_kwargs: Mapping[str, ConnectKwargs] = field(repr=False)
    admin_kwargs: ConnectKwargs = field(repr=False)


def _kwargs(url: URL) -> ConnectKwargs:
    return {"user": url.username, "password": url.password, "host": url.host or "localhost",
            "port": url.port or 5432, "database": url.database}


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _lit(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _url_for(base: URL, role: str, password: str, database: str) -> str:
    return base.set(username=role, password=password, database=database).render_as_string(hide_password=False)


def _assert_allowed_host(host: str) -> None:
    normalized = (host or "").strip().lower()
    if normalized not in ALLOWED_TEST_HOSTS:
        raise RuntimeError(f"拒绝测试：主机 {normalized!r} 不在允许列表 {sorted(ALLOWED_TEST_HOSTS)}；必须指向隔离测试集群")


def assert_safe_test_cluster(host: str, database: str, databases: Iterable[str]) -> None:
    """纯函数护栏：非隔离测试集群抛 RuntimeError（消息只含主机/库名）。"""
    _assert_allowed_host(host)
    if not database.endswith("_test"):
        raise RuntimeError(f"拒绝测试：实际库名 {database!r} 不以 '_test' 结尾；"
                           "CYBERLAB_DATABASE_URL 必须指向专用测试库")
    unexpected = sorted(set(databases) - ALLOWED_CLUSTER_DATABASES - {database})
    if unexpected:
        raise RuntimeError(f"拒绝测试：集群 {host!r} 存在其他数据库 {unexpected}；"
                           f"仅允许 {sorted(ALLOWED_CLUSTER_DATABASES)} 与 {database!r}")


async def _probe(kwargs: ConnectKwargs) -> tuple[str, list[str]]:
    connection = await asyncpg.connect(**kwargs)
    try:
        database = await connection.fetchval("SELECT current_database()")
        rows = await connection.fetch("SELECT datname FROM pg_database")
    finally:
        await connection.close()
    return str(database), [str(row["datname"]) for row in rows]


async def _run_sql(kwargs: ConnectKwargs, sql: str) -> str:
    connection = await asyncpg.connect(**kwargs)
    try:
        return await connection.execute(sql)
    finally:
        await connection.close()


async def _ensure_roles(admin_kwargs: ConnectKwargs) -> dict[str, str]:
    """创建/校验 5 个服务角色（属性同 init.sql）并发放本次会话随机口令。"""
    passwords = {role: secrets.token_urlsafe(24) for role in SERVICE_ROLES}
    connection = await asyncpg.connect(**admin_kwargs)
    try:
        rows = await connection.fetch(
            "SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
            "rolbypassrls, rolreplication FROM pg_roles WHERE rolname = ANY($1::text[])",
            list(SERVICE_ROLES))
        existing = {row["rolname"]: row for row in rows}
        for role in SERVICE_ROLES:
            password = _lit(passwords[role])
            if role in existing:
                actual = {name: existing[role][name] for name in ROLE_ATTRS}
                if actual != ROLE_ATTRS:
                    raise RuntimeError(f"预存角色 {role} 属性不符（期望 {ROLE_ATTRS}，"
                                       f"实际 {actual}）；拒绝覆盖")
                await connection.execute(f"ALTER ROLE {_q(role)} PASSWORD {password}")
            else:
                await connection.execute(
                    f"CREATE ROLE {_q(role)} LOGIN NOSUPERUSER NOCREATEDB "
                    f"NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {password}")
    finally:
        await connection.close()
    return passwords


def _temp_name(base: str) -> str:
    stem = base[:-5] if base.endswith("_test") else base
    suffix = f"_contract_{secrets.token_hex(4)}_test"
    return f"{stem[: 63 - len(suffix)]}{suffix}"


def _alembic_upgrade(db_url: str, target: str) -> None:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", db_url)
    previous = os.environ.get("CYBERLAB_DATABASE_URL")
    os.environ["CYBERLAB_DATABASE_URL"] = db_url
    try:
        command.upgrade(config, target)
    finally:
        if previous is None:
            os.environ.pop("CYBERLAB_DATABASE_URL", None)
        else:
            os.environ["CYBERLAB_DATABASE_URL"] = previous


def _matrix_revisions() -> tuple[str, ...]:
    scripts = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))
    head = scripts.get_current_head()
    chain = tuple(reversed(list(scripts.walk_revisions())))
    revisions = tuple(item.revision for item in chain)
    expected = ("0001", "0002", "0003", "0004")
    if head == "0005":
        expected += ("0005",)
    if revisions != expected or any(
        item.down_revision != previous for item, previous in zip(chain, (None,) + expected)
    ):
        raise RuntimeError("未登记的权限矩阵迁移版本")
    return revisions[2:]


@pytest.fixture(scope="session", params=_matrix_revisions())
def contract_database(request: pytest.FixtureRequest) -> Iterator[ContractDatabase]:
    """护栏 → 角色 → 建库（owner=migrate）→ Alembic 指定版本 → 结束 DROP。"""
    raw = os.environ.get("CYBERLAB_DATABASE_URL", "").strip()
    if not raw:
        pytest.fail("CYBERLAB_DATABASE_URL 未设置：tests/contract DB 测试需要隔离 PG16 "
                    "管理 DSN（CI 需 contract-db-tests job）", pytrace=False)
    try:
        url = make_url(raw)
    except Exception as exc:  # noqa: BLE001 - 只输出异常类型
        pytest.fail(f"CYBERLAB_DATABASE_URL 无法解析：{type(exc).__name__}", pytrace=False)
    if not url.drivername.startswith("postgresql") or not url.database:
        pytest.fail("CYBERLAB_DATABASE_URL 必须是含库名的 PostgreSQL DSN", pytrace=False)
    host, admin = url.host or "localhost", _kwargs(url)
    try:
        _assert_allowed_host(host)  # 非白名单主机不发起连接
        database, databases = asyncio.run(_probe(admin))
        assert_safe_test_cluster(host, database, databases)
    except RuntimeError as exc:
        pytest.fail(str(exc), pytrace=False)
    try:
        passwords = asyncio.run(_ensure_roles(admin))
    except RuntimeError as exc:
        pytest.fail(str(exc), pytrace=False)
    except Exception as exc:  # noqa: BLE001 - 只输出异常类型
        pytest.fail(f"服务角色初始化失败：{type(exc).__name__}", pytrace=False)
    name = _temp_name(database)
    temp_admin: ConnectKwargs = {**admin, "database": name}
    created = False
    try:
        asyncio.run(_run_sql(
            admin, f"CREATE DATABASE {_q(name)} OWNER cyberlab_migrate TEMPLATE template0"))
        created = True
        asyncio.run(_run_sql(temp_admin, "ALTER SCHEMA public OWNER TO cyberlab_migrate"))
        try:
            _alembic_upgrade(
                _url_for(url, "cyberlab_migrate", passwords["cyberlab_migrate"], name),
                "head" if request.param == _matrix_revisions()[-1] else request.param)
        except Exception as exc:  # noqa: BLE001 - 只输出异常类型
            pytest.fail(f"Alembic upgrade {request.param} 失败：{type(exc).__name__}", pytrace=False)
        yield ContractDatabase(
            request.param,
            {role: _kwargs(make_url(_url_for(url, role, passwords[role], name)))
             for role in BUSINESS_ROLES}, temp_admin)
    finally:
        if created:
            asyncio.run(_run_sql(
                admin, f"DROP DATABASE IF EXISTS {_q(name)} WITH (FORCE)"))
