"""create 25 tables per phase2 §2.2

Revision ID: 0001
Revises:
Create Date: 2026-12-04

严格按 docs/phase2-architecture.md §2.2 完整 DDL 建表（25 张）：
列名/类型/可空/默认值/CHECK/唯一与部分索引/COMMENT 逐字对应，禁止增删。
迁移使用 migrate 独立 DDL 账号执行；逐表 GRANT 由后续授权迁移处理（§2.6）。
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# 以下 DDL 逐字取自 phase2 §2.2（已移除外层 BEGIN/COMMIT，由 Alembic 事务管理）。
_DDL = r"""
-- 1. users（B-07：一次性初始凭据 + 首次登录强制改密）
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    username VARCHAR(64) NOT NULL,
    password_hash TEXT,
    role TEXT NOT NULL,
    display_name VARCHAR(64) NOT NULL,
    email VARCHAR(128),
    student_no VARCHAR(32),
    status TEXT NOT NULL DEFAULT 'active',
    auth_provider TEXT NOT NULL DEFAULT 'local',
    oidc_subject TEXT,
    must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    CONSTRAINT ck_users_role CHECK (role IN ('student','teacher','admin')),
    CONSTRAINT ck_users_status CHECK (status IN ('active','disabled')),
    CONSTRAINT ck_users_auth_provider CHECK (auth_provider IN ('local','oidc')),
    CONSTRAINT ck_users_local_password CHECK (auth_provider <> 'local' OR password_hash IS NOT NULL)
);
CREATE UNIQUE INDEX ux_users_username ON users (username);
CREATE UNIQUE INDEX ux_users_oidc_subject ON users (oidc_subject) WHERE oidc_subject IS NOT NULL;
CREATE UNIQUE INDEX ux_users_student_no ON users (student_no);
CREATE INDEX ix_users_role_status ON users (role, status);
COMMENT ON TABLE users IS '用户与认证主体；本地账号 + OIDC 预留；v1 关闭自助注册';
COMMENT ON COLUMN users.student_no IS '学号；可空唯一；CSV 导入主键，展示为空时降级 username（C-10）';
COMMENT ON COLUMN users.must_change_password IS '一次性初始凭据首次登录必须改密；true 时仅允许 /auth/me 与 /auth/change-password（B-07）';
COMMENT ON COLUMN users.password_hash IS 'Argon2id/bcrypt；local 必填，oidc 可空；初始密码只存哈希';

