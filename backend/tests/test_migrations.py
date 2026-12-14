"""迁移契约测试（phase2 §2.2 / §2.3 / §2.4 第 8、9、10 条；R-008；Q3/Q4）。

金样均为硬编码：
- 25 张表名、80 个索引名取自 phase2 §2.2 DDL；
- 41 条 system_config 键值取自 phase2 §2.3.2；
- 默认权重行取自 phase2 §2.3.1。
测试运行时不读取 docs/（governance §1.3 第 4 条）。
"""
from __future__ import annotations

import json
from collections.abc import Callable

import asyncpg
import pytest


_VERSIONS = {"0003": "0003", "0004": "0004", "head": "0005"}
_REQUEST_INDEX = "ux_sessions_student_request"


@pytest.fixture(params=["0003", "0004", "head"])
def migration_target(request):
    return request.param


EXPECTED_TABLES = frozenset(
    {
        "users",
        "skills",
        "classes",
        "class_members",
        "scenarios",
        "weight_configs",
        "assignments",
        "sessions",
        "sandbox_sessions",
        "events",
        "agent_tasks",
        "llm_calls",
        "session_contexts",
        "policy_events",
        "messages",
        "sim_runs",
        "sim_steps",
        "code_artifacts",
        "learning_signals",
        "evaluations",
        "evaluation_revisions",
        "reports",
        "skill_mastery",
        "system_config",
        "terminal_tickets",
    }
)

EXPECTED_INDEXES = frozenset(
    {
        "ux_users_username",
        "ux_users_oidc_subject",
        "ux_users_student_no",
        "ix_users_role_status",
        "ux_skills_code",
        "ix_skills_category",
        "ix_classes_teacher_id",
        "ix_classes_status",
        "ix_class_members_student_status",
        "ux_scenarios_code_version",
        "ix_scenarios_kind_status",
        "ix_scenarios_created_by",
        "ix_scenarios_spec_gin",
        "ix_weight_configs_scope_class_active",
        "ix_weight_configs_created_by",
        "ux_weight_configs_global_active",
        "ux_weight_configs_class_version",
        "ux_weight_configs_class_active",
        "ix_assignments_class_status",
        "ix_assignments_scenario_id",
        "ix_assignments_due_at",
        "ix_assignments_assigned_by",
        "ix_assignments_weight_config_id",
        "ix_sessions_student_created",
        "ix_sessions_status",
        "ix_sessions_assignment_id",
        "ix_sessions_class_id",
        "ix_sessions_scenario_id",
        "ux_sessions_attempt",
        "ix_sessions_status_heartbeat",
        "ux_sandbox_sessions_session_range",
        "ux_sandbox_sessions_session_code_exec",
        "ux_sandbox_sessions_container_id",
        "ix_sandbox_sessions_state",
        "ix_sandbox_sessions_lease_expires",
        "ix_sandbox_sessions_student_id",
        "ix_sandbox_sessions_scenario_id",
        "ix_events_session_seq",
        "ix_events_type_created",
        "ix_events_aggregate",
        "ix_events_actor_id",
        "ix_events_payload_gin",
        "ux_agent_tasks_idempotency",
        "ix_agent_tasks_queue",
        "ix_agent_tasks_session_agent",
        "ix_agent_tasks_status_started",
        "ix_llm_calls_task_id",
        "ix_llm_calls_session_created",
        "ix_llm_calls_model_created",
        "ix_policy_events_session_id",
        "ix_policy_events_student_created",
        "ix_messages_session_created",
        "ix_messages_policy_event_id",
        "ix_sim_runs_session_id",
        "ix_sim_runs_scenario_id",
        "ux_sim_steps_run_step",
        "ix_code_artifacts_session_id",
        "ix_code_artifacts_student_id",
        "ix_code_artifacts_parent",
        "ix_learning_signals_student_processed",
        "ix_learning_signals_session_id",
        "ux_learning_signals_dedupe",
        "ux_evaluations_session_id",
        "ix_evaluations_student_created",
        "ix_evaluations_status",
        "ix_evaluations_teacher_id",
        "ix_evaluations_weight_config_id",
        "ix_evaluation_revisions_evaluation",
        "ix_evaluation_revisions_teacher",
        "ux_reports_session_version",
        "ix_reports_student_status",
        "ix_reports_status",
        "ix_reports_evaluation_id",
        "ux_skill_mastery_student_skill",
        "ix_skill_mastery_skill_id",
        "ix_skill_mastery_student_elo",
        "ix_system_config_updated_by",
        "ix_terminal_tickets_sandbox",
        "ix_terminal_tickets_student",
        "ix_terminal_tickets_expires",
    }
)

