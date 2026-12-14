"""0003_grants 权限矩阵测试（phase2 v1.6 §2.6；R-014/R-017/R-019）。

- 期望权限矩阵是本文件内的显式快照 ``EXPECTED_MATRIX``（R-019：backend 测试不在
  运行期读取契约文档；数据驱动的文档读取归 tests/contract）。矩阵与各业务角色真实
  连接查询到的 ``information_schema`` 权限逐格比对：多授与少授均 FAIL；
- schema USAGE / 表 / 序列全覆盖；PUBLIC 撤权另用管理连接核对 ACL；
- 测试集群护栏 ``_assert_safe_test_cluster`` 的三种拒绝路径在本文件做负向单元测试；
- 正向/负向操作使用真实业务角色 DSN 执行；不使用超管/migrate 连接宣称业务权限可运行；
  migrate 角色单独验证可执行 Alembic（DDL owner）。
"""

from __future__ import annotations

import asyncio

import asyncpg
import pytest
from conftest import _assert_safe_test_cluster


_VERSIONS = {"0003": "0003", "0004": "0004", "head": "0005"}


@pytest.fixture(params=["0003", "0004", "head"])
def migration_target(request):
    return request.param


ROLE_SERVICES = {
    "api": "cyberlab_api",
    "worker": "cyberlab_worker",
    "llm_gateway": "cyberlab_llm_gateway",
    "sandbox_manager": "cyberlab_sandbox_manager",
}
SYMBOL_PRIVS: dict[str, set[str]] = {
    "R": {"SELECT"},
    "W": {"INSERT"},
    "R+W": {"SELECT", "INSERT"},
    "RW": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "-": set(),
}