-- 2. skills
CREATE TABLE skills (
    skill_id TEXT PRIMARY KEY, code VARCHAR(64) NOT NULL, name VARCHAR(64) NOT NULL,
    category VARCHAR(32), description TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ux_skills_code ON skills (code);
CREATE INDEX ix_skills_category ON skills (category);
COMMENT ON TABLE skills IS '技能点字典；Elo 掌握度的测量对象';

-- 3. classes
CREATE TABLE classes (
    class_id TEXT PRIMARY KEY, name VARCHAR(128) NOT NULL,
    teacher_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    term VARCHAR(32), status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ,
    CONSTRAINT ck_classes_status CHECK (status IN ('active','archived'))
);
CREATE INDEX ix_classes_teacher_id ON classes (teacher_id);
CREATE INDEX ix_classes_status ON classes (status);
COMMENT ON TABLE classes IS '班级；教师建班，作业与权重按班隔离';

-- 4. class_members
CREATE TABLE class_members (
    class_id TEXT NOT NULL REFERENCES classes(class_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'active', joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    removed_at TIMESTAMPTZ,
    PRIMARY KEY (class_id, student_id),
    CONSTRAINT ck_class_members_status CHECK (status IN ('active','removed'))
);
CREATE INDEX ix_class_members_student_status ON class_members (student_id, status);
COMMENT ON TABLE class_members IS '班级成员；联合主键，移除用状态而非删除';

-- 5. scenarios
CREATE TABLE scenarios (
    scenario_id TEXT PRIMARY KEY, code VARCHAR(32) NOT NULL, name VARCHAR(128) NOT NULL,
    kind TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, spec_json JSONB NOT NULL,
    image_ref TEXT, status TEXT NOT NULL DEFAULT 'draft', target_skills JSONB,
    created_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ,
    CONSTRAINT ck_scenarios_kind CHECK (kind IN ('web_attack','log_analysis')),
    CONSTRAINT ck_scenarios_status CHECK (status IN ('draft','published','retired')),
    CONSTRAINT ck_scenarios_version CHECK (version >= 1),
    CONSTRAINT ck_scenarios_image CHECK (kind <> 'web_attack' OR image_ref IS NOT NULL)
);
CREATE UNIQUE INDEX ux_scenarios_code_version ON scenarios (code, version);
CREATE INDEX ix_scenarios_kind_status ON scenarios (kind, status);
CREATE INDEX ix_scenarios_created_by ON scenarios (created_by);
CREATE INDEX ix_scenarios_spec_gin ON scenarios USING GIN (spec_json);
COMMENT ON TABLE scenarios IS '场景定义；spec_json 五分区 + runtime + randomization，Schema 见 §2.7';
COMMENT ON COLUMN scenarios.spec_json IS '禁止整包返回；学生仅出 public 裁剪视图；hidden/npc_script/reference_paths/runtime 永不下发';
COMMENT ON COLUMN scenarios.image_ref IS '镜像 digest；log_analysis 为空';

-- 6. weight_configs（Evaluation_Config；A-10：仅 global/class）
CREATE TABLE weight_configs (
    weight_config_id TEXT PRIMARY KEY, scope TEXT NOT NULL,
    class_id TEXT REFERENCES classes(class_id) ON DELETE RESTRICT,
    config_json JSONB NOT NULL, version INTEGER NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE, effective_from TIMESTAMPTZ,
    created_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_weight_configs_scope CHECK (scope IN ('global','class')),
    CONSTRAINT ck_weight_configs_scope_class CHECK (
        (scope = 'class' AND class_id IS NOT NULL) OR (scope <> 'class' AND class_id IS NULL)),
    CONSTRAINT ck_weight_configs_config CHECK (
        (config_json ? 'practical') AND (config_json ? 'innovation') AND (config_json ? 'teamwork') AND (config_json ? 'literacy')
        AND (config_json->>'practical')::numeric BETWEEN 0 AND 1
        AND (config_json->>'innovation')::numeric BETWEEN 0 AND 1
        AND (config_json->>'teamwork')::numeric BETWEEN 0 AND 1
        AND (config_json->>'literacy')::numeric BETWEEN 0 AND 1
        AND abs(((config_json->>'practical')::numeric + (config_json->>'innovation')::numeric
               + (config_json->>'teamwork')::numeric + (config_json->>'literacy')::numeric) - 1.0000) <= 0.0001),
    CONSTRAINT ck_weight_configs_version CHECK (version >= 1)
);
CREATE INDEX ix_weight_configs_scope_class_active ON weight_configs (scope, class_id, is_active);
CREATE INDEX ix_weight_configs_created_by ON weight_configs (created_by);
CREATE UNIQUE INDEX ux_weight_configs_global_active ON weight_configs (scope) WHERE scope = 'global' AND is_active = TRUE;
CREATE UNIQUE INDEX ux_weight_configs_class_version ON weight_configs (class_id, version) WHERE scope = 'class';
CREATE UNIQUE INDEX ux_weight_configs_class_active ON weight_configs (class_id) WHERE scope = 'class' AND is_active = TRUE;
COMMENT ON TABLE weight_configs IS '四维权重配置（Evaluation_Config）；管理员 global、教师 class；v1 无 session 作用域（A-10）';
COMMENT ON COLUMN weight_configs.config_json IS '{"practical":0.5,"innovation":0.2,"teamwork":0.15,"literacy":0.15}；均 0-1 且和=1.0000';
COMMENT ON COLUMN weight_configs.class_id IS 'scope=class 必填；global 为空；解析顺序仅 class > global';

-- 7. assignments
CREATE TABLE assignments (
    assignment_id TEXT PRIMARY KEY,
    class_id TEXT NOT NULL REFERENCES classes(class_id) ON DELETE RESTRICT,
    scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id) ON DELETE RESTRICT,
    assigned_by TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    title VARCHAR(128), start_at TIMESTAMPTZ, due_at TIMESTAMPTZ, grading_deadline TIMESTAMPTZ,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    weight_config_id TEXT REFERENCES weight_configs(weight_config_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'draft', created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_assignments_max_attempts CHECK (max_attempts BETWEEN 1 AND 10),
    CONSTRAINT ck_assignments_status CHECK (status IN ('draft','active','closed')),
    CONSTRAINT ck_assignments_window CHECK (start_at IS NULL OR due_at IS NULL OR start_at < due_at)
);
CREATE INDEX ix_assignments_class_status ON assignments (class_id, status);
CREATE INDEX ix_assignments_scenario_id ON assignments (scenario_id);
CREATE INDEX ix_assignments_due_at ON assignments (due_at);
CREATE INDEX ix_assignments_assigned_by ON assignments (assigned_by);
CREATE INDEX ix_assignments_weight_config_id ON assignments (weight_config_id);
COMMENT ON TABLE assignments IS '按班布置场景；max_attempts 默认 3（Q-14）';
COMMENT ON COLUMN assignments.grading_deadline IS '评定截止；为空时按 due_at+7 天动态计算（grading.deadline_days）';
COMMENT ON COLUMN assignments.weight_config_id IS '保留列；v1 不启用 assignment 级权重覆盖，评估只解析 class > global（A-10）';

-- 8. sessions（C-07 assignment_id 必填；C-05 end_reason；B-04 flag_digest JSONB）
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    class_id TEXT NOT NULL REFERENCES classes(class_id) ON DELETE RESTRICT,
    assignment_id TEXT NOT NULL REFERENCES assignments(assignment_id) ON DELETE RESTRICT,
    scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id) ON DELETE RESTRICT,
    scenario_version INTEGER NOT NULL, attempt_no INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL, end_reason TEXT,
    started_at TIMESTAMPTZ, ended_at TIMESTAMPTZ, last_heartbeat_at TIMESTAMPTZ,
    flag_digest JSONB, score_summary JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_sessions_status CHECK (
        status IN ('provisioning','active','completing','completed','aborted','failed')),
    CONSTRAINT ck_sessions_end_reason CHECK (
        end_reason IS NULL OR end_reason IN ('student_end','give_up','heartbeat_timeout','ttl_expired','sandbox_failed','admin_reap')),
    CONSTRAINT ck_sessions_scenario_version CHECK (scenario_version >= 1),
    CONSTRAINT ck_sessions_attempt_no CHECK (attempt_no >= 1)
);
CREATE INDEX ix_sessions_student_created ON sessions (student_id, created_at DESC);
CREATE INDEX ix_sessions_status ON sessions (status);
CREATE INDEX ix_sessions_assignment_id ON sessions (assignment_id);
CREATE INDEX ix_sessions_class_id ON sessions (class_id);
CREATE INDEX ix_sessions_scenario_id ON sessions (scenario_id);
CREATE UNIQUE INDEX ux_sessions_attempt ON sessions (student_id, assignment_id, attempt_no);
CREATE INDEX ix_sessions_status_heartbeat ON sessions (status, last_heartbeat_at)
    WHERE status IN ('provisioning','active','completing');
