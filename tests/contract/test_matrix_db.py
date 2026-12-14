"""§2.6 数据驱动矩阵 vs 真实 PostgreSQL 逐格比对（R-019）。

夹具见 conftest.contract_database：隔离临时库、角色真实 DSN、Alembic 至 0003 及新增的 0004。
断言允许权限存在、矩阵外权限不存在；覆盖 events/evaluation_revisions/
learning_signals/terminal_tickets/policy_events 关键格。
"""
from __future__ import annotations

import asyncio

import asyncpg
import pytest
from conftest import ContractDatabase
from matrix_contract import (
    ROLE_BY_SERVICE, SERVICES, assert_no_diffs, compare_matrix, parse_matrix,
)

_PUBLIC_ACL_SQL = (
    "SELECT 'schema' AS kind, n.nspname AS object_name, a.privilege_type FROM pg_namespace n "
    "CROSS JOIN LATERAL aclexplode(COALESCE(n.nspacl, acldefault('n', n.nspowner))) a "
    "WHERE n.nspname = 'public' AND a.grantee = 0 UNION ALL SELECT 'table', c.relname, "
    "a.privilege_type FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "CROSS JOIN LATERAL aclexplode(COALESCE(c.relacl, acldefault('r', c.relowner))) a "
    "WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version' "
    "AND a.grantee = 0")

_SEED_SQL = (
    "INSERT INTO users (user_id, username, password_hash, role, display_name) VALUES "
    "('u_student', 'u_student', 'x', 'student', 'Student'), "
    "('u_teacher', 'u_teacher', 'x', 'teacher', 'Teacher')",
    "INSERT INTO classes (class_id, name, teacher_id) VALUES ('c1', 'Class 1', 'u_teacher')",
    "INSERT INTO scenarios (scenario_id, code, name, kind, spec_json) VALUES ('sc1', 'log_analysis_demo', 'Scenario 1', 'log_analysis', '{}'::jsonb)",
    "INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status) VALUES ('as1', 'c1', 'sc1', 'u_teacher', 'active')",
    "INSERT INTO sessions (session_id, student_id, class_id, assignment_id, scenario_id, scenario_version, status) VALUES ('sess1', 'u_student', 'c1', 'as1', 'sc1', 1, 'active')",
    "INSERT INTO sandbox_sessions (sandbox_id, session_id, student_id, scenario_id, state, image_ref, network_name) VALUES ('sbx1', 'sess1', 'u_student', 'sc1', 'ready', 'img:1', 'range_internal_sbx1')",
    "INSERT INTO evaluations (evaluation_id, session_id, student_id, status, weight_config_id, weights_snapshot) VALUES ('ev1', 'sess1', 'u_student', 'auto_draft', 'wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z', '{}'::jsonb)",
)


def _sql(kwargs, sql: str, fetch: bool = False):
    async def _inner():
        connection = await asyncpg.connect(**kwargs)
        try:
            return await (connection.fetch(sql) if fetch else connection.execute(sql))
        finally:
            await connection.close()

    return asyncio.run(_inner())


def _denied(kwargs, sql: str) -> None:
    """真实业务角色执行矩阵外操作，必须收到 42501 InsufficientPrivilege。"""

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


def _table_grants(kwargs) -> dict[str, set[str]]:
    grants: dict[str, set[str]] = {}
    rows = _sql(kwargs, "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
                "WHERE table_schema = 'public' AND grantee IN (current_user, 'PUBLIC') "
                "AND table_name <> 'alembic_version'", True)
    for row in rows:
        grants.setdefault(row["table_name"], set()).add(row["privilege_type"])
    return grants


def _has_privs(kwargs, function: str, target: str, values: tuple[str, ...]) -> set[str]:
    array = ", ".join(f"'{value}'" for value in values)
    rows = _sql(kwargs, f"SELECT p AS privilege, has_{function}_privilege({target}, p) AS granted "
                f"FROM unnest(ARRAY[{array}]) AS p", True)
    return {row["privilege"] for row in rows if row["granted"]}


