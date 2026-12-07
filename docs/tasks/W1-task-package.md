# W1 任务包（草案，待用户审阅）

> 基线：phase2 v1.5 · governance v1.4 · R-012/R-013/R-014 · R-015（前端依赖，W6）。状态：**草案，未进入 Preflight**（2026-12-07）。

## 0. 范围与非范围

**W1 交付**：auth 三路由（login/me/change-password，含登录限流）、ConfigService 读 + LISTEN 热加载、repositories、events（types/store/bus）、0003_grants。

**非范围（W2+）**：`/admin/system-config` GET/PUT、ConfigService update/emit、SSE/WS、沙箱、智能体、前端。

## 1. 全局约束

- 单任务 diff（含测试）**≤600 行**；超限拆分。
- 每任务交付三件套；审计差分 PASS 不下降，NI→PASS 与 §9 预期一致。
- 测试、审计、锁文件生成**一律 Python 3.12**；3.14 禁用于这三类。本机 `py -3.12` 当前未安装（BLOCKED，见 §10）。
- 依赖不新增：`argon2-cffi`、`PyJWT` 已在锁文件（T-001）。
- 覆盖率：`domain/auth` ≥90%，后端整体 ≥80%（R-009）。
- 迁移测试库隔离按 R-008；GRANT 测试按 R-014。

## 2. 任务拆分