COMMENT ON TABLE sessions IS '一次实验尝试；v1 必须绑定 assignment_id，无自由练习（C-07）';
COMMENT ON COLUMN sessions.flag_digest IS '多 flag 摘要 {"flag_id":"sha256hex"}；不存明文；智能体不可见（B-04）';
COMMENT ON COLUMN sessions.end_reason IS '结束原因；give_up/student_end 计消耗，heartbeat/ttl/sandbox_failed 不计（C-05）';
COMMENT ON COLUMN sessions.attempt_no IS '事务内 max+1 分配；唯一冲突返回 409；aborted 不消耗尝试但号仍递增';

-- 9. sandbox_sessions（A-05 每会话网络；C-08 code_exec 行复用）
CREATE TABLE sandbox_sessions (
    sandbox_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    sandbox_kind TEXT NOT NULL DEFAULT 'range',
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id) ON DELETE RESTRICT,
    container_id TEXT, state TEXT NOT NULL, image_ref TEXT NOT NULL,
    network_name TEXT NOT NULL, endpoint_json JSONB,
    lease_expires_at TIMESTAMPTZ, last_heartbeat_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ, destroyed_at TIMESTAMPTZ, error_code VARCHAR(64),
    labels_json JSONB, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_sandbox_sessions_kind CHECK (sandbox_kind IN ('range','code_exec')),
    CONSTRAINT ck_sandbox_sessions_state CHECK (
        state IN ('provisioning','ready','running','stopping','destroyed','failed','orphaned'))
);
CREATE UNIQUE INDEX ux_sandbox_sessions_session_range ON sandbox_sessions (session_id) WHERE sandbox_kind = 'range';
CREATE UNIQUE INDEX ux_sandbox_sessions_session_code_exec ON sandbox_sessions (session_id) WHERE sandbox_kind = 'code_exec';
CREATE UNIQUE INDEX ux_sandbox_sessions_container_id ON sandbox_sessions (container_id);
CREATE INDEX ix_sandbox_sessions_state ON sandbox_sessions (state);
CREATE INDEX ix_sandbox_sessions_lease_expires ON sandbox_sessions (lease_expires_at)
    WHERE state <> 'destroyed' AND lease_expires_at IS NOT NULL;