# phase2 §2.3.2：41 条 system_config 种子（键 -> 解析后的 JSON 值）。
EXPECTED_SYSTEM_CONFIG: dict[str, object] = {
    "evaluation.web_weights": {"flag": 0.40, "alignment": 0.40, "engagement": 0.20},
    "evaluation.log_weights": {
        "suspicious_source": 0.3333,
        "timeline": 0.3333,
        "remediation": 0.3334,
    },
    "evaluation.engagement": {
        "artifact_weight": 0.5,
        "dialogue_weight": 0.5,
        "artifact_target": 2,
        "dialogue_target": 5,
        "artifact_bonus": 0.5,
        "executed_credit": 1.0,
    },
    "evaluation.process_penalty": {"block_weight": 5, "mask_weight": 2, "cap": 20},
    "evaluation.log_match": {"timeline_tolerance_seconds": 60},
    "evaluation.min_available_components": 2,
    "elo.k_factor": 32,
    "elo.hint_multiplier": 0.5,
    "elo.initial": 1500.0,
    "elo.level_thresholds": [1300, 1500, 1700, 1900],
    "scenario.default_difficulty_elo": 1500,
    "session.max_active_per_student": 2,
    "sandbox.start_timeout_seconds": 120,
    "sandbox.lease_ttl_seconds": 3600,
    "sandbox.lease_max_seconds": 14400,
    "sandbox.heartbeat_grace_seconds": 180,
    "sandbox.reconcile_interval_seconds": 60,
    "sandbox.default_limits": {"cpu_cores": 1.0, "memory_mb": 512, "pids_limit": 256},
    "quota.max_range_per_student": 1,
    "quota.max_code_exec_per_student": 1,
    "quota.max_host_sandboxes": 20,
    "llm.token_budget_per_session": 10000,
    "llm.soft_threshold_ratio": 0.8,
    "llm.circuit_breaker": {"failures": 5, "window_seconds": 60},
    "llm.tier_map": {"fast": "flash", "standard": "flash", "strong": "pro"},
    "auth.jwt_expires_seconds": 28800,
    "auth.password_min_length": 8,
    "tutor.hint_cooldown_seconds": 90,
    "tutor.hint_max_level": 3,
    "tutor.recent_messages": 12,
    "terminal.ticket_ttl_seconds": 60,
    "range.cookie_ttl_seconds": 1800,
    "range.body_limit_bytes": 10485760,
    "range.upstream_timeout_seconds": 30,
    "grading.deadline_days": 7,
    "csv.import_max_rows": 500,
    "rate_limit.window_seconds": 60,
    "rate_limit.login_per_minute": 5,
    "rate_limit.flag_per_minute": 10,
    "rate_limit.tutor_per_minute": 20,
    "rate_limit.code_per_minute": 5,
}

DEFAULT_WEIGHT_ID = "wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z"
DEFAULT_WEIGHT_JSON = {
    "practical": 0.5000,
    "innovation": 0.2000,
    "teamwork": 0.1500,
    "literacy": 0.1500,
}

Query = Callable[..., list[asyncpg.Record]]


def _public_tables(query: Query) -> set[str]:
    rows = query(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
    )
    return {row["table_name"] for row in rows}


def _business_tables(query: Query) -> set[str]:
    return _public_tables(query) - {"alembic_version"}


def _named_indexes(query: Query) -> set[str]:
    """返回显式 CREATE INDEX 创建的索引名。

    排除由 PRIMARY KEY / UNIQUE 列约束自动生成的索引（如 users_pkey、
    events_seq_key = ``seq BIGSERIAL NOT NULL UNIQUE``），金样只含 DDL 中
    逐条命名的 80 个 CREATE INDEX。
    """
    rows = query(
        "SELECT i.relname AS indexname "
        "FROM pg_class i "
        "JOIN pg_index idx ON idx.indexrelid = i.oid "
        "JOIN pg_class t ON t.oid = idx.indrelid "
        "JOIN pg_namespace n ON n.oid = t.relnamespace "
        "WHERE n.nspname = 'public' "
        "AND t.relname <> 'alembic_version' "
        "AND NOT EXISTS ("
        "  SELECT 1 FROM pg_constraint c WHERE c.conindid = i.oid"
        ")"
    )
    return {row["indexname"] for row in rows}


