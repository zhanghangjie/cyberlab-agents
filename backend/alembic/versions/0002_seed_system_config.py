"""seed default weight config and 41 system_config rows

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04

phase2 §2.3.1 默认权重行（WHERE NOT EXISTS + 固定主键 ON CONFLICT DO NOTHING）
phase2 §2.3.2 全部 41 条 system_config 种子（逐条 INSERT ... ON CONFLICT DO NOTHING）
参数禁止在应用代码写死；重复执行幂等（§2.3/§2.4）。
downgrade 仅删除未被管理员改动（config_json 仍等于种子值）的行。
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_DEFAULT_WEIGHT_ID = "wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z"
_DEFAULT_WEIGHT_JSON = (
    '{"practical":0.5000,"innovation":0.2000,"teamwork":0.1500,"literacy":0.1500}'
)

# §2.3.1：仅当无 active global 权重行时插入；同时以固定主键做冲突兜底，
# 避免该 ID 已存在（例如历史切换后重新执行迁移）时的主键冲突。
_DEFAULT_WEIGHT_SQL = f"""
INSERT INTO weight_configs (
    weight_config_id, scope, class_id, config_json, version, is_active, effective_from, created_by, created_at
)
SELECT '{_DEFAULT_WEIGHT_ID}', 'global', NULL,
       '{_DEFAULT_WEIGHT_JSON}'::jsonb,
       1, TRUE, now(), NULL, now()
WHERE NOT EXISTS (SELECT 1 FROM weight_configs WHERE scope = 'global' AND is_active = TRUE)
ON CONFLICT (weight_config_id) DO NOTHING
"""

# §2.3.2 全部 41 条（顺序与文档一致；值逐字取自文档）
_SYSTEM_CONFIG_SEEDS: tuple[tuple[str, str], ...] = (
    # 评分公式（A-02 / S-02 / S-03 / S-04 / S-18）
    ("evaluation.web_weights", '{"flag":0.40,"alignment":0.40,"engagement":0.20}'),
    ("evaluation.log_weights", '{"suspicious_source":0.3333,"timeline":0.3333,"remediation":0.3334}'),
    (
        "evaluation.engagement",
        '{"artifact_weight":0.5,"dialogue_weight":0.5,"artifact_target":2,'
        '"dialogue_target":5,"artifact_bonus":0.5,"executed_credit":1.0}',
    ),
    ("evaluation.process_penalty", '{"block_weight":5,"mask_weight":2,"cap":20}'),
    ("evaluation.log_match", '{"timeline_tolerance_seconds":60}'),
    ("evaluation.min_available_components", "2"),
    # Elo（A-03）
    ("elo.k_factor", "32"),
    ("elo.hint_multiplier", "0.5"),
    ("elo.initial", "1500.0"),
    ("elo.level_thresholds", "[1300,1500,1700,1900]"),
    # 场景默认（S-05）
    ("scenario.default_difficulty_elo", "1500"),
    # 会话/沙箱/配额（C-15 / C-16）
    ("session.max_active_per_student", "2"),
    ("sandbox.start_timeout_seconds", "120"),
    ("sandbox.lease_ttl_seconds", "3600"),
    ("sandbox.lease_max_seconds", "14400"),
    ("sandbox.heartbeat_grace_seconds", "180"),
    ("sandbox.reconcile_interval_seconds", "60"),
    ("sandbox.default_limits", '{"cpu_cores":1.0,"memory_mb":512,"pids_limit":256}'),
    ("quota.max_range_per_student", "1"),
    ("quota.max_code_exec_per_student", "1"),
    ("quota.max_host_sandboxes", "20"),
    # LLM 预算/熔断/路由（A-04 / Q-09 / B-09）
    ("llm.token_budget_per_session", "10000"),
    ("llm.soft_threshold_ratio", "0.8"),
    ("llm.circuit_breaker", '{"failures":5,"window_seconds":60}'),
    ("llm.tier_map", '{"fast":"flash","standard":"flash","strong":"pro"}'),
    # 认证（B-07/B-08）
    ("auth.jwt_expires_seconds", "28800"),
    ("auth.password_min_length", "8"),
    # 对话伴学（C-14）
    ("tutor.hint_cooldown_seconds", "90"),
    ("tutor.hint_max_level", "3"),
    ("tutor.recent_messages", "12"),
    # 终端/代理（B-03/A-06/S-17）
    ("terminal.ticket_ttl_seconds", "60"),
    ("range.cookie_ttl_seconds", "1800"),
    ("range.body_limit_bytes", "10485760"),
    ("range.upstream_timeout_seconds", "30"),
    # 评定/导入（Q-04/C-10）
    ("grading.deadline_days", "7"),
    ("csv.import_max_rows", "500"),
    # 限流（B-09/C-16）
    ("rate_limit.window_seconds", "60"),
    ("rate_limit.login_per_minute", "5"),
    ("rate_limit.flag_per_minute", "10"),
    ("rate_limit.tutor_per_minute", "20"),
    ("rate_limit.code_per_minute", "5"),
)

assert len(_SYSTEM_CONFIG_SEEDS) == 41, "§2.3.2 必须为 41 条 system_config 种子"


def upgrade() -> None:
    # §2.3.1 默认权重行（仅当无 active global 行时插入）
    # exec_driver_sql：权重 JSON 中的 ":0.5000" 不能被 SQLAlchemy text() 当作绑定参数
    op.get_bind().exec_driver_sql(_DEFAULT_WEIGHT_SQL)

    # §2.3.2 逐条 INSERT ... ON CONFLICT DO NOTHING
    insert_stmt = sa.text(
        "INSERT INTO system_config (config_key, config_json) "
        "VALUES (:config_key, CAST(:config_json AS jsonb)) "
        "ON CONFLICT (config_key) DO NOTHING"
    )
    for config_key, config_json in _SYSTEM_CONFIG_SEEDS:
        op.execute(insert_stmt.bindparams(config_key=config_key, config_json=config_json))


def downgrade() -> None:
    # 种子回滚只清理"仍等于种子值"的行；管理员改过的配置保留，避免 downgrade 丢数据。
    delete_config = sa.text(
        "DELETE FROM system_config "
        "WHERE config_key = :config_key AND config_json = CAST(:config_json AS jsonb)"
    )
    for config_key, config_json in _SYSTEM_CONFIG_SEEDS:
        op.execute(
            delete_config.bindparams(config_key=config_key, config_json=config_json)
        )
    op.execute(
        sa.text(
            "DELETE FROM weight_configs "
            "WHERE weight_config_id = :weight_config_id "
            "AND config_json = CAST(:config_json AS jsonb)"
        ).bindparams(
            weight_config_id=_DEFAULT_WEIGHT_ID,
            config_json=_DEFAULT_WEIGHT_JSON,
        )
    )