CREATE INDEX ix_sandbox_sessions_student_id ON sandbox_sessions (student_id);
CREATE INDEX ix_sandbox_sessions_scenario_id ON sandbox_sessions (scenario_id);
COMMENT ON TABLE sandbox_sessions IS '沙箱台账；range 每会话一行，code_exec 每会话一行复用（C-03/C-08）';
COMMENT ON COLUMN sandbox_sessions.network_name IS 'range=range_internal_{sandbox_id}（每会话独立）；code_exec=none（A-05）';
COMMENT ON COLUMN sandbox_sessions.container_id IS 'code_exec 每次执行替换为新容器 ID；行不新增（C-08）';
COMMENT ON COLUMN sandbox_sessions.endpoint_json IS '{"scheme":"ws|http","host":"","port":0,"path":""}，M-02 契约';

-- 10. events
CREATE TABLE events (
    event_id TEXT PRIMARY KEY, seq BIGSERIAL NOT NULL UNIQUE,
    event_type VARCHAR(64) NOT NULL, aggregate_type VARCHAR(32) NOT NULL, aggregate_id TEXT NOT NULL,
    session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    actor_id TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    visibility TEXT NOT NULL, payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_events_visibility CHECK (visibility IN ('student','teacher','admin'))
);
CREATE INDEX ix_events_session_seq ON events (session_id, seq);
CREATE INDEX ix_events_type_created ON events (event_type, created_at);
CREATE INDEX ix_events_aggregate ON events (aggregate_type, aggregate_id);
CREATE INDEX ix_events_actor_id ON events (actor_id);
CREATE INDEX ix_events_payload_gin ON events USING GIN (payload_json);
COMMENT ON TABLE events IS '不可变事件流；先落库再广播；SSE 按 seq 重放；payload schema 见 §3.8';
COMMENT ON COLUMN events.payload_json IS '禁止 flag 明文、hidden 原文、完整 prompt、原始学生输入';

-- 11. agent_tasks
CREATE TABLE agent_tasks (
    task_id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    requester_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    agent_kind TEXT NOT NULL, task_kind VARCHAR(32) NOT NULL, status TEXT NOT NULL,
    priority SMALLINT NOT NULL DEFAULT 5, attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 2, idempotency_key VARCHAR(128) NOT NULL,
    input_json JSONB NOT NULL, output_json JSONB, error_code VARCHAR(64),
    timeout_seconds INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ, finished_at TIMESTAMPTZ,
    CONSTRAINT ck_agent_tasks_agent_kind CHECK (
        agent_kind IN ('profile','tutor','simulation','coder','evaluator','reporter','sandbox')),
    CONSTRAINT ck_agent_tasks_task_kind CHECK (
        task_kind IN ('sandbox_provision','sandbox_destroy','agent_run','report_draft','profile_refresh')),
    CONSTRAINT ck_agent_tasks_status CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
    CONSTRAINT ck_agent_tasks_priority CHECK (priority BETWEEN 0 AND 9),
    CONSTRAINT ck_agent_tasks_attempts CHECK (attempts BETWEEN 0 AND 3),
    CONSTRAINT ck_agent_tasks_timeout CHECK (timeout_seconds > 0)
);
CREATE UNIQUE INDEX ux_agent_tasks_idempotency ON agent_tasks (requester_id, idempotency_key);
CREATE INDEX ix_agent_tasks_queue ON agent_tasks (status, priority, created_at);
CREATE INDEX ix_agent_tasks_session_agent ON agent_tasks (session_id, agent_kind);
CREATE INDEX ix_agent_tasks_status_started ON agent_tasks (status, started_at);
COMMENT ON TABLE agent_tasks IS 'Dispatcher 任务表；默认实现参数见 §5.5（D-06）';
COMMENT ON COLUMN agent_tasks.input_json IS 'M-01 payload；禁止 flag/hidden 原文';