def _catalog(kwargs) -> set[str]:
    rows = _sql(kwargs, "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "AND table_name <> 'alembic_version'", True)
    return {row["table_name"] for row in rows}


def test_matrix_matches_information_schema(contract_database: ContractDatabase) -> None:
    matrix, roles = parse_matrix(), contract_database.role_kwargs
    admin = contract_database.admin_kwargs
    meta = _sql(
        admin, "SELECT (SELECT version_num FROM alembic_version) AS version, (SELECT "
        "pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database()) "
        "AS db_owner, (SELECT pg_get_userbyid(nspowner) FROM pg_namespace "
        "WHERE nspname = 'public') AS schema_owner", True)[0]
    if contract_database.revision == "0003":
        assert (meta["version"], meta["db_owner"], meta["schema_owner"]) == (
            "0003", "cyberlab_migrate", "cyberlab_migrate")
    elif contract_database.revision == "0004":
        assert (meta["version"], meta["db_owner"], meta["schema_owner"]) == (
            "0004", "cyberlab_migrate", "cyberlab_migrate")
    else:
        assert contract_database.revision == "0005"
        assert (meta["version"], meta["db_owner"], meta["schema_owner"]) == (
            "0005", "cyberlab_migrate", "cyberlab_migrate")
    column = _sql(admin, "SELECT data_type, character_maximum_length, is_nullable, column_default "
                  "FROM information_schema.columns WHERE table_schema='public' AND table_name='sessions' "
                  "AND column_name='client_request_digest'", True)
    index = _sql(admin, "SELECT indexdef FROM pg_indexes WHERE schemaname='public' AND tablename='sessions' "
                 "AND indexname='ux_sessions_student_request'", True)
    if contract_database.revision == "0005":
        assert [dict(row) for row in column] == [dict(data_type="character varying", character_maximum_length=64,
                               is_nullable="YES", column_default=None)]
        assert [dict(row) for row in index] == [dict(indexdef="CREATE UNIQUE INDEX ux_sessions_student_request "
                              "ON public.sessions USING btree (student_id, client_request_digest)")]
    else:
        assert not column and not index
    sequence = _sql(
        admin, "SELECT c.relkind::text AS kind, pg_get_userbyid(c.relowner) AS owner FROM "
        "pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' "
        "AND c.relname = 'events_seq_seq'", True)[0]
    assert (sequence["kind"], sequence["owner"]) == ("S", "cyberlab_migrate")
    assert _sql(admin, _PUBLIC_ACL_SQL, True) == [], "PUBLIC 不得保留 schema/表 ACL"
    diffs = compare_matrix(
        matrix,
        {s: _table_grants(roles[ROLE_BY_SERVICE[s]]) for s in SERVICES},
        {s: _has_privs(roles[ROLE_BY_SERVICE[s]], "schema", "current_user, 'public'",
                       ("USAGE", "CREATE")) for s in SERVICES},
        {s: _has_privs(roles[ROLE_BY_SERVICE[s]], "sequence", "'public.events_seq_seq'",
                       ("USAGE", "SELECT", "UPDATE")) for s in SERVICES},
        actual_catalog=_catalog(admin))
    assert_no_diffs(diffs)


def test_positive_allowed_operations(contract_database: ContractDatabase) -> None:
    for statement in _SEED_SQL:
        _sql(contract_database.admin_kwargs, statement)
    role = contract_database.role_kwargs
    api, worker = role["cyberlab_api"], role["cyberlab_worker"]
    gateway, sm = role["cyberlab_llm_gateway"], role["cyberlab_sandbox_manager"]
    allowed = (
        (api, "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, "
         "visibility, payload_json) VALUES ('evt_api', 'contract.test', 'session', "
         "'sess1', 'student', '{}'::jsonb)", "INSERT 0 1"),
        (worker, "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, "
         "visibility, payload_json) VALUES ('evt_worker', 'contract.test', 'session', "
         "'sess1', 'student', '{}'::jsonb)", "INSERT 0 1"),
        (sm, "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, "
         "visibility, payload_json) VALUES ('evt_sm', 'contract.test', 'session', "
         "'sess1', 'student', '{}'::jsonb)", "INSERT 0 1"),
        (api, "INSERT INTO learning_signals (signal_id, student_id, kind, payload_json) "
         "VALUES ('sig_api', 'u_student', 'hint_used', '{}'::jsonb)", "INSERT 0 1"),
        (worker, "UPDATE learning_signals SET processed = TRUE WHERE signal_id = 'sig_api'",
         "UPDATE 1"),
        (api, "INSERT INTO terminal_tickets (ticket_id, sandbox_id, student_id, expires_at) "
         "VALUES ('tkt_api', 'sbx1', 'u_student', now() + interval '60 seconds')",
         "INSERT 0 1"),
        (api, "INSERT INTO evaluation_revisions (revision_id, evaluation_id, teacher_id, "
         "revision_kind, old_scores_json, new_scores_json) VALUES ('rev_api', 'ev1', "
         "'u_teacher', 'initial_review', '{}'::jsonb, '{}'::jsonb)", "INSERT 0 1"),
        (gateway, "INSERT INTO policy_events (policy_event_id, student_id, stage, rule_id, "
         "decision, input_digest) VALUES ('pe1', 'u_student', 'pre', 'rule-1', "
         "'allow', 'digest')", "INSERT 0 1"),
    )
    for kwargs, sql, tag in allowed:
        assert _sql(kwargs, sql) == tag
    assert _sql(api, "SELECT event_id FROM events WHERE event_id = 'evt_api'", True)
    assert _sql(api, "SELECT revision_id FROM evaluation_revisions", True)
    consumed = _sql(sm, "UPDATE terminal_tickets SET consumed_at = now() "
                    "WHERE ticket_id = 'tkt_api' AND consumed_at IS NULL "
                    "AND expires_at > now() RETURNING ticket_id", True)
    assert [row["ticket_id"] for row in consumed] == ["tkt_api"]


def test_negative_denied_operations(contract_database: ContractDatabase) -> None:
    role = contract_database.role_kwargs
    cases = {
        "cyberlab_api": (
            "SELECT 1 FROM learning_signals LIMIT 0",
            "UPDATE learning_signals SET processed = processed WHERE FALSE",
            "SELECT 1 FROM terminal_tickets LIMIT 0",
            "UPDATE terminal_tickets SET scope = scope WHERE FALSE",
            "UPDATE evaluation_revisions SET reason = reason WHERE FALSE",
            "DELETE FROM evaluation_revisions WHERE FALSE",
            "UPDATE events SET event_type = event_type WHERE FALSE", "DELETE FROM events WHERE FALSE"),
        "cyberlab_worker": (
            "SELECT 1 FROM events LIMIT 0",
            "UPDATE events SET event_type = event_type WHERE FALSE",
            "DELETE FROM events WHERE FALSE", "SELECT 1 FROM terminal_tickets LIMIT 0"),
        "cyberlab_llm_gateway": (
            "SELECT 1 FROM policy_events LIMIT 0",
            "UPDATE policy_events SET stage = stage WHERE FALSE",
            "DELETE FROM policy_events WHERE FALSE", "SELECT 1 FROM users LIMIT 0"),
        "cyberlab_sandbox_manager": (
            "SELECT 1 FROM events LIMIT 0",
            "UPDATE events SET event_type = event_type WHERE FALSE",
            "DELETE FROM events WHERE FALSE"),
    }
    for role_name, statements in cases.items():
        for statement in statements:
            _denied(role[role_name], statement)