def _schema_version(query: Query) -> str | None:
    rows = query("SELECT version_num FROM alembic_version")
    return rows[0]["version_num"] if rows else None


def _snapshot(query: Query) -> dict[str, object]:
    """表集合 + 每表行数 + alembic 版本；用于幂等/往返比对。"""
    tables = sorted(_business_tables(query))
    counts = {
        table: query(f'SELECT count(*) AS n FROM "{table}"')[0]["n"] for table in tables
    }
    return {"tables": tables, "counts": counts, "version": _schema_version(query)}


def test_upgrade_head_creates_25_tables(migrated_database, query: Query) -> None:  # noqa: ANN001
    """phase2 §2.4 第 8 条：迁移后的空库必须恰有 25 张业务表。"""
    tables = _business_tables(query)
    assert len(tables) == 25, f"业务表数量应为 25，实际 {len(tables)}"
    assert tables == EXPECTED_TABLES
    assert _public_tables(query) == EXPECTED_TABLES | {"alembic_version"}


def test_upgrade_head_creates_80_named_indexes(migrated_database, query: Query) -> None:  # noqa: ANN001
    """phase2 §2.2: exact 80-index baseline, plus only the §2.4.2 index at 0005."""
    indexes = _named_indexes(query)
    if migrated_database.target == "head":
        assert len(indexes) == 81
        assert indexes == EXPECTED_INDEXES | {_REQUEST_INDEX}
        indexes.remove(_REQUEST_INDEX)
    assert len(indexes) == 80, f"命名索引数量应为 80，实际 {len(indexes)}"
    assert indexes == EXPECTED_INDEXES
    assert EXPECTED_INDEXES - indexes == set(), "缺少索引"
    assert indexes - EXPECTED_INDEXES == set(), "多出未登记索引"


def test_system_config_seed_has_41_rows(migrated_database, query: Query) -> None:  # noqa: ANN001
    """phase2 §2.3.2：41 条种子逐键逐值一致。"""
    rows = query("SELECT config_key, config_json::text AS config_json FROM system_config")
    assert len(rows) == 41, f"system_config 种子行数应为 41，实际 {len(rows)}"
    actual = {row["config_key"]: json.loads(row["config_json"]) for row in rows}
    assert actual == EXPECTED_SYSTEM_CONFIG
    assert actual.keys() == EXPECTED_SYSTEM_CONFIG.keys()


def test_default_weight_row(migrated_database, query: Query) -> None:  # noqa: ANN001
    """phase2 §2.3.1：恰有一条 global active 默认权重行（50/20/15/15）。"""
    rows = query(
        "SELECT weight_config_id, scope, class_id, config_json::text AS config_json, "
        "version, is_active FROM weight_configs"
    )
    assert len(rows) == 1, f"weight_configs 初始行数应为 1，实际 {len(rows)}"
    row = rows[0]
    assert row["weight_config_id"] == DEFAULT_WEIGHT_ID
    assert row["scope"] == "global"
    assert row["class_id"] is None
    assert row["version"] == 1
    assert row["is_active"] is True
    assert json.loads(row["config_json"]) == DEFAULT_WEIGHT_JSON


def test_upgrade_head_replay_is_idempotent(  # noqa: ANN001
    migrated_database, query: Query, alembic_runner
) -> None:
    """Q4 幂等口径：①upgrade head 终态；②再次 upgrade head 无变化；③stamp 0001 后重放终态同①。"""
    before = _snapshot(query)
    assert before["version"] == _VERSIONS[migrated_database.target]
    assert before["counts"] == {
        **{table: 0 for table in EXPECTED_TABLES - {"system_config", "weight_configs"}},
        "system_config": 41,
        "weight_configs": 1,
    }

    # ② 再执行一次 upgrade head：不得重复建表/重复种子。
    alembic_runner(migrated_database.url, "upgrade", migrated_database.target)
    assert _snapshot(query) == before

    # Replay the original seed/grant/guard revisions with their original schema.
    if migrated_database.target == "head":
        alembic_runner(migrated_database.url, "downgrade", "0004")
        assert _schema_version(query) == "0004"
        assert _named_indexes(query) == EXPECTED_INDEXES
        assert not _digest_column(query)
    alembic_runner(migrated_database.url, "stamp", "0001")
    assert _schema_version(query) == "0001"
    assert _snapshot(query)["counts"] == before["counts"]
    legacy = "0003" if migrated_database.target == "0003" else "0004"
    alembic_runner(migrated_database.url, "upgrade", legacy)
    assert _snapshot(query) == dict(before, version=legacy)
    if migrated_database.target == "head":
        alembic_runner(migrated_database.url, "upgrade", "head")
        assert _named_indexes(query) == EXPECTED_INDEXES | {_REQUEST_INDEX}
    assert _snapshot(query) == before