-- 12. llm_calls（A-04：task_id 可空 + session_id）
CREATE TABLE llm_calls (
    call_id TEXT PRIMARY KEY,
    task_id TEXT REFERENCES agent_tasks(task_id) ON DELETE RESTRICT,
    session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    tier TEXT NOT NULL, model TEXT NOT NULL,
    tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0, success BOOLEAN NOT NULL,
    error_code VARCHAR(64), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_llm_calls_tier CHECK (tier IN ('fast','standard','strong')),
    CONSTRAINT ck_llm_calls_tokens CHECK (tokens_in >= 0 AND tokens_out >= 0),
    CONSTRAINT ck_llm_calls_latency CHECK (latency_ms >= 0),
    CONSTRAINT ck_llm_calls_context CHECK (task_id IS NOT NULL OR session_id IS NOT NULL)
);
CREATE INDEX ix_llm_calls_task_id ON llm_calls (task_id);
CREATE INDEX ix_llm_calls_session_created ON llm_calls (session_id, created_at);
CREATE INDEX ix_llm_calls_model_created ON llm_calls (model, created_at);
COMMENT ON TABLE llm_calls IS '每次 LLM 调用记账；同步路径 task_id 空、session_id 必填；预算按 session 聚合';
COMMENT ON COLUMN llm_calls.session_id IS '会话级预算聚合键；无会话系统调用单独限额（A-04/§5.2）';

