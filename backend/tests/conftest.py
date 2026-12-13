"""backend/tests 共享 fixture：迁移契约测试临时库隔离（phase2 §2.4.10 / R-008）。

机制（用户 2026-12-05 批准的方案 A；R-014/R-017 夹具 DSN 分离）：
1. 从 ``CYBERLAB_DATABASE_URL`` 解析管理连接参数（CI 为 postgres 超管）；
2. 管理连接以 autocommit 执行 ``CREATE DATABASE "<base>_test_<随机后缀>" TEMPLATE template0``，
   得到空库（不得以配置库为模板复制数据）；
3. 管理连接按 ``docker/postgres/init.sql`` 属性创建/校验 5 个服务角色；预存角色属性
   不符时 fail-fast（不覆盖属性），并为每个角色设置本次会话随机口令以支持真实登录；
4. ``ALTER SCHEMA public OWNER TO cyberlab_migrate`` 后，以 **cyberlab_migrate 真实
   DSN** 执行 ``alembic upgrade head``（DDL 只由 migrate 角色执行）；
5. 业务角色（api/worker/llm_gateway/sandbox_manager）以真实 DSN 连接验证权限；
6. 测试结束（含失败路径）在 ``finally`` 中 ``DROP DATABASE`` 本进程创建的库；
7. 严禁对配置库执行 ``downgrade``；downgrade 验证只在临时库执行后再 DROP；
8. 含口令 DSN 不写入日志、断言消息或测试报告。

预检护栏（用户 2026-12-07 批准，T07a）：管理连接先读 ``current_database()`` 与
``pg_database``——实际库名必须以 ``_test`` 结尾、主机仅限回环地址或 CI 服务名
（``localhost``/``127.0.0.1``/``::1``/``postgres``）、集群除 ``template0``/
``template1``/``postgres`` 与配置测试库外不得存在其他数据库；任一不满足即
fail-fast，且在创建/重置角色口令之前执行。不提供任何绕过开关。

安全说明：``CYBERLAB_DATABASE_URL`` 必须指向隔离的测试集群。夹具会重置 5 个服务
角色的口令以便真实登录；预存角色属性不匹配则拒绝执行（不覆盖属性）。
"""

from __future__ import annotations

import asyncio
import os
import secrets
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL, make_url

from cyberlab.api.middleware.rate_limit import login_rate_limiter

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(BACKEND_ROOT, "alembic.ini")

# W1-T01b：lifespan 启动校验 JWT 密钥；测试统一注入 32+ 字节固定测试 key。
@pytest.fixture(autouse=True)
def _jwt_test_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CYBERLAB_JWT_KEY", "cyberlab-test-jwt-key-0123456789abcdef")


# W1-T06：限流单例跨测试共享，逐测试清空（生产为进程级单例）。
@pytest.fixture(autouse=True)
def _reset_login_rate_limiter() -> Iterator[None]:
    login_rate_limiter.reset()
    yield
    login_rate_limiter.reset()


# 连接参数只在本模块内部使用；禁止在失败消息中输出 repr(URL)（可能含口令）。
ConnectKwargs = dict[str, object]

SERVICE_ROLES = (
    "cyberlab_migrate",
    "cyberlab_api",
    "cyberlab_worker",
    "cyberlab_llm_gateway",
    "cyberlab_sandbox_manager",
)
BUSINESS_ROLES = SERVICE_ROLES[1:]

# docker/postgres/init.sql 的角色属性（唯一金样；预存不符时 fail-fast，不覆盖）。
_ROLE_ATTRS = (
    "rolcanlogin",
    "rolsuper",
    "rolcreatedb",
    "rolcreaterole",
    "rolreplication",
    "rolbypassrls",
)
_REQUIRED_ATTRS = {
    "rolcanlogin": True,
    "rolsuper": False,
    "rolcreatedb": False,
    "rolcreaterole": False,
    "rolreplication": False,
    "rolbypassrls": False,
}


@dataclass(frozen=True)
class ClusterRoles:
    """五个服务角色的本次会话口令；DSN 按需构造，``repr=False`` 防泄漏。"""

    base_url: URL = field(repr=False)
    passwords: Mapping[str, str] = field(repr=False)

    def url_for(self, role: str, database: str) -> str:
        """生成以 ``role`` 真实登录 ``database`` 的 DSN（仅在内存中使用）。"""
        return self.base_url.set(
            username=role, password=self.passwords[role], database=database
        ).render_as_string(hide_password=False)