def test_downgrade_base_then_upgrade_head_round_trip(  # noqa: ANN001
    migrated_database, query: Query, alembic_runner
) -> None:
    """phase2 §2.4 第 7/10 条：仅在临时库验证 downgrade base 后重建 25 表。"""
    before = _snapshot(query)

    alembic_runner(migrated_database.url, "downgrade", "base")
    assert _business_tables(query) == set(), "downgrade base 后业务表必须清零"
    assert _public_tables(query) == {"alembic_version"}

    alembic_runner(migrated_database.url, "upgrade", migrated_database.target)
    assert _snapshot(query) == before


def _digest_column(query):
    return query("""
        SELECT data_type, character_maximum_length, is_nullable, column_default
        FROM information_schema.columns WHERE table_schema='public'
        AND table_name='sessions' AND column_name='client_request_digest'
    """)


@pytest.mark.parametrize("migration_target", ["0004"], indirect=True)
def test_session_digest_legacy_rows_uniqueness_and_downgrade(migrated_database, query, alembic_runner):
    url = migrated_database.url
    assert _schema_version(query) == "0004" and not _digest_column(query)
    query("""INSERT INTO users (user_id, username, password_hash, role, display_name)
             VALUES ('s1','1','x','student','One'), ('s2','2','x','student','Two'),
                    ('t','3','x','teacher','Teacher')""")
    query("INSERT INTO classes (class_id, name, teacher_id) VALUES ('c','Class','t')")
    query("""INSERT INTO scenarios (scenario_id, code, name, kind, spec_json)
             VALUES ('sc','log_demo','Demo','log_analysis','{}')""")
    query("""INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status)
             VALUES ('a','c','sc','t','active')""")
    query("""INSERT INTO sessions (session_id, student_id, class_id, assignment_id,
                                   scenario_id, scenario_version, attempt_no, status)
             VALUES ('x','s1','c','a','sc',1,1,'active'), ('y','s1','c','a','sc',1,2,'completed'),
                    ('z','s2','c','a','sc',1,1,'active')""")
    legacy = query("SELECT * FROM sessions ORDER BY session_id")
    assert len(legacy) == 3
    for step in range(2):
        alembic_runner(url, "upgrade", "head")
        assert _schema_version(query) == "0005"
        assert _named_indexes(query) == EXPECTED_INDEXES | {_REQUEST_INDEX}
        assert [tuple(row) for row in _digest_column(query)] == [("character varying", 64, "YES", None)]
        assert [dict(r) for r in query("SELECT * FROM sessions ORDER BY session_id")] == [
            dict(row, client_request_digest=None) for row in legacy
        ]
        if step == 0:
            alembic_runner(url, "downgrade", "0004")
            assert _schema_version(query) == "0004"
            assert not _digest_column(query) and _named_indexes(query) == EXPECTED_INDEXES
            assert query("SELECT * FROM sessions ORDER BY session_id") == legacy

    update = "UPDATE sessions SET client_request_digest=$1 WHERE session_id=$2 RETURNING student_id"
    digest = "a" * 64
    assert query(update, digest, "x")[0][0] == "s1"
    with pytest.raises(asyncpg.UniqueViolationError) as error:
        query(update, digest, "y")
    assert error.value.constraint_name == _REQUEST_INDEX
    assert query(update, digest, "z")[0][0] == "s2"
    with pytest.raises(RuntimeError, match="Cannot discard existing session request digests"):
        alembic_runner(url, "downgrade", "0004")
    assert _schema_version(query) == "0005"
    assert _named_indexes(query) == EXPECTED_INDEXES | {_REQUEST_INDEX}
    assert [r[0] for r in query("SELECT client_request_digest FROM sessions ORDER BY session_id")] == [
        digest, None, digest,
    ]