-- 13. session_contexts（黑板）
CREATE TABLE session_contexts (
    session_id TEXT PRIMARY KEY REFERENCES sessions(session_id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 0, data_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_session_contexts_version CHECK (version >= 0)
);
COMMENT ON TABLE session_contexts IS '会话级黑板；version 乐观锁；按 agent_kind 命名空间写权限（§5.12）';
COMMENT ON COLUMN session_contexts.data_json IS '命名空间根键：session/tutor/simulation/coder/evaluator/reporter/profile；禁止隐藏答案';

-- 14. policy_events
CREATE TABLE policy_events (
    policy_event_id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    stage TEXT NOT NULL, rule_id TEXT NOT NULL, decision TEXT NOT NULL,
    input_digest TEXT NOT NULL, detail_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_policy_events_stage CHECK (stage IN ('pre','post')),
    CONSTRAINT ck_policy_events_decision CHECK (decision IN ('block','mask','allow'))
);
CREATE INDEX ix_policy_events_session_id ON policy_events (session_id);
CREATE INDEX ix_policy_events_student_created ON policy_events (student_id, created_at);
COMMENT ON TABLE policy_events IS 'PolicyGuard/DataSanitizer 留痕；只存摘要；allow 也记录但过程扣分不计';
COMMENT ON COLUMN policy_events.input_digest IS '输入摘要（HMAC/SHA-256），不可逆；不存原文';

-- 15. messages
CREATE TABLE messages (
    message_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    role TEXT NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL, hint_level INTEGER,
    policy_event_id TEXT REFERENCES policy_events(policy_event_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_messages_role CHECK (role IN ('student','tutor','system')),
    CONSTRAINT ck_messages_kind CHECK (kind IN ('normal','hint','refusal','degraded')),
    CONSTRAINT ck_messages_hint_level CHECK (hint_level IS NULL OR hint_level BETWEEN 1 AND 3)
);
CREATE INDEX ix_messages_session_created ON messages (session_id, created_at);
CREATE INDEX ix_messages_policy_event_id ON messages (policy_event_id);
COMMENT ON TABLE messages IS '对话消息；内容禁止 hidden/flag 原文';

-- 16. sim_runs（A-07：log_analysis 提交复用此表）
CREATE TABLE sim_runs (
    sim_run_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id) ON DELETE RESTRICT,
    seed TEXT NOT NULL, state_json JSONB NOT NULL, status TEXT NOT NULL DEFAULT 'running',
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(), ended_at TIMESTAMPTZ,
    CONSTRAINT ck_sim_runs_status CHECK (status IN ('running','won','lost','timeout','submitted'))
);
CREATE INDEX ix_sim_runs_session_id ON sim_runs (session_id);
CREATE INDEX ix_sim_runs_scenario_id ON sim_runs (scenario_id);
COMMENT ON TABLE sim_runs IS 'web_attack 推演运行；log_analysis 每次会话一行承载提交（A-07）';
COMMENT ON COLUMN sim_runs.seed IS '随机化种子；log_analysis 用于数据集噪声，per student/session 不同';
COMMENT ON COLUMN sim_runs.state_json IS 'web: 推演状态；log: {dataset_id,randomization_seed,submission{version,items},submitted_at}；禁止整包下发';

-- 17. sim_steps
CREATE TABLE sim_steps (
    step_id TEXT PRIMARY KEY, sim_run_id TEXT NOT NULL REFERENCES sim_runs(sim_run_id) ON DELETE RESTRICT,
    step_no INTEGER NOT NULL, actor TEXT NOT NULL, action_id TEXT NOT NULL,
    result_json JSONB, score_delta NUMERIC(6,2), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_sim_steps_actor CHECK (actor IN ('student','npc')),
    CONSTRAINT ck_sim_steps_step_no CHECK (step_no >= 1)
);
CREATE UNIQUE INDEX ux_sim_steps_run_step ON sim_steps (sim_run_id, step_no);
COMMENT ON TABLE sim_steps IS '推演步骤；学生可见结果按 visibility 裁剪；log_analysis 不使用';

-- 18. code_artifacts
CREATE TABLE code_artifacts (
    artifact_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    purpose TEXT NOT NULL, language TEXT NOT NULL, status TEXT NOT NULL, code_text TEXT NOT NULL,
    check_json JSONB, exec_json JSONB,
    parent_artifact_id TEXT REFERENCES code_artifacts(artifact_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_code_artifacts_purpose CHECK (purpose IN ('log_parse','detection_rule','hardening_config','sim_helper','analysis_script')),
    CONSTRAINT ck_code_artifacts_language CHECK (language IN ('python','bash','yaml')),
    CONSTRAINT ck_code_artifacts_status CHECK (status IN ('draft','checked','rejected','executed','exec_failed'))
);
CREATE INDEX ix_code_artifacts_session_id ON code_artifacts (session_id);
CREATE INDEX ix_code_artifacts_student_id ON code_artifacts (student_id);
CREATE INDEX ix_code_artifacts_parent ON code_artifacts (parent_artifact_id);
COMMENT ON TABLE code_artifacts IS '代码产物；DB status 在 API 映射 artifact_status；仅 active 会话可创建（C-08）';

-- 19. learning_signals（A-03：dedupe_key 幂等）
CREATE TABLE learning_signals (
    signal_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    kind TEXT NOT NULL, payload_json JSONB NOT NULL,
    dedupe_key VARCHAR(160), processed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_learning_signals_kind CHECK (
        kind IN ('question_topic','hint_used','sim_outcome','code_check','flag_capture'))
);
CREATE INDEX ix_learning_signals_student_processed ON learning_signals (student_id, processed);
CREATE INDEX ix_learning_signals_session_id ON learning_signals (session_id);
CREATE UNIQUE INDEX ux_learning_signals_dedupe ON learning_signals (dedupe_key) WHERE dedupe_key IS NOT NULL;
COMMENT ON TABLE learning_signals IS '学习信号；profile 消费后 processed；dedupe_key={session_id}:{skill_id}:elo 防重复加分';
COMMENT ON COLUMN learning_signals.dedupe_key IS 'Elo 幂等键；同 session+skill 至多一次更新（A-03/§5.10）';

-- 20. evaluations（遗漏-04：practical 可空 + missing_evidence；A-11 语义）
CREATE TABLE evaluations (
    evaluation_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    evaluator_teacher_id TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    status TEXT NOT NULL, practical_score NUMERIC(5,2),
    process_penalty NUMERIC(5,2) NOT NULL DEFAULT 0,
    innovation_score NUMERIC(5,2), teamwork_score NUMERIC(5,2), literacy_score NUMERIC(5,2),
    weighted_total NUMERIC(5,2),
    weight_config_id TEXT NOT NULL REFERENCES weight_configs(weight_config_id) ON DELETE RESTRICT,
    weights_snapshot JSONB NOT NULL, comment_text TEXT, evidence_refs JSONB,
    version INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at TIMESTAMPTZ,
    CONSTRAINT ck_evaluations_status CHECK (
        status IN ('auto_draft','missing_evidence','teacher_reviewed','confirmed','archived')),
    CONSTRAINT ck_evaluations_scores CHECK (
        (practical_score IS NULL OR practical_score BETWEEN 0 AND 100)
        AND process_penalty BETWEEN 0 AND 20
        AND (innovation_score IS NULL OR innovation_score BETWEEN 0 AND 100)
        AND (teamwork_score IS NULL OR teamwork_score BETWEEN 0 AND 100)
        AND (literacy_score IS NULL OR literacy_score BETWEEN 0 AND 100)
        AND (weighted_total IS NULL OR weighted_total BETWEEN 0 AND 100)
        AND (status <> 'missing_evidence' OR practical_score IS NULL)),
    CONSTRAINT ck_evaluations_version CHECK (version >= 1)
);
CREATE UNIQUE INDEX ux_evaluations_session_id ON evaluations (session_id);
CREATE INDEX ix_evaluations_student_created ON evaluations (student_id, created_at DESC);
CREATE INDEX ix_evaluations_status ON evaluations (status);
CREATE INDEX ix_evaluations_teacher_id ON evaluations (evaluator_teacher_id);
CREATE INDEX ix_evaluations_weight_config_id ON evaluations (weight_config_id);
COMMENT ON TABLE evaluations IS '评估；实战分确定性计算；practical 可为 NULL 表示无法计算，绝不按 0 分（遗漏-04）';
COMMENT ON COLUMN evaluations.process_penalty IS '过程规范自动建议分，仅 evaluator 自动路径写入；教师不覆盖此列（A-11）';
COMMENT ON COLUMN evaluations.teamwork_score IS '教师确认后的最终团队协作分（已自行考虑过程扣分；系统不二次扣）';
COMMENT ON COLUMN evaluations.evidence_refs IS '{"event_ids":[],"sim_step_ids":[],"artifact_ids":[],"message_ids":[],"missing_items":[],"formula_version":"v1"}；API evidence_refs 展平 event_ids，missing_evidence 取 missing_items（§5.9.5）';
COMMENT ON COLUMN evaluations.status IS 'missing_evidence=证据缺失转教师复核；不得 LLM 补证据';

-- 21. evaluation_revisions（C-04：一次复评；A-11：每次改分留痕）
CREATE TABLE evaluation_revisions (
    revision_id TEXT PRIMARY KEY,
    evaluation_id TEXT NOT NULL REFERENCES evaluations(evaluation_id) ON DELETE RESTRICT,
    teacher_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    revision_kind TEXT NOT NULL, old_scores_json JSONB NOT NULL, new_scores_json JSONB NOT NULL,
    reason TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_evaluation_revisions_kind CHECK (
        revision_kind IN ('initial_review','score_adjustment','re_review'))
);
CREATE INDEX ix_evaluation_revisions_evaluation ON evaluation_revisions (evaluation_id);
CREATE INDEX ix_evaluation_revisions_teacher ON evaluation_revisions (teacher_id);
COMMENT ON TABLE evaluation_revisions IS '评估变更历史；re_review 至多一条，服务层据此拒绝第二次复评（C-04）';

-- 22. reports
CREATE TABLE reports (
    report_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE RESTRICT,
    evaluation_id TEXT NOT NULL REFERENCES evaluations(evaluation_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL, markdown_text TEXT,
    sections_json JSONB, student_notes TEXT, teacher_comment TEXT, archived_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_reports_status CHECK (status IN ('draft','student_confirmed','teacher_reviewed','archived')),
    CONSTRAINT ck_reports_version CHECK (version >= 1)
);
CREATE UNIQUE INDEX ux_reports_session_version ON reports (session_id, version);
CREATE INDEX ix_reports_student_status ON reports (student_id, status);
CREATE INDEX ix_reports_status ON reports (status);
CREATE INDEX ix_reports_evaluation_id ON reports (evaluation_id);
COMMENT ON TABLE reports IS '报告版本；session_id+version 唯一；API 字段名 report_status';

-- 23. skill_mastery
CREATE TABLE skill_mastery (
    mastery_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    skill_id TEXT NOT NULL REFERENCES skills(skill_id) ON DELETE RESTRICT,
    elo NUMERIC(7,2) NOT NULL DEFAULT 1500.00, level TEXT NOT NULL DEFAULT 'novice',
    attempts INTEGER NOT NULL DEFAULT 0, successes INTEGER NOT NULL DEFAULT 0,
    hint_assisted_count INTEGER NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_skill_mastery_level CHECK (level IN ('novice','beginner','intermediate','advanced','expert')),
    CONSTRAINT ck_skill_mastery_elo CHECK (elo >= 0),
    CONSTRAINT ck_skill_mastery_counts CHECK (attempts >= 0 AND successes >= 0 AND hint_assisted_count >= 0)
);
CREATE UNIQUE INDEX ux_skill_mastery_student_skill ON skill_mastery (student_id, skill_id);
CREATE INDEX ix_skill_mastery_skill_id ON skill_mastery (skill_id);
CREATE INDEX ix_skill_mastery_student_elo ON skill_mastery (student_id, elo);
COMMENT ON TABLE skill_mastery IS 'Elo 掌握度；提示解出降权；profile 幂等更新（A-03）';

-- 24. system_config（A-02/A-03/C-15/C-16：参数禁写死）
CREATE TABLE system_config (
    config_key TEXT PRIMARY KEY, config_json JSONB NOT NULL,
    updated_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_system_config_key CHECK (config_key ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$')
);
CREATE INDEX ix_system_config_updated_by ON system_config (updated_by);
COMMENT ON TABLE system_config IS '全局配置：配额/TTL/公式系数/Elo/预算/限流等；ConfigService 热加载；生效语义见 §5.13';
COMMENT ON COLUMN system_config.config_json IS '按 config_key 的结构；变更写 system.config_updated 事件；种子见 §2.3.2';
COMMENT ON COLUMN system_config.updated_by IS '最后修改管理员；system.config_updated 事件的 updated_by 同源';

-- 25. terminal_tickets（B-03/S-08：一次性原子消费）
CREATE TABLE terminal_tickets (
    ticket_id TEXT PRIMARY KEY,
    sandbox_id TEXT NOT NULL REFERENCES sandbox_sessions(sandbox_id) ON DELETE RESTRICT,
    student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    scope TEXT NOT NULL DEFAULT 'sandbox:terminal',
    expires_at TIMESTAMPTZ NOT NULL, consumed_at TIMESTAMPTZ,
    consumed_by_ip INET, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_terminal_tickets_scope CHECK (scope IN ('sandbox:terminal')),
    CONSTRAINT ck_terminal_tickets_expires CHECK (expires_at > created_at),
    CONSTRAINT ck_terminal_tickets_consumed CHECK (consumed_at IS NULL OR consumed_at >= created_at)
);
CREATE INDEX ix_terminal_tickets_sandbox ON terminal_tickets (sandbox_id);
CREATE INDEX ix_terminal_tickets_student ON terminal_tickets (student_id);
CREATE INDEX ix_terminal_tickets_expires ON terminal_tickets (expires_at) WHERE consumed_at IS NULL;
COMMENT ON TABLE terminal_tickets IS '终端票据台账；首次校验原子 UPDATE consumed_at；60s TTL；访问日志脱敏（B-03/S-08）';
COMMENT ON COLUMN terminal_tickets.scope IS 'v1 仅 sandbox:terminal；票据绑定 sandbox_id+student_id+exp';
COMMENT ON COLUMN terminal_tickets.consumed_at IS '一次性消费时间；非空即不可再用；SM 以 UPDATE ... WHERE consumed_at IS NULL 原子消费';
COMMENT ON COLUMN terminal_tickets.consumed_by_ip IS '消费方 IP，仅审计；不在学生可见事件/日志中回显';
"""


def _split_statements(script: str) -> list[str]:
    """按分号拆分 DDL，跳过单引号字符串内部的分号；保持语句原文顺序。"""
    statements: list[str] = []
    buf: list[str] = []
    in_single_quote = False
    for char in script:
        if char == "'":
            in_single_quote = not in_single_quote
        if char == ";" and not in_single_quote:
            statement = "".join(buf).strip()
            if statement:
                statements.append(statement)
            buf = []
        else:
            buf.append(char)
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


# 逆依赖顺序删除（downgrade）
_TABLES_IN_DROP_ORDER = (
    "terminal_tickets",
    "system_config",
    "skill_mastery",
    "reports",
    "evaluation_revisions",
    "evaluations",
    "learning_signals",
    "code_artifacts",
    "sim_steps",
    "sim_runs",
    "messages",
    "policy_events",
    "session_contexts",
    "llm_calls",
    "agent_tasks",
    "events",
    "sandbox_sessions",
    "sessions",
    "assignments",
    "weight_configs",
    "scenarios",
    "class_members",
    "classes",
    "skills",
    "users",
)


def upgrade() -> None:
    bind = op.get_bind()
    for statement in _split_statements(_DDL):
        # exec_driver_sql：避免 SQLAlchemy text() 把 COMMENT 中 JSON 的 ":0.5" 当成绑定参数
        bind.exec_driver_sql(statement)


def downgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES_IN_DROP_ORDER:
        bind.exec_driver_sql(f"DROP TABLE IF EXISTS {table}")