@dataclass(frozen=True)
class TempDatabase:
    """一次测试独占的临时库；测试只允许通过该对象访问。

    ``url``/``connect_kwargs`` 为 **cyberlab_migrate** 真实 DSN（Alembic 与结构
    校验用）；业务权限测试必须使用 ``role_urls``/``role_connect_kwargs``。
    所有含口令字段 ``repr=False``，保证 pytest 调试输出不泄漏 DSN。
    """

    name: str
    target: str
    url: str = field(repr=False)
    connect_kwargs: ConnectKwargs = field(repr=False)
    admin_url: str = field(repr=False)
    admin_connect_kwargs: ConnectKwargs = field(repr=False)
    role_urls: Mapping[str, str] = field(repr=False)
    role_connect_kwargs: Mapping[str, ConnectKwargs] = field(repr=False)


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


def _quote_literal(value: str) -> str:
    """单引号字面量；CREATE/ALTER ROLE 的 PASSWORD 不能使用绑定参数。"""
    return "'" + value.replace("'", "''") + "'"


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


async def _ensure_roles(admin_kwargs: ConnectKwargs) -> dict[str, str]:
    """创建或校验 5 个服务角色，返回本次会话随机口令。

    已存在且属性与 init.sql 一致时只重置口令（真实登录所需）；属性不符时
    ``pytest.fail`` 且不覆盖。``cyberlab_migrate`` 同样不得 CREATEDB。
    """
    passwords = {role: secrets.token_urlsafe(24) for role in SERVICE_ROLES}
    connection = await asyncpg.connect(**admin_kwargs)
    try:
        rows = await connection.fetch(
            "SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
            "rolreplication, rolbypassrls FROM pg_roles "
            "WHERE rolname = ANY($1::text[])",
            list(SERVICE_ROLES),
        )
        existing = {row["rolname"]: row for row in rows}
        for role in SERVICE_ROLES:
            if role in existing:
                actual = {name: existing[role][name] for name in _ROLE_ATTRS}
                if actual != _REQUIRED_ATTRS:
                    pytest.fail(
                        f"预存角色 {role} 属性与 docker/postgres/init.sql 不一致"
                        f"（期望 {_REQUIRED_ATTRS}，实际 {actual}）；拒绝覆盖",
                        pytrace=False,
                    )
                await connection.execute(
                    f"ALTER ROLE {_quote_identifier(role)} "
                    f"PASSWORD {_quote_literal(passwords[role])}"
                )
            else:
                await connection.execute(
                    f"CREATE ROLE {_quote_identifier(role)} LOGIN NOSUPERUSER "
                    f"NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS "
                    f"PASSWORD {_quote_literal(passwords[role])}"
                )
    finally:
        await connection.close()
    return passwords


async def _alter_schema_owner(kwargs: ConnectKwargs, owner: str) -> None:
    """临时库内将 public schema 归 DDL owner（迁移以 migrate 角色执行）。"""
    connection = await asyncpg.connect(**kwargs)
    try:
        await connection.execute(
            f"ALTER SCHEMA public OWNER TO {_quote_identifier(owner)}"
        )
    finally:
        await connection.close()


def _configured_database_name() -> str | None:
    """当前 CYBERLAB_DATABASE_URL 指向的配置库名；缺失时返回 None。"""
    raw = os.environ.get("CYBERLAB_DATABASE_URL", "").strip()
    if not raw:
        return None
    return make_url(raw).database


# 测试集群护栏允许的主机：回环地址或 CI 声明的 postgres 服务名。
ALLOWED_TEST_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})
# pg_database 中允许与配置测试库共存的内置库。
ALLOWED_CLUSTER_DATABASES = frozenset({"template0", "template1", "postgres"})


def _assert_allowed_test_host(host: str) -> None:
    """主机必须是回环地址或 CI 服务名，否则 fail-fast（用户 2026-12-07 批准）。"""
    normalized = (host or "").strip().lower()
    if normalized not in ALLOWED_TEST_HOSTS:
        raise RuntimeError(
            f"拒绝测试：管理连接主机 {normalized!r} 不在允许列表 "
            f"{sorted(ALLOWED_TEST_HOSTS)}（回环地址或 CI 服务名）；"
            "CYBERLAB_DATABASE_URL 必须指向隔离测试集群"
        )


def _assert_safe_test_cluster(
    host: str, database: str, databases: Iterable[str]
) -> None:
    """纯函数护栏：拒绝非隔离测试集群（用户 2026-12-07 批准，T07a）。

    三项检查（任一不通过抛 ``RuntimeError``，消息只含主机/库名，不含口令）：
    1. 实际库名（管理连接 ``current_database()``）必须以 ``_test`` 结尾；
    2. 主机仅限 ``ALLOWED_TEST_HOSTS``；
    3. ``pg_database`` 除 ``ALLOWED_CLUSTER_DATABASES`` 与该测试库外无其他库。

    不连接数据库、不依赖 pytest，供 T07b 对三种拒绝路径做负向单元测试。
    """
    _assert_allowed_test_host(host)
    if not database.endswith("_test"):
        raise RuntimeError(
            f"拒绝测试：实际库名 {database!r} 不以 '_test' 结尾；"
            "CYBERLAB_DATABASE_URL 必须指向专用测试库"
        )
    unexpected = sorted(set(databases) - ALLOWED_CLUSTER_DATABASES - {database})
    if unexpected:
        raise RuntimeError(
            f"拒绝测试：集群 {host!r} 存在其他数据库 {unexpected}；仅允许 "
            f"{sorted(ALLOWED_CLUSTER_DATABASES)} 与配置测试库 {database!r}，"
            "疑似共享/生产集群"
        )