# phase2 v1.6 §2.6 矩阵的显式快照（R-019）。键顺序与 §2.6 表顺序一致；
# 25 表 × 4 业务角色 = 100 格：58 格授权、42 个 `-` 格。
EXPECTED_MATRIX: dict[str, dict[str, str]] = {
    "users": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "R"},
    "skills": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "-"},
    "classes": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "-"},
    "class_members": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "R"},
    "scenarios": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "R"},
    "weight_configs": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "-"},
    "assignments": {"api": "RW", "worker": "R", "llm_gateway": "-", "sandbox_manager": "-"},
    "sessions": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "R"},
    "sandbox_sessions": {"api": "R", "worker": "R", "llm_gateway": "-", "sandbox_manager": "RW"},
    "events": {"api": "R+W", "worker": "W", "llm_gateway": "-", "sandbox_manager": "W"},
    "agent_tasks": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "llm_calls": {"api": "R", "worker": "-", "llm_gateway": "RW", "sandbox_manager": "-"},
    "session_contexts": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "policy_events": {"api": "RW", "worker": "RW", "llm_gateway": "W", "sandbox_manager": "-"},
    "messages": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "sim_runs": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "sim_steps": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "code_artifacts": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "learning_signals": {"api": "W", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "evaluations": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "evaluation_revisions": {"api": "R+W", "worker": "-", "llm_gateway": "-", "sandbox_manager": "-"},
    "reports": {"api": "RW", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "skill_mastery": {"api": "R", "worker": "RW", "llm_gateway": "-", "sandbox_manager": "-"},
    "system_config": {"api": "RW", "worker": "R", "llm_gateway": "R", "sandbox_manager": "R"},
    "terminal_tickets": {"api": "W", "worker": "-", "llm_gateway": "-", "sandbox_manager": "RW"},
}

_SEED_SQL = (
    "INSERT INTO users (user_id, username, password_hash, role, display_name) "
    "VALUES ('u_student', 'u_student', 'x', 'student', 'Student')",
    "INSERT INTO users (user_id, username, password_hash, role, display_name) "
    "VALUES ('u_teacher', 'u_teacher', 'x', 'teacher', 'Teacher')",
    "INSERT INTO classes (class_id, name, teacher_id) VALUES ('c1', 'Class 1', 'u_teacher')",
    "INSERT INTO scenarios (scenario_id, code, name, kind, spec_json) "
    "VALUES ('sc1', 'log_analysis_demo', 'Scenario 1', 'log_analysis', '{}'::jsonb)",
    "INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status) "
    "VALUES ('as1', 'c1', 'sc1', 'u_teacher', 'active')",
    "INSERT INTO sessions (session_id, student_id, class_id, assignment_id, "
    "scenario_id, scenario_version, status) "
    "VALUES ('sess1', 'u_student', 'c1', 'as1', 'sc1', 1, 'active')",
    "INSERT INTO sandbox_sessions (sandbox_id, session_id, student_id, scenario_id, "
    "state, image_ref, network_name) "
    "VALUES ('sbx1', 'sess1', 'u_student', 'sc1', 'ready', 'img:1', 'range_internal_sbx1')",
    "INSERT INTO evaluations (evaluation_id, session_id, student_id, status, "
    "weight_config_id, weights_snapshot) "
    "VALUES ('ev1', 'sess1', 'u_student', 'auto_draft', "
    "'wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z', '{}'::jsonb)",
)


def _guard_message(host: str, database: str, databases: list[str]) -> str:
    """调用纯函数护栏并返回错误消息；断言消息不含口令。"""
    with pytest.raises(RuntimeError) as excinfo:
        _assert_safe_test_cluster(host, database, databases)
    message = str(excinfo.value)
    assert "password" not in message.lower(), "护栏错误消息不得包含口令"
    return message


def _fetch(kwargs, sql: str, *args: object) -> list[asyncpg.Record]:
    async def _inner() -> list[asyncpg.Record]:
        connection = await asyncpg.connect(**kwargs)
        try:
            return await connection.fetch(sql, *args)
        finally:
            await connection.close()

    return asyncio.run(_inner())


def _execute(kwargs, sql: str) -> str:
    async def _inner() -> str:
        connection = await asyncpg.connect(**kwargs)
        try:
            return await connection.execute(sql)
        finally:
            await connection.close()

    return asyncio.run(_inner())


def _assert_denied(kwargs, sql: str) -> None:
    """以真实角色执行矩阵外操作，必须收到 42501（InsufficientPrivilege）。"""

    async def _inner() -> None:
        connection = await asyncpg.connect(**kwargs)
        try:
            try:
                await connection.execute(sql)
            except asyncpg.InsufficientPrivilegeError:
                return
            pytest.fail(f"越权操作未被拒绝：{sql}", pytrace=False)
        finally:
            await connection.close()

    asyncio.run(_inner())


def _table_grants_as_role(kwargs) -> dict[str, set[str]]:
    rows = _fetch(
        kwargs,
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_schema = 'public' AND grantee IN (current_user, 'PUBLIC') "
        "AND table_name <> 'alembic_version'",
    )
    grants: dict[str, set[str]] = {}
    for row in rows:
        grants.setdefault(row["table_name"], set()).add(row["privilege_type"])
    return grants


def _schema_as_role(kwargs) -> asyncpg.Record:
    return _fetch(
        kwargs,
        "SELECT has_schema_privilege(current_user, 'public', 'USAGE') AS usage, "
        "has_schema_privilege(current_user, 'public', 'CREATE') AS can_create",
    )[0]


def _sequence_as_role(kwargs) -> asyncpg.Record:
    return _fetch(
        kwargs,
        "SELECT has_sequence_privilege(c.oid, 'USAGE') AS usage, "
        "has_sequence_privilege(c.oid, 'SELECT') AS sel, "
        "has_sequence_privilege(c.oid, 'UPDATE') AS upd "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relname = 'events_seq_seq'",
    )[0]


def _public_schema_privs(admin_kwargs) -> set[str]:
    rows = _fetch(
        admin_kwargs,
        "SELECT a.privilege_type FROM pg_namespace n, "
        "aclexplode(COALESCE(n.nspacl, acldefault('n', n.nspowner))) a "
        "WHERE n.nspname = 'public' AND a.grantee = 0",
    )
    return {row["privilege_type"] for row in rows}


def _public_table_privs(admin_kwargs) -> set[tuple[str, str]]:
    rows = _fetch(
        admin_kwargs,
        "SELECT c.relname, a.privilege_type FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "CROSS JOIN LATERAL aclexplode("
        "COALESCE(c.relacl, acldefault('r', c.relowner))) a "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' "
        "AND c.relname <> 'alembic_version' AND a.grantee = 0",
    )
    return {(row["relname"], row["privilege_type"]) for row in rows}


def _any_dml_as_role(kwargs) -> dict[str, bool]:
    rows = _fetch(
        kwargs,
        "SELECT c.relname, (has_table_privilege(c.oid, 'SELECT') "
        "OR has_table_privilege(c.oid, 'INSERT') "
        "OR has_table_privilege(c.oid, 'UPDATE') "
        "OR has_table_privilege(c.oid, 'DELETE')) AS any_dml "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' "
        "AND c.relname <> 'alembic_version'",
    )
    return {row["relname"]: row["any_dml"] for row in rows}


def _schema_version(query) -> str | None:
    rows = query("SELECT version_num FROM alembic_version")
    return rows[0]["version_num"] if rows else None


def _seed(migrated_database) -> None:
    async def _inner() -> None:
        connection = await asyncpg.connect(**migrated_database.admin_connect_kwargs)
        try:
            for statement in _SEED_SQL:
                await connection.execute(statement)
        finally:
            await connection.close()

    asyncio.run(_inner())


def test_cluster_guard_rejects_non_test_database() -> None:
    """库名不以 ``_test`` 结尾必须 fail-fast（T07a 护栏，T07b 负向验证）。"""
    message = _guard_message(
        "localhost", "postgres", ["postgres", "template0", "template1"]
    )
    assert "库名" in message
    assert "'postgres'" in message
    assert "'_test'" in message


def test_cluster_guard_rejects_non_loopback_host() -> None:
    """非回环/非 CI 服务名主机必须 fail-fast。"""
    message = _guard_message(
        "127.0.0.2",
        "cyberlab_test",
        ["postgres", "template0", "template1", "cyberlab_test"],
    )
    assert "主机" in message
    assert "'127.0.0.2'" in message


def test_cluster_guard_rejects_extra_cluster_database() -> None:
    """集群存在配置测试库之外的数据库必须 fail-fast（疑似共享/生产集群）。"""
    message = _guard_message(
        "localhost",
        "cyberlab_test",
        ["postgres", "template0", "template1", "cyberlab_test", "shared_other"],
    )
    assert "其他数据库" in message
    assert "'shared_other'" in message


def test_all_25_tables_granted(migrated_database) -> None:
    matrix = EXPECTED_MATRIX
    tables = {
        row["table_name"]
        for row in _fetch(
            migrated_database.admin_connect_kwargs,
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "AND table_name <> 'alembic_version'",
        )
    }
    assert tables == set(matrix), "§2.6 矩阵表集与临时库实际表集不一致"
    expected = {
        (service, table)
        for table, cells in matrix.items()
        for service, cell in cells.items()
        if SYMBOL_PRIVS[cell]
    }
    counts = {
        service: sum(1 for cells in matrix.values() if SYMBOL_PRIVS[cells[service]])
        for service in ROLE_SERVICES
    }
    assert counts == {
        "api": 25,
        "worker": 22,
        "llm_gateway": 3,
        "sandbox_manager": 8,
    }, f"§2.6 各角色授权表数不符：{counts}"
    actual: set[tuple[str, str]] = set()
    for service, role in ROLE_SERVICES.items():
        grants = _table_grants_as_role(migrated_database.role_connect_kwargs[role])
        actual |= {(service, table) for table, privs in grants.items() if privs}
    assert len(expected) == 58, f"§2.6 应解析出 58 条表单条授权，实际 {len(expected)}"
    assert actual == expected, (
        f"授权格不一致：多 {actual - expected}，少 {expected - actual}"
    )


def test_schema_usage_and_revoke_public(migrated_database) -> None:
    for service, role in ROLE_SERVICES.items():
        row = _schema_as_role(migrated_database.role_connect_kwargs[role])
        assert row["usage"] is True, f"{service} 缺少 schema USAGE"
        assert row["can_create"] is False, f"{service} 不应有 schema CREATE"
    assert _public_schema_privs(migrated_database.admin_connect_kwargs) == set()
    assert _public_table_privs(migrated_database.admin_connect_kwargs) == set()


def test_events_sequence_granted(migrated_database) -> None:
    rows = _fetch(
        migrated_database.admin_connect_kwargs,
        "SELECT c.relkind::text AS kind, pg_get_userbyid(c.relowner) AS owner "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relname = 'events_seq_seq'",
    )
    assert len(rows) == 1 and rows[0]["kind"] == "S"
    assert rows[0]["owner"] == "cyberlab_migrate"
    for service, role in ROLE_SERVICES.items():
        row = _sequence_as_role(migrated_database.role_connect_kwargs[role])
        expected = service in {"api", "worker", "sandbox_manager"}
        assert row["usage"] is expected, f"{service} 序列 USAGE 不符"
        assert row["sel"] is expected, f"{service} 序列 SELECT 不符"
        assert row["upd"] is False, f"{service} 不应有序列 UPDATE"


def test_api_cannot_ddl(migrated_database) -> None:
    api = migrated_database.role_connect_kwargs["cyberlab_api"]
    for statement in (
        "CREATE TABLE public.t07_ddl_probe (id integer)",
        "ALTER TABLE users ADD COLUMN t07_ddl_probe integer",
        "CREATE INDEX ix_t07_ddl_probe ON users (username)",
        "DROP TABLE users",
    ):
        _assert_denied(api, statement)


def test_out_of_matrix_write_denied(migrated_database) -> None:
    matrix = EXPECTED_MATRIX
    checked = 0
    for service, role in ROLE_SERVICES.items():
        kwargs = migrated_database.role_connect_kwargs[role]
        denied_tables = [t for t, cells in matrix.items() if cells[service] == "-"]
        checked += len(denied_tables)
        for table in denied_tables:
            _assert_denied(kwargs, f'INSERT INTO "{table}" DEFAULT VALUES')
            _assert_denied(kwargs, f'DELETE FROM "{table}" WHERE FALSE')
    assert checked == 42, f"§2.6 应有 42 个 `-` 格，实际 {checked}"


def test_migrate_role_can_run_alembic(migrated_database, query, alembic_runner) -> None:
    alembic_runner(migrated_database.url, "upgrade", migrated_database.target)
    assert _schema_version(query) == _VERSIONS[migrated_database.target]
    owners = {
        row["tableowner"]
        for row in query(
            "SELECT tableowner FROM pg_tables "
            "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
        )
    }
    assert owners == {"cyberlab_migrate"}, "25 张业务表必须归 DDL owner"


def test_downgrade_revokes_grants(migrated_database, query, alembic_runner) -> None:
    alembic_runner(migrated_database.url, "downgrade", "0002")
    assert _schema_version(query) == "0002"
    matrix = EXPECTED_MATRIX
    for service, role in ROLE_SERVICES.items():
        kwargs = migrated_database.role_connect_kwargs[role]
        assert _schema_as_role(kwargs)["usage"] is False
        sequence = _sequence_as_role(kwargs)
        assert not sequence["usage"] and not sequence["sel"] and not sequence["upd"]
        any_dml = _any_dml_as_role(kwargs)
        for table, cells in matrix.items():
            if SYMBOL_PRIVS[cells[service]]:
                assert any_dml[table] is False, f"{table}×{service} 降级后仍有权限"


def test_matrix_permissions_against_information_schema(migrated_database) -> None:
    for service, role in ROLE_SERVICES.items():
        kwargs = migrated_database.role_connect_kwargs[role]
        grants = _table_grants_as_role(kwargs)
        for table, cells in EXPECTED_MATRIX.items():
            expected = SYMBOL_PRIVS[cells[service]]
            actual = grants.get(table, set())
            assert actual == expected, (
                f"{table}×{service}: 期望 {sorted(expected)} 实际 {sorted(actual)}"
            )
        schema = _schema_as_role(kwargs)
        assert schema["usage"] is True and schema["can_create"] is False
        sequence = _sequence_as_role(kwargs)
        expected_seq = service in {"api", "worker", "sandbox_manager"}
        assert sequence["usage"] is expected_seq
        assert sequence["sel"] is expected_seq
        assert sequence["upd"] is False
    assert _public_schema_privs(migrated_database.admin_connect_kwargs) == set()
    assert _public_table_privs(migrated_database.admin_connect_kwargs) == set()


def test_positive_allowed_operations(migrated_database, query, alembic_runner) -> None:
    _seed(migrated_database)
    api = migrated_database.role_connect_kwargs["cyberlab_api"]
    worker = migrated_database.role_connect_kwargs["cyberlab_worker"]
    gateway = migrated_database.role_connect_kwargs["cyberlab_llm_gateway"]
    sandbox_manager = migrated_database.role_connect_kwargs["cyberlab_sandbox_manager"]

    assert (
        _execute(
            api,
            "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, "
            "visibility, payload_json) "
            "VALUES ('evt_api', 't07.test', 'session', 'sess1', 'student', '{}'::jsonb)",
        )
        == "INSERT 0 1"
    )
    assert _fetch(api, "SELECT event_id FROM events WHERE event_id = 'evt_api'")
    assert (
        _execute(
            api,
            "INSERT INTO learning_signals (signal_id, student_id, kind, payload_json) "
            "VALUES ('sig_api', 'u_student', 'hint_used', '{}'::jsonb)",
        )
        == "INSERT 0 1"
    )
    assert (
        _execute(
            api,
            "INSERT INTO terminal_tickets (ticket_id, sandbox_id, student_id, expires_at) "
            "VALUES ('tkt_api', 'sbx1', 'u_student', now() + interval '60 seconds')",
        )
        == "INSERT 0 1"
    )
    assert (
        _execute(
            api,
            "INSERT INTO evaluation_revisions (revision_id, evaluation_id, teacher_id, "
            "revision_kind, old_scores_json, new_scores_json) "
            "VALUES ('rev_api', 'ev1', 'u_teacher', 'initial_review', "
            "'{}'::jsonb, '{}'::jsonb)",
        )
        == "INSERT 0 1"
    )
    assert _fetch(api, "SELECT revision_id FROM evaluation_revisions")

    assert (
        _execute(
            worker,
            "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, "
            "visibility, payload_json) "
            "VALUES ('evt_worker', 't07.test', 'session', 'sess1', 'student', '{}'::jsonb)",
        )
        == "INSERT 0 1"
    )
    assert (
        _execute(
            worker,
            "UPDATE learning_signals SET processed = TRUE WHERE signal_id = 'sig_api'",
        )
        == "UPDATE 1"
    )
    assert (
        _fetch(
            worker, "SELECT processed FROM learning_signals WHERE signal_id = 'sig_api'"
        )[0]["processed"]
        is True
    )
    assert (
        _execute(worker, "DELETE FROM learning_signals WHERE signal_id = 'sig_api'")
        == "DELETE 1"
    )

    assert (
        _execute(
            gateway,
            "INSERT INTO policy_events (policy_event_id, student_id, stage, rule_id, "
            "decision, input_digest) "
            "VALUES ('pe1', 'u_student', 'pre', 'rule-1', 'allow', 'digest')",
        )
        == "INSERT 0 1"
    )
    assert (
        _execute(
            gateway,
            "INSERT INTO llm_calls (call_id, session_id, tier, model, success) "
            "VALUES ('call1', 'sess1', 'fast', 'flash', TRUE)",
        )
        == "INSERT 0 1"
    )
    assert (
        _execute(
            gateway, "UPDATE llm_calls SET success = FALSE WHERE call_id = 'call1'"
        )
        == "UPDATE 1"
    )
    assert (
        _execute(gateway, "DELETE FROM llm_calls WHERE call_id = 'call1'") == "DELETE 1"
    )

    consumed = _fetch(
        sandbox_manager,
        "UPDATE terminal_tickets SET consumed_at = now() "
        "WHERE ticket_id = 'tkt_api' AND consumed_at IS NULL "
        "AND expires_at > now() RETURNING ticket_id",
    )
    assert [row["ticket_id"] for row in consumed] == ["tkt_api"], "SM 消费联动失败"
    assert (
        _execute(
            sandbox_manager,
            "INSERT INTO sandbox_sessions (sandbox_id, session_id, sandbox_kind, "
            "student_id, scenario_id, state, image_ref, network_name) "
            "VALUES ('sbx_code', 'sess1', 'code_exec', 'u_student', 'sc1', 'ready', "
            "'img:1', 'none')",
        )
        == "INSERT 0 1"
    )

    for role in ROLE_SERVICES.values():
        rows = _fetch(
            migrated_database.role_connect_kwargs[role],
            "SELECT count(*) AS n FROM system_config",
        )
        assert rows[0]["n"] == 41, f"{role} 应可读 41 条配置"

    alembic_runner(migrated_database.url, "upgrade", migrated_database.target)
    assert _schema_version(query) == _VERSIONS[migrated_database.target]


def test_negative_denied_operations(migrated_database) -> None:
    kwargs_by_service = {
        service: migrated_database.role_connect_kwargs[role]
        for service, role in ROLE_SERVICES.items()
    }
    cases = {
        "api": (
            "CREATE TABLE public.t07_neg_ddl (id integer)",
            "SELECT 1 FROM learning_signals LIMIT 0",  # W=INSERT only
            "UPDATE evaluation_revisions SET reason = reason WHERE FALSE",
            "DELETE FROM evaluation_revisions WHERE FALSE",
            "SELECT 1 FROM terminal_tickets LIMIT 0",  # W=INSERT only
            "UPDATE terminal_tickets SET scope = scope WHERE FALSE",
            "DELETE FROM terminal_tickets WHERE FALSE",
            "UPDATE events SET event_type = event_type WHERE FALSE",
            "DELETE FROM events WHERE FALSE",
        ),
        "worker": (
            "UPDATE events SET event_type = event_type WHERE FALSE",
            "DELETE FROM events WHERE FALSE",
            "SELECT 1 FROM events LIMIT 0",  # W=INSERT only
            "SELECT 1 FROM terminal_tickets LIMIT 0",  # `-`
        ),
        "llm_gateway": (
            "SELECT 1 FROM policy_events LIMIT 0",  # W=INSERT only
            "UPDATE policy_events SET stage = stage WHERE FALSE",
            "DELETE FROM policy_events WHERE FALSE",
            "SELECT 1 FROM users LIMIT 0",  # `-`
        ),
        "sandbox_manager": (
            "UPDATE events SET event_type = event_type WHERE FALSE",
            "DELETE FROM events WHERE FALSE",
            "SELECT 1 FROM events LIMIT 0",  # W=INSERT only
        ),
    }
    for service, statements in cases.items():
        for statement in statements:
            _assert_denied(kwargs_by_service[service], statement)


def test_downgrade_revokes_and_reupgrade(
    migrated_database, query, alembic_runner
) -> None:
    api = migrated_database.role_connect_kwargs["cyberlab_api"]
    alembic_runner(migrated_database.url, "downgrade", "0002")
    assert _schema_version(query) == "0002"
    _assert_denied(api, "SELECT 1 FROM public.users LIMIT 0")

    alembic_runner(migrated_database.url, "upgrade", migrated_database.target)
    assert _schema_version(query) == _VERSIONS[migrated_database.target]
    assert _schema_as_role(api)["usage"] is True
    assert _fetch(api, "SELECT count(*) AS n FROM users")[0]["n"] == 0

    grants = _table_grants_as_role(api)
    for table, cells in EXPECTED_MATRIX.items():
        assert grants.get(table, set()) == SYMBOL_PRIVS[cells["api"]], table