| ID | 任务 | 允许改动路径 | 必需测试 | 预期 NI→PASS | 依赖 | 预估 diff |
|---|---|---|---|---|---|---|
| W1-T01（试点） | login → `/auth/me` 最小链路 | `backend/src/cyberlab/api/{deps,middleware,v1}/**`、`domain/auth/**`、`common/db/repositories/**`、`common/config/**`（仅读两键）、`backend/tests/**` | unit：Argon2/JWT/dummy hash；contract：LoginRequest/LoginResponse/UserView 与路由；integration：PG 登录成功/失败/禁用/me | C-07、C-13、C-15（以实测为准） | 无 | ≤600 |
| W1-T02 | change-password + 密码策略 + `PASSWORD_CHANGE_REQUIRED` | `domain/auth/**`、`api/v1/auth/**`、`api/deps/**`、`backend/tests/**` | unit：旧密码错误 401 `INVALID_CREDENTIALS`、新密码 422 `INVALID_PASSWORD`；contract：模型；integration：改密后 must_change_password=false | 无新增（C-13 保持 PASS） | T01 | ≤300 |
| W1-T03 | events types/store/bus | `backend/src/cyberlab/events/**`、`backend/tests/**` | unit：49 EventType/payload/visibility；integration：insert + 提交后 `pg_notify('cyberlab_events', seq)` | 无（C-21 仍 NI，除非出现业务发射点） | T01 | ≤400 |
| W1-T04 | ConfigService 读 + LISTEN 热加载 | `common/config/**`（或 `domain/config/**`）、`backend/tests/**` | unit：41 键类型化读取；integration：LISTEN 重载 + 1s 轮询兜底；非法配置 fail-fast | 无（C-19 已 PASS） | T01、T03 | ≤350 |
| W1-T05 | repositories：users/system_config/events | `common/db/repositories/**`、`backend/tests/**` | unit：接口契约；integration：真实 PG CRUD；不自行 commit | 无 | 无 | ≤400 |
| W1-T06 | 登录限流 5/min/用户名+IP | `api/middleware/**` 或 `domain/auth/**`、`backend/tests/**` | unit：滑动窗口；contract：429 `RATE_LIMITED` + `Retry-After`；integration：超限不查库/不跑 Argon2 | 无 | T01、T04 | ≤250 |
| W1-T07 | `0003_grants` + 角色夹具 + 负向权限测试 | `backend/alembic/versions/0003_*.py`、`backend/tests/**` | integration：25 表逐条 GRANT、schema USAGE、REVOKE PUBLIC、`events_seq_seq`；负向：api 不能 DDL、矩阵外写被拒 | C-18（仅“无多授权”） | 无 | ≤400 |
| W1-A01（audit/*） | C-19 扩展校验 §5.13 表 | `scripts/contract_audit.py`、`tests/contract/**` | `--self-test` 正反夹具（§5.13 键集与 §2.3.2 不一致须 FAIL） | C-19 强化 | phase2 v1.5 | 独立 PR |
| W1-A02（audit/*） | C-18“少授权”检测 | `scripts/contract_audit.py`、`tests/contract/**` | `--self-test`：缺一条 GRANT 须 FAIL；多授权仍 FAIL | C-18 强化 | W1-T07 | 独立 PR |

> W1-A01/A02 属 audit 角色，不在 builder 白名单；与 W1 代码分开 PR。

## 3. W1-T01 试点细节（最小链路）

- 模型：`LoginRequest`（username 1-64、password 1-128）、`LoginResponse`（access_token/token_type='bearer'/expires_in/must_change_password/user）、`UserView`（phase2 §3.5 L1525、L1411-L1413 字段与可空性）。
- 密码：Argon2id 校验；**账号不存在也执行 dummy Argon2 校验**抹平时序；登录失败一律 401 `INVALID_CREDENTIALS`，不区分不存在/密码错误/禁用但密码错误；403 `USER_DISABLED` 仅在密码校验通过后返回。
- JWT：HS256；claims `sub=user_id`、`role`（仅展示）、`exp`、`jti`；有效期读 `auth.jwt_expires_seconds`；过期 401 `TOKEN_EXPIRED`；密钥 `CYBERLAB_JWT_KEY`（env）→ `/run/secrets/jwt_key`（file），缺失 fail-fast，无默认值。
- `/auth/me`：每请求回查 DB `users.status`/`users.role`；授权只用 DB 角色；禁用 403 `USER_DISABLED`；`must_change_password=true` 时仅放行 `/auth/me`、`/auth/change-password`。
- 统一 `ApiError` 信封 + 异常处理器（C-15）；错误码只用 §3.2 已登记码。
- 配置读取：T01 仅读 `auth.jwt_expires_seconds`、`auth.password_min_length`（直接读 system_config）；完整 ConfigService/LISTEN 在 T04。
- 测试：unit（哈希/JWT/dummy hash 被调用）、contract（模型字段与路由）、integration（真实 PG，成功/失败/禁用/me）。
- 预期：C-07 NI→PASS（新增模型与 §3.5 一致）、C-13 NI→PASS（错误码均已登记）、C-15 NI→PASS（信封+处理器）；**C-01 仍 NI**（其余路由未实现）。

## 4. W1-T02 细节

- 旧密码错误 401 `INVALID_CREDENTIALS`；新密码不满足 `auth.password_min_length` → 422 `INVALID_PASSWORD`。
- Pydantic `new_password` 契约下限 8；配置值更大时按配置，更小时以 8 为准（P2 假设，见 §10）。
- 成功后 `must_change_password=false`，重签/失效策略按 phase2（无 refresh/黑名单）。
- 依赖注入统一执行 `PASSWORD_CHANGE_REQUIRED` 拦截（403）。

## 5. W1-T03 细节

- EventType 49 类与 payload（§3.8）；payload 表示用 TypedDict/dataclass（P2 决定），不得含 flag/hidden/原文。
- store：写 `events` 表（10 字段 + visibility），先落库；bus：提交后 `pg_notify('cyberlab_events', seq)`；消费者 LISTEN + seq 重放 + 1s 轮询兜底（T04 复用）。
- 本任务不新增业务发射点；C-21 预期仍 NI。

## 6. W1-T04 细节

- 启动读 `system_config` 41 键；类型化 getter；按 §5.13 `effect_scope` 使用（W1 消费的 `auth.*`/`rate_limit.*` 均为 `immediate`）。
- LISTEN 通道与刷新：P2 决定为 LISTEN `cyberlab_events` + 按 seq 查 `system.config_updated` 后刷新 + 1s 轮询兜底；不实现 update/emit（W2）。
- 非法/缺失配置：缺失键 fail-fast；类型不符 fail-fast；不写代码默认值绕过种子。

## 7. W1-T05 细节

- async SQLAlchemy 2.0 + asyncpg；仓储接收调用方注入的 `AsyncSession`，**不自行 commit**；状态变更与事件同事务（§2.5）。
- 接口用 `Protocol`；W1 实现 users/system_config/events；agents/* 只依赖接口。

## 8. W1-T06 细节

- 进程内滑动窗口；键 `username+IP`；阈值 `rate_limit.login_per_minute`/`rate_limit.window_seconds`；超限 429 `RATE_LIMITED` + `Retry-After`。
- 在 DB 查询与 Argon2 之前判定；IP 只信任 Nginx 注入的客户端地址，不直接采信客户端 XFF；不宣称账号锁定。

## 9. W1-T07 细节与审计预期

- `0003_grants` 覆盖 §2.6 全 25 表；**逐表单条 GRANT**；`GRANT USAGE ON SCHEMA public`；`REVOKE ALL ON SCHEMA public FROM PUBLIC`；`GRANT USAGE, SELECT ON SEQUENCE events_seq_seq` 给 api/worker/sandbox_manager；migrate 为 owner。
- 测试夹具以管理连接创建 5 角色；负向：api 不能 DDL、矩阵外写被拒；不得用超管/migrate DSN 宣称可运行。
- 预期：C-18 NI→PASS，但仅证明“无多授权”；“少授权”由 W1-A02 补齐，完成前不得宣称矩阵完整。

**审计预期汇总（以实测为准）**：T01 后 PASS 13→16（C-07/C-13/C-15），NI 15→12；T07 后 PASS 16→17（C-18），NI 12→11。C-01/C-21/C-25/C-26 仍 NI，不得宣称 PASS。

## 10. 待确认/假设（P2）与 BLOCKED

1. **BLOCKED**：本机未安装 Python 3.12（`py -3.12` 不存在），无法按要求创建 3.12 venv；需安装或改用 Docker `python:3.12`。
2. JWT 密钥路径：`CYBERLAB_JWT_KEY` env → `/run/secrets/jwt_key`；需 ops 在 `.env.example`/compose 登记（builder 不可写）。
3. 密码有效下限 = max(8, `auth.password_min_length`)。
4. ConfigService LISTEN 通道/兜底：`cyberlab_events` + seq 查询 + 1s 轮询。
5. events payload 形态：TypedDict/dataclass（不新增 Pydantic 契约类）。
6. 分域 90% 覆盖率落地：conftest 用 coverage API 断言 `domain/auth` ≥90%，不改 pytest.ini 门禁值。

## 11. 验收与流程

- 每任务：builder 三件套 → 主 Claude 重跑门禁 → code-reviewer 独立审查（auth 专项）。
- 试点 T01 完成后先复盘上下文成本与任务粒度，再继续 T02。
- 本任务包经用户批准后，才进入各任务的 Preflight（A 步）。