async def _probe_cluster(kwargs: ConnectKwargs) -> tuple[str, list[str]]:
    """管理连接只读探测：实际库名（``current_database()``）与全部库名。"""
    connection = await asyncpg.connect(**kwargs)
    try:
        database = await connection.fetchval("SELECT current_database()")
        rows = await connection.fetch("SELECT datname FROM pg_database")
    finally:
        await connection.close()
    assert isinstance(database, str), "current_database() 必须返回库名"
    return database, [str(row["datname"]) for row in rows]


def _assert_admin_cluster_safe(kwargs: ConnectKwargs) -> None:
    """护栏入口：连接前先拒主机，连接后校验库名与库集合；失败即 fail-fast。"""
    host = str(kwargs.get("host") or "localhost")
    failure: str | None = None
    try:
        _assert_allowed_test_host(host)  # 非白名单主机不得发起连接
        database, databases = asyncio.run(_probe_cluster(kwargs))
        _assert_safe_test_cluster(host, database, databases)
    except RuntimeError as exc:
        failure = str(exc)
    if failure is not None:
        # 在 except 块外触发，避免 pytest 输出无意义的异常链（消息不含口令）。
        pytest.fail(failure, pytrace=False)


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


@pytest.fixture(scope="session")
def cluster_roles(configured_database_url: str) -> ClusterRoles:
    """管理连接创建/校验 5 个服务角色并发放本次会话随机口令（R-014 ②）。

    重置任何角色口令前先执行测试集群护栏（用户 2026-12-07 批准，T07a）。
    """
    base_url = make_url(configured_database_url)
    admin_kwargs = _connect_kwargs(base_url)
    _assert_admin_cluster_safe(admin_kwargs)
    passwords = asyncio.run(_ensure_roles(admin_kwargs))
    return ClusterRoles(base_url=base_url, passwords=passwords)


@pytest.fixture()
def migration_target() -> str:
    return "head"


@pytest.fixture()
def migrated_database(
    configured_database_url: str, cluster_roles: ClusterRoles, migration_target: str
) -> Iterator[TempDatabase]:
    """创建唯一临时库；migrate 角色跑 ``alembic upgrade head``（或指定 0003）；结束 DROP。"""
    admin_url = make_url(configured_database_url)
    assert admin_url.database is not None  # configured_database_url 已校验
    config_name = admin_url.database
    temp_name = _unique_temp_name(config_name)
    assert temp_name != config_name, "临时库名不得等于配置库名"

    admin_kwargs = _connect_kwargs(admin_url)
    temp_admin_kwargs: ConnectKwargs = {**admin_kwargs, "database": temp_name}

    created = False
    try:
        asyncio.run(_create_database(admin_kwargs, temp_name))
        created = True
        asyncio.run(_alter_schema_owner(temp_admin_kwargs, "cyberlab_migrate"))

        migrate_url = cluster_roles.url_for("cyberlab_migrate", temp_name)
        role_urls = {
            role: cluster_roles.url_for(role, temp_name) for role in BUSINESS_ROLES
        }
        run_alembic(migrate_url, "upgrade", migration_target)
        yield TempDatabase(
            name=temp_name,
            target=migration_target,
            url=migrate_url,
            connect_kwargs=_connect_kwargs(make_url(migrate_url)),
            admin_url=admin_url.set(database=temp_name).render_as_string(
                hide_password=False
            ),
            admin_connect_kwargs=temp_admin_kwargs,
            role_urls=role_urls,
            role_connect_kwargs={
                role: _connect_kwargs(make_url(url)) for role, url in role_urls.items()
            },
        )
    finally:
        if created:
            asyncio.run(_drop_database(admin_kwargs, temp_name))


@pytest.fixture()
def alembic_runner() -> Callable[[str, str, str], None]:
    """返回 ``run_alembic(db_url, action, revision)``，供重放/回滚用例调用。"""
    return run_alembic


@pytest.fixture()
def query(migrated_database: TempDatabase) -> Callable[..., list[asyncpg.Record]]:
    """以 migrate 角色对临时库执行查询（每调用独立连接，避免残留阻塞 DROP）。"""

    def _run(sql: str, *args: object) -> list[asyncpg.Record]:
        async def _inner() -> list[asyncpg.Record]:
            connection = await asyncpg.connect(**migrated_database.connect_kwargs)
            try:
                return await connection.fetch(sql, *args)
            finally:
                await connection.close()

        return asyncio.run(_inner())

    return _run
