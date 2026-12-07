"""grant per-table privileges to service roles per phase2 v1.6 section 2.6

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07

phase2 v1.6 §2.6 矩阵（R-014/R-017）：
- 25 张表 × 4 个业务角色 = 100 格；58 格授权（api 25 / worker 22 /
  llm_gateway 3 / sandbox_manager 8），42 个 `-` 格逐格显式撤销；
- `W` = 仅 INSERT；`R+W` = SELECT+INSERT；`RW` = SELECT+INSERT+UPDATE+DELETE；
- 每条语句单表单条字面量，供契约审计 C-18 静态解析（禁止多表逗号合并）；
- `events_seq_seq` 授予有 events INSERT 权限的 api/worker/sandbox_manager；
- `cyberlab_migrate` 为表 owner（DDL），本迁移不向其授予 DML。
downgrade 撤销本迁移授予的表/序列/schema USAGE；不恢复 PUBLIC、不 DROP 角色/表。
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # schema：PUBLIC 全撤销，仅四个业务角色可 USAGE（不可 CREATE，DDL 归 migrate）。
    op.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public TO cyberlab_api")
    op.execute("GRANT USAGE ON SCHEMA public TO cyberlab_worker")
    op.execute("GRANT USAGE ON SCHEMA public TO cyberlab_llm_gateway")
    op.execute("GRANT USAGE ON SCHEMA public TO cyberlab_sandbox_manager")

    # api：25 表
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE skills TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE classes TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE class_members TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE scenarios TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE weight_configs TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE assignments TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sessions TO cyberlab_api")
    op.execute("GRANT SELECT ON TABLE sandbox_sessions TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT ON TABLE events TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE agent_tasks TO cyberlab_api")
    op.execute("GRANT SELECT ON TABLE llm_calls TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE session_contexts TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE policy_events TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE messages TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sim_runs TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sim_steps TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE code_artifacts TO cyberlab_api")
    op.execute("GRANT INSERT ON TABLE learning_signals TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE evaluations TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT ON TABLE evaluation_revisions TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE reports TO cyberlab_api")
    op.execute("GRANT SELECT ON TABLE skill_mastery TO cyberlab_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE system_config TO cyberlab_api")
    op.execute("GRANT INSERT ON TABLE terminal_tickets TO cyberlab_api")

    # worker：22 表
    op.execute("GRANT SELECT ON TABLE users TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE skills TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE classes TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE class_members TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE scenarios TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE weight_configs TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE assignments TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sessions TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE sandbox_sessions TO cyberlab_worker")
    op.execute("GRANT INSERT ON TABLE events TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE agent_tasks TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE session_contexts TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE policy_events TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE messages TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sim_runs TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sim_steps TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE code_artifacts TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE learning_signals TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE evaluations TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE reports TO cyberlab_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE skill_mastery TO cyberlab_worker")
    op.execute("GRANT SELECT ON TABLE system_config TO cyberlab_worker")

    # llm_gateway：3 表
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE llm_calls TO cyberlab_llm_gateway")
    op.execute("GRANT INSERT ON TABLE policy_events TO cyberlab_llm_gateway")
    op.execute("GRANT SELECT ON TABLE system_config TO cyberlab_llm_gateway")

    # sandbox_manager：8 表
    op.execute("GRANT SELECT ON TABLE users TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT ON TABLE class_members TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT ON TABLE scenarios TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT ON TABLE sessions TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE sandbox_sessions TO cyberlab_sandbox_manager")
    op.execute("GRANT INSERT ON TABLE events TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT ON TABLE system_config TO cyberlab_sandbox_manager")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE terminal_tickets TO cyberlab_sandbox_manager")

    # 42 个 `-` 格：逐格显式撤销（防御预存越权；C-18 不解析 REVOKE）。
    op.execute("REVOKE ALL ON TABLE llm_calls FROM cyberlab_worker")
    op.execute("REVOKE ALL ON TABLE evaluation_revisions FROM cyberlab_worker")
    op.execute("REVOKE ALL ON TABLE terminal_tickets FROM cyberlab_worker")
    op.execute("REVOKE ALL ON TABLE users FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE skills FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE classes FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE class_members FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE scenarios FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE weight_configs FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE assignments FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE sessions FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE sandbox_sessions FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE events FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE agent_tasks FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE session_contexts FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE messages FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE sim_runs FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE sim_steps FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE code_artifacts FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE learning_signals FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE evaluations FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE evaluation_revisions FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE reports FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE skill_mastery FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE terminal_tickets FROM cyberlab_llm_gateway")
    op.execute("REVOKE ALL ON TABLE skills FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE classes FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE weight_configs FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE assignments FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE agent_tasks FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE llm_calls FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE session_contexts FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE policy_events FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE messages FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE sim_runs FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE sim_steps FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE code_artifacts FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE learning_signals FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE evaluations FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE evaluation_revisions FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE reports FROM cyberlab_sandbox_manager")
    op.execute("REVOKE ALL ON TABLE skill_mastery FROM cyberlab_sandbox_manager")

    # events.seq BIGSERIAL：仅授予有 events INSERT 权限的三个角色（migrate 为 owner）。
    op.execute("GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_api")
    op.execute("GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_worker")
    op.execute("GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_sandbox_manager")


def downgrade() -> None:
    # 撤销序列与 schema USAGE。
    op.execute("REVOKE USAGE, SELECT ON SEQUENCE events_seq_seq FROM cyberlab_api")
    op.execute("REVOKE USAGE, SELECT ON SEQUENCE events_seq_seq FROM cyberlab_worker")
    op.execute("REVOKE USAGE, SELECT ON SEQUENCE events_seq_seq FROM cyberlab_sandbox_manager")
    op.execute("REVOKE USAGE ON SCHEMA public FROM cyberlab_api")
    op.execute("REVOKE USAGE ON SCHEMA public FROM cyberlab_worker")
    op.execute("REVOKE USAGE ON SCHEMA public FROM cyberlab_llm_gateway")
    op.execute("REVOKE USAGE ON SCHEMA public FROM cyberlab_sandbox_manager")

    # 逐格反向撤销 58 条表级授权（与 upgrade 的权限集一一对应）。
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE users FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE skills FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE classes FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE class_members FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE scenarios FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE weight_configs FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE assignments FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sessions FROM cyberlab_api")
    op.execute("REVOKE SELECT ON TABLE sandbox_sessions FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT ON TABLE events FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE agent_tasks FROM cyberlab_api")
    op.execute("REVOKE SELECT ON TABLE llm_calls FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE session_contexts FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE policy_events FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE messages FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sim_runs FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sim_steps FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE code_artifacts FROM cyberlab_api")
    op.execute("REVOKE INSERT ON TABLE learning_signals FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE evaluations FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT ON TABLE evaluation_revisions FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE reports FROM cyberlab_api")
    op.execute("REVOKE SELECT ON TABLE skill_mastery FROM cyberlab_api")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE system_config FROM cyberlab_api")
    op.execute("REVOKE INSERT ON TABLE terminal_tickets FROM cyberlab_api")
    op.execute("REVOKE SELECT ON TABLE users FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE skills FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE classes FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE class_members FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE scenarios FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE weight_configs FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE assignments FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sessions FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE sandbox_sessions FROM cyberlab_worker")
    op.execute("REVOKE INSERT ON TABLE events FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE agent_tasks FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE session_contexts FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE policy_events FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE messages FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sim_runs FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sim_steps FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE code_artifacts FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE learning_signals FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE evaluations FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE reports FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE skill_mastery FROM cyberlab_worker")
    op.execute("REVOKE SELECT ON TABLE system_config FROM cyberlab_worker")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE llm_calls FROM cyberlab_llm_gateway")
    op.execute("REVOKE INSERT ON TABLE policy_events FROM cyberlab_llm_gateway")
    op.execute("REVOKE SELECT ON TABLE system_config FROM cyberlab_llm_gateway")
    op.execute("REVOKE SELECT ON TABLE users FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT ON TABLE class_members FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT ON TABLE scenarios FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT ON TABLE sessions FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE sandbox_sessions FROM cyberlab_sandbox_manager")
    op.execute("REVOKE INSERT ON TABLE events FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT ON TABLE system_config FROM cyberlab_sandbox_manager")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE terminal_tickets FROM cyberlab_sandbox_manager")
