# W1 任务包（修订版，待用户审阅）

> 基线：phase2 v1.7 · governance v1.4 · R-012/R-013/R-014 · R-015（前端依赖，W6）· R-016（测试/审计/锁文件统一 3.12）· R-017（W/events 权限收窄）· R-021（用户名纯数字规则，取代 R-020 username 变体部分）。状态：**修订草案，未进入 Preflight**（2026-12-08）。

## 0. 范围与非范围

**W1 交付**：0003_grants（试点）、repositories（users/system_config/events）、auth 三路由（login/me/change-password，含登录限流）、ConfigService 读 + LISTEN、可选 events 模块、bootstrap 管理员工具。

**非范围（W2+）**：`/admin/system-config` GET/PUT、ConfigService update/emit、SSE/WS、沙箱、智能体、前端、`/admin/users` 管理路由。

## 1. 全局约束

- **diff 预算定义**：单任务 `git diff --stat` 的增删行数（含生产代码与测试），**不含 lockfile**（W1 预期无 lockfile 变更；若需变更，单独依赖 PR，不计入任务预算）与生成物；上限 600 行。
- 测试、审计、锁文件生成一律 **Python 3.12**（`.venv` 已建，`py -3.12` = 3.12.10）；3.14 不得用于这三类用途。
- 依赖不新增：`argon2-cffi`、`PyJWT` 已在锁文件。
- 覆盖率：`domain/auth` ≥90%，后端整体 ≥80%（R-009）。
- 迁移测试库隔离按 R-008；GRANT 测试按 R-014。
- 应用连接串：`CYBERLAB_DATABASE_URL` 指向 **cyberlab_api**；迁移连接串指向 **cyberlab_migrate**。当前 compose/Dockerfile 未接线，见 §6 OPS-W1-01。
- 41 个配置键种子位于 `backend/alembic/versions/0002_seed_system_config.py`（C-19 PASS 41/41）；T04 必须与 §5.13 41 行规范表逐键核对。

## 2. 任务顺序（用户指定）

| 顺序 | 任务 | 说明 |
|---|---|---|
| 1 | **W1-T07**（试点） | 0003_grants + 角色夹具 + 负向权限测试 |
| 2 | W1-T05 | repositories：users/system_config/events |
| 3 | W1-T01 | login → `/auth/me` 最小链路 |
| 4 | W1-T04 | ConfigService 读 + LISTEN |
| 5 | W1-T06 | 登录限流 |
| 5b | W1-T01d | 安全评审收口：F1 commit 时机 + F10 负向测试（R-034；T02 前） |
| 6 | W1-T02 | change-password + 密码策略 |
| 6b | W1-T06b | 限流加固：F2 Argon2 线程池/聚合桶 + F3 per-IP 上限 + F12 IP 规范化（R-034 D3；T02 后、T09/部署前） |
| 7 | W1-T03（条件） | events types/store/bus；Preflight 依据 phase2 是否要求 T01/T02/T06 发事件决定 |
| 8 | W1-T09 | bootstrap 管理员工具（不新增 API） |
| — | W1-A01/A02 | audit 任务，T07 之后串行；不得与 builder 同时写盘 |
| — | W1-T08 | OpenAPI 导出与提交校验；**W3 任务，不在 W1** |

> R-025/R-026 顺序覆盖：T04 拆为 T04a（W1）→ T04c（W1 加固）→ A03 → T01 Preflight（含会商）→ T01 → T06 → T02 → T09；T04b 推迟 W2，且必须排在 W2 admin PUT / `system.config_updated` 发射任务之前；A01/A02 另排。均串行，不并发写盘。

**T03 规则**：若 phase2 §3.8 无 T01/T02/T06 所需事件（当前检索无 auth/login 事件），则 T03 推迟到 W2；**不得写 W1 内无人调用的代码**。若 Preflight 发现必须发事件，则 T03 提前到 T01 之后并在任务包中补充发射点。

## 3. 任务明细

### W1-T07（试点）0003_grants + 角色夹具 + 负向权限测试

- **depends_on**：无（试点）。
- **允许修改**：`backend/alembic/versions/0003_grants.py`、`backend/tests/conftest.py`、`backend/tests/test_grants.py`、`backend/tests/test_migrations.py`（仅迁移夹具所需改动）。
- **禁止修改**：`backend/src/cyberlab/**`（本任务不写应用代码）、其他迁移、`docs/**`、`scripts/**`、`.github/**`、`.claude/**`、`docker/**`、`config/**`。
- **新增测试名**：
  - `backend/tests/test_grants.py::test_all_25_tables_granted`
  - `::test_schema_usage_and_revoke_public`
  - `::test_events_sequence_granted`
  - `::test_api_cannot_ddl`
  - `::test_out_of_matrix_write_denied`
  - `::test_migrate_role_can_run_alembic`
  - `::test_downgrade_revokes_grants`
  - `::test_matrix_permissions_against_information_schema`
  - `::test_positive_allowed_operations`
  - `::test_negative_denied_operations`
  - `::test_downgrade_revokes_and_reupgrade`
  - 说明：`test_matrix_permissions_against_information_schema` 解析 v1.6 §2.6 期望权限集并与 information_schema/角色实际权限逐格比对（多授/少授均 FAIL；覆盖 schema USAGE、表与序列权限）；`test_positive_allowed_operations` 验证允许读写且 `cyberlab_migrate` 可跑 Alembic；`test_negative_denied_operations` 验证矩阵外 UPDATE/DELETE/DDL 被拒；`test_downgrade_revokes_and_reupgrade` 验证撤销后可重新 upgrade。
- **内容**：按 phase2 v1.6 §2.6 逐格；`W=INSERT`（learning_signals/terminal_tickets 的 api 写权限仅 INSERT）、`evaluation_revisions`×api=`R+W`、`events`=api `R+W`/worker `W`/SM `W`；全 25 表逐表单条 GRANT（合计 58 条：api 25/worker 22/llm_gateway 3/SM 8）；`GRANT USAGE ON SCHEMA public`；`REVOKE ALL ON SCHEMA public FROM PUBLIC`；`events_seq_seq` 给 api/worker/sandbox_manager（`USAGE, SELECT`）；migrate 为 owner；42 个 `-` 格逐格显式 `REVOKE ALL ON TABLE ... FROM ...`；downgrade 反向撤销。
- **测试夹具（R-017）**：管理连接建 5 角色（属性同 `docker/postgres/init.sql`：LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS）→ 建临时库并 `ALTER SCHEMA public OWNER TO cyberlab_migrate` → 用 **migrate DSN** 跑 Alembic（至 0003）→ 各业务角色用**真实服务 DSN** 验证；不得用超管/migrate 连接验证业务权限；临时库用管理连接清理（R-008）；`test_migrations.py` 版本断言 0002→0003。
- **预期审计**：C-18 NI→PASS（仅“无多授权”）；PASS 13→14，NI 15→14。
- **安全验收**：见 §5 T07。
- **diff 预算**：≤600（v1.6 增补数据驱动矩阵、正/负向与降级重建测试及夹具后重估）；若预计超 600 行，按 W1-T01「超限拆分」规则拆分（T07a=0003_grants+夹具 / T07b=矩阵与正负向测试），不得硬塞。

### W1-T05 repositories：users/system_config/events

- **depends_on**：W1-T07（真实服务角色可连）。
- **允许修改**：`backend/src/cyberlab/common/db/repositories/**`、`backend/tests/unit/test_repository_contracts.py`、`backend/tests/integration/test_repositories_pg.py`。
- **禁止修改**：`domain/**`、`api/**`、`events/**`、`common/config/**`、迁移、其余受保护路径。
- **新增测试名**：
  - `test_repository_contracts.py::test_users_repository_interface`
  - `::test_system_config_repository_interface`
  - `::test_events_repository_interface`
  - `test_repositories_pg.py::test_users_crud_no_implicit_commit`
  - `::test_system_config_read`
  - `::test_events_insert_visibility`
- **内容**：async SQLAlchemy + asyncpg；仓储接收调用方注入 `AsyncSession`，不自行 commit；users/system_config/events 最小 CRUD；接口用 Protocol；应用测试用 `cyberlab_api` DSN。
- **预期审计**：无变化。
- **diff 预算**：≤400。

### W1-T01 login → `/auth/me` 最小链路

- **depends_on**：W1-T05、W1-T07。
- **允许修改**：`backend/src/cyberlab/api/deps.py`、`api/middleware/**`、`api/v1/auth.py`、`domain/auth/**`、`backend/src/cyberlab/main_api.py`（仅 auth router 挂载、R-029 约束 9 的 lifespan 追加；其他不得改；main_api 净增行数按 R-030 与 T00a 合计 ≤5 行，T01b 不重复实现 T00a；T01a 授权见下方 R-032 拆分小节）、`backend/tests/unit/test_auth_*.py`、`backend/tests/contract/test_auth_models.py`、`backend/tests/integration/test_auth_api.py`。
- **禁止修改**：`/admin/**`、events/config 服务（T03/T04）、其他 domain、迁移、受保护路径。
- **新增测试名**：
  - `test_auth_password.py::test_argon2_verify`
  - `::test_dummy_hash_for_unknown_user`
  - `test_auth_jwt.py::test_hs256_claims`
  - `::test_reject_none_alg`
  - `::test_expired_token`
  - `test_auth_models.py::test_login_models_match_phase2`
  - `test_auth_api.py::test_login_success`
  - `::test_login_wrong_password_401_uniform`
  - `::test_login_invalid_format_uniform_401`
  - `::test_failed_login_log_masks_username`
  - `::test_login_disabled_403_after_password`
  - `::test_me_uses_db_role`
  - `::test_password_change_required_blocks_others`
  - `::test_logs_do_not_contain_password_or_token`
  - 注：GAP-01 `test_lifespan_injection` 已按 R-026 提前到 T04c，不在 T01 重复。
- **内容**：LoginRequest/LoginResponse/UserView；Argon2id；dummy hash；用户名纯数字规则（R-021）：登录输入字母/空/超 15 位一律按账号不存在处理（dummy Argon2 + 统一 401 `INVALID_CREDENTIALS`），`LoginRequest.username` 不在请求层做长度/pattern 校验；JWT HS256（sub/role/exp/jti）；`auth.jwt_expires_seconds`；每请求 DB 回查 status/role；`must_change_password=true` 仅放行 me/change-password；统一 ApiError 信封。
- **超限拆分**：若预计 >600 行，先做 **W1-T00a**（独立于 T01 先做；R-030）：`ApiError` 模型 + 异常处理器 + 中间件（允许 `api/schemas/errors.py`、`api/middleware/**`、`backend/src/cyberlab/main_api.py` 仅用于 `add_exception_handler` 注册、相应测试），预期 C-15 NI→PASS；T01 不再重复。R-030 的 main_api 净增 ≤5 行按 T00a+T01 合计计算；T01 不重复实现 T00a。不得硬塞。
- **预期审计**：C-07/C-13 NI→PASS；若 T00a 已做，C-15 在 T00a 转 PASS；C-01 仍 NI。
- **安全验收**：见 §5 T01。
- **diff 预算**：≤600（不含 T00a）。

#### T01 执行约束（R-029，2026-12-08 用户批准；新会话按此执行）

**预算与纪律**
- Preflight + 会商 ≤150k tokens、工具约 ≤30；达到 80% 停下报告，超出须用户批准。
- 主 Agent 在调用提示中提供必读章节原文摘录（≤200 行，带 file:line）；builder 不自行大范围搜索 phase2；摘录不足时列章节请求，由主 Agent 补入。
- 疑问先自查（贴证据）→ 会商：只召 architect + security-code-reviewer；requirements-analyst 仅在 US 歧义时加入。只读、只找证据，不产生新决策；任一方“沉默/冲突/不确定”或引用不一致即升级用户，不得以多数意见补缺口。
- 新会话只读 CLAUDE.md、PROGRESS.md、本任务包与本 T01 小节，不依赖对话记忆。

**T01 已定约束（不得重新讨论，只核对落实）**
1. 范围：POST /auth/login、GET /auth/me、统一 ApiError、JWT、Argon2 校验、每请求回查、请求级会话生命周期（T01 负责 commit/rollback，仓储只 flush）。依赖 T05（users 仓储）与 T04a/T04c（ConfigService 读路径）；auth.* 一律经 ConfigService，不直接读 SystemConfigRepository。
2. 登录：任何不符合用户名的输入、账号不存在、密码错误，一律 dummy Argon2 + 统一 401 `INVALID_CREDENTIALS`；403 `USER_DISABLED` 仅在用户名与密码均正确后返回。
3. JWT：仅 HS256，解码显式 `algorithms`，拒绝 none，校验 exp；密钥来自环境变量、≥32 字节，启动校验，缺失/过短/示例占位值拒绝启动；claims 按 phase2 §0.1（sub/role/exp/jti）；无刷新、无撤销，登出=客户端丢弃；TTL 用 `auth.jwt_expires_seconds`（默认 28800，§2.3.2）；改密后旧令牌至 exp 前仍有效，属已接受残余风险。
4. Argon2：argon2-cffi 默认参数写成模块常量，不进 system_config；dummy 哈希用同一参数启动时生成；时序测试不断言墙钟，改为结构性测试（未知用户必然调用一次 verify）。
5. 每请求回查 DB `users.status` 与 `users.role`，不信令牌内字段；禁用立即失效。
6. `PASSWORD_CHANGE_REQUIRED`：除 `/auth/me`、`/auth/change-password` 外一律 403（phase2 §5.14 L2722）；T01 不实现 logout。T01 测试只测 `/auth/me` 放行、其他现有路由 403；守卫 allow-list 单测含 `/auth/change-password`；change-password 完整路由测试留 T02（R-030）。
7. 响应一律显式 Pydantic 模型（R-004）；ORM 不进路由层；`password_hash` 不进响应/日志；日志不含密码/令牌；失败登录用户名脱敏按 governance §5.3，无明确规定则 P1 上报。
8. 测试：`test_logs_do_not_contain_password_or_token`（覆盖 `DuplicateUsernameError` 异常链）、请求级会话含 update 后 rollback 数据库无变化、统一 401 各输入、禁用账号、none 算法、过期令牌、PASSWORD_CHANGE_REQUIRED 拦截；使用真实服务角色；夹具用户名一律数字字符串（如 `0000000001`）。
9. main_api lifespan 在现有结构上追加，不重写；`test_lifespan_injection` 必须保持通过。
10. 依赖 PyJWT、argon2-cffi 已锁定，不得新增；核对并记录许可证。
11. `last_login_at` 与提交：仅在密码校验通过且 `status=active` 后更新，与登录事务同事务提交；密码错误、403 `USER_DISABLED`、`/auth/me` 均不更新。请求级 commit/rollback 落点 `api/deps.py`；异常 rollback，成功 commit，失败路径不得提交半写状态（R-030）。

**Preflight 输出（≤40 行）**
1. 任务理解与已确认事实（带 file:line）；读取清单（file:line + 估算行数）。
2. 疑问表（编号/问题/自查证据/为何仍不确定/级别/建议），至少核查：auth.* 配置键清单与取值来源；令牌声明；PASSWORD_CHANGE_REQUIRED 精确范围；请求级会话与 commit/rollback 落点；ApiError 形态与中间件边界；/auth/me 响应字段；失败日志用户名处理；是否先拆 T00a。
3. 按文件行数估算与分阶段方案：每阶段行数上限与验收，总预算 ≤600；超限先提出拆分，不得先写后拆。
4. 建议 Execute token 预算：用 T04a/T04c 每 diff 行 1,526/1,765 tokens 作校准并说明依据；不得用机械合并 62% 外推到 T01。
5. 本轮 Preflight/会商实际用量：各代理模型、tokens、工具调用、耗时。
6. 预期审计变化：C-07/C-13/C-15 等 NI→PASS 预测，及 C-01/C-24 是否受影响。

**完成与停点**
- 会商记录必须完整自包含（疑问原文、各方答复与逐字引用、机械判定过程），供用户转外部专家评审。
- 完成 Preflight + 会商后停止，等用户批准后才进入 Execute。

#### T01 拆分（R-032，2026-12-08 用户批准）

**T01a（先做）：R-031 五项前置**
- 目标 ≤150 行、硬上限 200；80%（120 行）停下报告。
- 允许修改：`backend/src/cyberlab/api/middleware/**`、`backend/src/cyberlab/main_api.py`（仅：import 改为 `install_error_handlers`；T00a 两行 `add_exception_handler` 重构为一行 `install_error_handlers(application)`，净 −1；`FastAPI(..., debug=False)` 同行 0 增）、`backend/tests/unit/test_api_errors.py`、`backend/tests/unit/test_error_handlers.py`。
- 内容：
  1. `HTTPException`、`RequestValidationError` 统一为 ApiError 信封；404/422 必须有；422 不得回显密码等原始 `input`。
  2. `details` 白名单：仅 `field`/`reason`/`retry_after`，值限 str/int/bool/None；其他键丢弃；禁止嵌套、原始请求输入、密码/token。
  3. 日志断言测试：422/未处理异常路径日志不含原始 input/密码/token。
  4. `FastAPI(..., debug=False)` 守卫；测试 `create_app().debug is False`。
- 验收：上述测试通过；C-15 保持 PASS；main_api 净增按 T00a+T01a+T01b 合计 ≤5。
- 预算：≤150 行；Execute token 按 T04a/T04c 每 diff 行校准，80% 停。

**T01b（T01a 合并后）：login → `/auth/me` 主体**
- 沿用上方 W1-T01 范围、约束、测试名与 diff ≤600；main_api 仅 auth router import+include（+2），不重复 T01a 的错误处理器/debug 改动。
- T01b Execute 前不再重复确认（R-032）。

#### T01d 安全评审收口：F1 + F10（R-034，2026-12-09 用户批准）

- **depends_on**：T01c（df7c665）；T06/T01c 已合并。
- **允许修改**：`backend/src/cyberlab/api/deps.py`（仅 `get_db_session` 依赖注入写法）、`backend/src/cyberlab/api/v1/auth.py`（仅 login 的 `Depends(get_db_session...)` 写法）、`backend/tests/unit/test_auth_jwt.py`、`backend/tests/integration/test_auth_api.py`。
- **禁止修改**：`main_api.py`、`api/middleware/**`、其他路由、迁移、docs、审计脚本、既有测试期望值。
- **F1（major）**：`api/v1/auth.py:37`、`api/deps.py:41` 改为 `Depends(get_db_session, scope="function")`，使 commit 在响应发出前完成；commit 抛错时返回 500 `INTERNAL_ERROR`（errors.py:86-90），响应体不得含 `access_token`。不改 `get_db_session` 的 commit/rollback 语义。
- **F10（minor，8 类）新增测试名**：
  - `test_auth_jwt.py::test_reject_wrong_signature`（另一密钥签发的合法结构 token）
  - `::test_reject_tampered_payload`（改动 payload 后原签名失效）
  - `::test_reject_missing_required_claim`（参数化 exp/sub/role 缺失）
  - `::test_reject_empty_sub`
  - `::test_reject_non_string_role`
  - `test_auth_api.py::test_me_deleted_user_401`
  - `::test_me_missing_authorization_401`
  - `::test_login_commit_failure_returns_500_without_token`
  - `::test_lifespan_bad_jwt_key_fails_startup`（monkeypatch 为过短/占位密钥；在 `ConfigService.start` 前抛 `JwtKeyError`，不连 DB；main_api.py:27）
- **实现约束**：commit 失败注入方式为 P2，由 builder 取最小实现（monkeypatch 会话工厂或 `commit`），不得为测试在生产代码加开关；坏密钥 lifespan 测试不得依赖数据库。
- **预算**：≤150 行（Preflight 估算 ≈82：deps 2、jwt 测试 ≈35、api 测试 ≈45）；80% 停点 120；单阶段调用；Preflight 须给按文件估算；超预算先拆，不得先写后拆。
- **验收**：新增测试全绿；既有 83 passed 不下降；覆盖率不低于既定门槛（`domain/auth` ≥90%，整体 ≥80%）；`contract_audit.py --mode dev` 仍 17/0/11、C-01 NI 81（不预期 NI→PASS，不得为此改脚本/期望）；security-code-reviewer 审查无 blocker/major。
- **允许技能**：`superpowers:verification-before-completion`、`superpowers:systematic-debugging`、`agent-skills:test-driven-development`；`agent-skills:security-auditor` 仅只读代理。池外禁用。

### W1-T04 ConfigService 读 + LISTEN

> R-025 已拆分：本节保留历史范围，执行以 T04a/T04b 为准；T04a 合并后、T04b 合并前不得宣称 ConfigService 完成。

- **depends_on**：W1-T05、W1-T01（T01 可先直读配置，本任务集中化）。
- **允许修改**：`backend/src/cyberlab/common/config/**`、`backend/tests/unit/test_config_service.py`、`backend/tests/integration/test_config_listen.py`、`backend/src/cyberlab/main_api.py`（仅 R-024 最小 lifespan 接线，≤30 行）。
- **禁止修改**：admin 路由、ConfigService update/emit（W2）、`main_api.py` 中 lifespan 之外的改动、其他模块、受保护路径。
- **新增测试名**：
  - `test_config_service.py::test_load_41_keys`
  - `::test_missing_key_fail_fast`
  - `::test_type_mismatch_fail_fast`
  - `::test_41_keys_match_phase2_table`
  - `test_config_listen.py::test_listen_reload`
  - `::test_polling_fallback`
  - `::test_reload_invalid_keeps_last_good`
  - `::test_stop_cancels_listener`
  - `::test_lifespan_injection`
- **内容**：启动读 0002 种子的 41 键；类型化 getter；LISTEN `cyberlab_events` + seq 查 `system.config_updated` 后刷新 + 1s 轮询兜底；不实现 update/emit；与 §5.13 41 行表逐键核对；接口/失败语义/`CONFIG_SPEC`/LISTEN 细节按 R-024 执行。
- **预期审计**：C-19 保持 PASS（更强核对在 T04 测试中）。
- **diff 预算**：≤350；80%（280 行）自检，超出立即停下拆分。

### W1-T04a ConfigService 核心（R-025）

- **depends_on**：W1-T05。
- **允许修改**：`backend/src/cyberlab/common/config/**`、`backend/src/cyberlab/main_api.py`（仅 R-024 最小 lifespan 接线，≤30 行）、`backend/tests/unit/test_config_service.py`。
- **禁止修改**：LISTEN/游标/轮询/重连代码、`test_config_listen.py`、admin 路由、ConfigService update/emit（W2）、其他模块、受保护路径。
- **新增测试名**：`test_config_service.py` 5 个单元测试（原 4 个 + `::test_getters_and_snapshot`）。
- **内容**：`CONFIG_SPEC`（按 0002 字面量）、启动整表校验、同步 getter/`snapshot`、`start/stop` 单次加载、main_api 最小 lifespan 接线；`C-24` 修复为先 `app = create_app()` 再 `@app.get("/healthz")` 恢复装饰器注册。
- **预期审计**：**14 PASS / 0 FAIL / 14 NI，exit 0，C-24 PASS**；C-19 保持 PASS。
- **diff 预算**：目标 ≤300，硬上限 350；按 R-025 过程控制，每完成一个文件 `git diff --stat`，累计 80%（240 行）立即停下报告。

### W1-T04b ConfigService LISTEN（R-025；W2 执行，R-026）

- **depends_on**：W1-T04a；W2 执行，必须排在 W2 admin PUT / `system.config_updated` 发射任务之前；W1 不执行。
- **允许修改**：`backend/src/cyberlab/common/config/**`、`backend/tests/unit/test_config_service.py`、`backend/tests/integration/test_config_listen.py`。
- **禁止修改**：`main_api.py`、admin 路由、ConfigService update/emit（W2）、其他模块、受保护路径。
- **新增测试名**：`test_config_listen.py::test_listen_reload`、`::test_polling_fallback`、`::test_stop_cancels_listener`、`::test_reconnect_reloads`，以及 `test_config_service.py::test_reload_invalid_keeps_last_good`。
- **内容**：独立 asyncpg `LISTEN cyberlab_events`；LISTEN→max(seq) 游标→加载；通知或 1s 轮询查 `seq > 游标` 且 `type='system.config_updated'` 后全量重载；断线退避重连且重连后全量重载；stop 取消任务并关连接；热加载失败保留上一份有效快照，仅记键名。
- **必修 GAP-T04c-02**：`_connect` 在 `set_type_codec` 失败时关闭连接并抛出；补负向测试；修正 `start()` docstring 过宽表述（“异常路径仍关闭连接”）。
- **预期审计**：C-19 保持 PASS；C-24 保持 PASS（不动 main_api）。
- **diff 预算**：≤350；按 R-025 过程控制，80%（280 行）自检，超出立即停下拆分。

### W1-T04c ConfigService 加固（R-026）

- **depends_on**：W1-T04a；串行，排在 A03 之前。
- **允许修改**：`backend/src/cyberlab/common/config/**`、`backend/src/cyberlab/main_api.py`（净增 ≤15 行）、`backend/tests/unit/test_config_service.py`。
- **禁止修改**：LISTEN/轮询/重连（T04b）、admin 路由、ConfigService update/emit（W2）、其他模块、受保护路径。
- **测试**：启动期额外键报 ConfigError；`start()` 部分失败清理连接；`test_lifespan_injection`（create_app 注入 fake，进入 lifespan 断言 start/stop 与启动失败路径）；私有化 `config_value_matches` 后同步测试。
- **内容**：a 启动期 DB 出现 `CONFIG_SPEC` 之外的键→抛 `ConfigError`（漂移检测，信息仅含键名）；运行期行为留 T04b（忽略并记日志）；b `start()` 部分失败清理连接/后台任务（try/finally）；c `config_value_matches` 私有化；d main_api 文档与实现一致；e GAP-01 从 T01 提前到本任务。
- **预期审计**：14 PASS / 0 FAIL / 14 NI，C-24 PASS，C-19 PASS。
- **diff 预算**：≤120；80%（96 行）过程自检，超出立即停下拆分；适用机械任务合并 Preflight/Execute。

### A03a 路由解析器核心（audit/，R-028）

- **顺序**：T04c 已合并；T01 Preflight 之前；audit/ 分支；audit-maintainer 执行，builder 不得执行；串行，不与其他写盘并发。
- **允许修改**：`scripts/contract_audit.py`、`tests/contract/**`（仅审计/契约测试）；不得改 docs/业务码/CI/依赖。
- **阶段 A（≤220 行，80%=176）**：核心 AST 扫描（装饰器、`add_api_route`、`APIRouter(prefix=…)`、`include_router`、多层前缀、路径参数、不可解析注册显式报告）+ C-01 集成 + C-01 夹具。
- **阶段 B（≤130 行，80%=104）**：C-24 重接线 + C-24 夹具 + “代码有、§3.3 未登记→C-01 FAIL 且 FAIL 优先于 NI”夹具。
- **总预算**：硬上限 350，目标 ≤335；若阶段 A 超 220，C-24 优先，C-01 次要夹具移 A03b。每阶段结束由主 Agent 运行 `git diff --stat` 校验后才能进入下一阶段。
- **内容**：从 `audit/r027-route-parser-full`（bf7b250）取 hunk 拆出；拆完重跑 `--self-test`/`--mode dev`，确认 A03a 单独成立；不得放宽既有判定、不得改期望值、不新增依赖。
- **验收**：self-test 全 PASS、`--mode dev` exit 0、审计前后对比（预期 14 PASS / 0 FAIL / 14 NI，C-24 PASS）；PR 附输出与 C-01/C-02/C-24 预测。
- **A03b 依赖**：跨模块 import（C-26）与 WS 路由检测推迟到“第二个 router、第一个 agents 代码或第一个 WS 路由合并之前”；A03b 完成前不得删除 full 备份分支。R-030 仅豁免 T01 本次 auth router 挂载，T01 新增 import 方向由 security-code-reviewer 人工核对。

### A03b 跨模块/WS 路由解析（audit/，R-028，推迟）

- **depends_on**：A03a；必须在第二个 router、第一个 agents 代码或第一个 WS 路由合并之前完成（以最早者为准）；R-030 仅豁免 T01 本次 auth router 挂载，T01 新增 import 方向由 security-code-reviewer 人工核对。
- **内容**：跨模块 import 路由解析（C-26）与 WS 路由检测；从 `audit/r027-route-parser-full` 取剩余 hunk；不得回退 A03a。
- **预算/验收**：Preflight 后定预算；80% 过程控制；audit-maintainer 执行、code-reviewer 复审、用户手动合并。

### W1-T06 登录限流

- **depends_on**：W1-T01、W1-T04。
- **允许修改**：`backend/src/cyberlab/api/middleware/rate_limit.py`（或 `domain/auth/rate_limit.py`）、`backend/src/cyberlab/api/v1/auth.py`（仅 import + 在 login 的 DB/Argon2 前调用限流器，≤6 行；不得改登录业务逻辑）、`backend/tests/unit/test_rate_limit.py`、`backend/tests/contract/test_login_rate_limit.py`、`backend/tests/integration/test_login_rate_limit.py`。
- **禁止修改**：其他路由、ConfigService update、受保护路径。
- **新增测试名**：
  - `test_rate_limit.py::test_sliding_window`
  - `test_login_rate_limit.py::test_429_retry_after`
  - `::test_rate_limit_before_db_and_argon2`
  - `::test_429_does_not_leak_account_existence`
  - `::test_trusted_proxy_ip_only`
  - `::test_rate_limit_logs_mask_username`
- **内容**：5/min/用户名+IP；进程内滑动窗口；429 `RATE_LIMITED` + `Retry-After`；在 DB 查询/Argon2 之前判定；IP 只读 `X-Real-IP`（忽略 `X-Forwarded-For`）；缺失/非法头按 `unknown` 单桶，不退回客户端可控头；Nginx（web）必须覆写 `X-Real-IP: $remote_addr`，API 不对外发布；Nginx 配置为部署前 ops 前置（R-033）。
- **安全验收**：见 §5 T06。
- **diff 预算**：≤260（R-033 一次性；估算 251；目标 250，不构成先例）。

### W1-T02 change-password + 密码策略

- **depends_on**：W1-T01、W1-T04、W1-T01d（#51）；phase2 v1.9（R-034）已合并。
- **允许修改**：`domain/auth/**`、`api/v1/auth.py`、`api/deps.py`、`api/middleware/rate_limit.py`（仅新增 change-password 限流调用/key；不改 login 既有键语义）、`backend/tests/unit/test_change_password.py`、`backend/tests/integration/test_change_password_api.py`、`backend/tests/unit/test_auth_jwt.py`（仅 pwd claim 相关：claims 集合 4→5、`create_access_token` 调用补 `password_hash`、同步断言）、`backend/tests/integration/test_auth_api.py`（仅 pwd claim 相关：claims 集合 4→5、构造调用补 `password_hash`）。
- **禁止修改**：admin 路由、其他 domain、迁移、受保护路径、`rate_limit.py` 的 login 限流逻辑；不得删除/弱化既有测试，不得改审计期望（R-034⑦）。
- **R-034 D2（`pwd` 指纹）**：按 phase2 v1.9 §0.1——登录签发 `pwd` = HMAC-SHA256(`CYBERLAB_JWT_KEY`, `password_hash`) 前 16 hex；`get_current_user` 每请求与 DB `password_hash` 比对，缺失/不匹配 401 `UNAUTHENTICATED`（不新增错误码）；OIDC 空哈希跳过；改密后旧 token 立即失效；`PasswordChangeResponse` 不发新 token，客户端重新登录。
- **R-034 D4（改密限流）**：在旧密码 Argon2 校验前调用；key `("change-password", user_id)`（用户全局），复用 `rate_limit.login_per_minute`/`window_seconds`（5/60），不新增配置键；超限 429 `RATE_LIMITED` + `Retry-After`。
- **新增测试名**（在既有 3 个之外；既有文件更新已由 R-034⑦ 批准）：
  - `test_change_password.py::test_old_password_wrong_401`
  - `::test_new_password_policy_422`
  - `::test_rate_limit_429_retry_after`
  - `::test_rate_limit_before_old_password_argon2`
  - `::test_rate_limit_not_bypassed_by_ip_change`
  - `::test_pwd_claim_bound_to_password_hash`
  - `test_change_password_api.py::test_change_password_clears_flag`
  - `::test_must_change_password_flow_end_to_end`
  - `::test_change_password_short_password_422`
  - `::test_change_password_invalidates_old_token_401`
  - `::test_new_password_login_succeeds_old_password_fails`
  - `::test_me_token_without_pwd_claim_401`
- **内容**：旧密码错误 401 `INVALID_CREDENTIALS`；新密码不满足策略 422 `INVALID_PASSWORD`；有效下限 = max(8, `auth.password_min_length`)，上限 128；`password_hash` 为空的用户改密 401 `INVALID_CREDENTIALS`（R-034⑦）；成功后 `must_change_password=false`；D2 旧 token 立即失效。
- **预算**：≤300（Preflight 估算 290）；80% 停点 240；实际超 300 或超估算 10% 先拆 T02a（D2 `pwd` 指纹 + change-password 核心）/ T02b（限流 + must_change_password 端到端），不得先写后拆。
- **允许技能**：`superpowers:verification-before-completion`、`superpowers:systematic-debugging`、`agent-skills:test-driven-development`；`agent-skills:security-auditor` 仅只读代理。池外禁用。

### W1-T06b 限流加固：F2 + F3 + F12（R-034 D3，2026-12-09 用户批准）

- **depends_on**：W1-T02（#56）；phase2 v1.10（R-034 D3）已合并。
- **允许修改**：`backend/src/cyberlab/api/middleware/rate_limit.py`、`backend/src/cyberlab/domain/auth/password.py`、`backend/src/cyberlab/api/v1/auth.py`（仅 login/change-password 的 Argon2 调用改线程池 + Semaphore）、`backend/tests/unit/test_rate_limit.py`、`backend/tests/unit/test_change_password.py`、`backend/tests/integration/test_login_rate_limit.py`、`backend/tests/integration/test_change_password_api.py`、`backend/tests/contract/test_login_rate_limit_contract.py`。
- **禁止修改**：登录成功/失败语义、错误码、JWT/claims、DB 模型/迁移、配置键（41 键不变）、Nginx/Dockerfile、其他路由、审计脚本；F4/F13 本轮不关闭。
- **常量（模块级，非配置键）**：`LOGIN_AGGREGATE_PER_IP_PER_WINDOW = 60`、`RATE_LIMIT_MAX_KEYS_PER_IP = 64`、`ARGON2_MAX_CONCURRENCY = 4`；达 key 上限只拒该 IP 新 key，不淘汰活跃桶（R-035）。
- **内容**：登录键序先 per-IP 聚合桶再 `(username, ip)`；Argon2（含 dummy、hash）`asyncio.to_thread` + Semaphore(4)，覆盖 login 与 change-password；取消全局 max_keys fail-closed；sweep 每窗口最多一次；窗口滚动恢复；IP 规范化（去 `%zone`、IPv4-mapped、`str(ip_address)`），非法/缺失归 `unknown`。
- **新增测试名**：
  - `test_rate_limit.py::test_per_ip_aggregate_bucket`
  - `::test_per_ip_key_cap_and_window_recovery`
  - `::test_sweep_at_most_once_per_window`
  - `::test_normalize_ipv6_zone_and_ipv4_mapped`
  - `test_login_rate_limit.py::test_aggregate_bucket_before_username_bucket`
  - `::test_argon2_runs_in_thread_with_bounded_concurrency`
  - `::test_unknown_bucket_does_not_lock_other_ips`
  - `test_change_password.py::test_change_password_argon2_bounded`
  - `test_change_password_api.py::test_change_password_rate_limit_still_applies`
  - `test_login_rate_limit_contract.py::test_per_ip_cap_contract`
- **预算**：300（估算 294：`rate_limit.py` 80、`password.py` 12、`auth.py` 12、测试 190）；80% 停点 240；实际 >300 或超估算 10% 先拆 T06b1（F2：线程池/聚合桶）/ T06b2（F3+F12），不得先写后拆。
- **验收**：新增测试全绿；基线 107 passed 不下降；coverage ≥80%、domain/auth ≥90%；audit self-test exit 0、dev 17/0/11（C-01 NI 80 不变）；security-code-reviewer 无 blocker/major；T06 保持 CONDITIONAL，不得写 PASS。
- **纪律**：T02 越过 80% 停点（240）交付 299/300 已记为一次性例外（R-035），本任务到 240 必须停下报告，不得重复。
- **允许技能**：`superpowers:verification-before-completion`、`superpowers:systematic-debugging`、`agent-skills:test-driven-development`；`agent-skills:security-auditor` 仅只读代理。池外禁用。

### W1-T03（条件）events types/store/bus

- **depends_on**：W1-T01（若确认需要发事件）。
- **允许修改**：`backend/src/cyberlab/events/**`、`backend/tests/unit/test_event_types.py`、`backend/tests/integration/test_event_store_bus.py`。
- **禁止修改**：业务模块、ConfigService、受保护路径。
- **新增测试名**：
  - `test_event_types.py::test_49_event_types`
  - `::test_payload_no_flag_hidden`
  - `test_event_store_bus.py::test_store_then_notify_after_commit`
- **内容**：49 EventType 与 payload；先落库后 `pg_notify('cyberlab_events', seq)`；不得含 flag/hidden/原文。
- **决策**：Preflight 若确认 T01/T02/T06 无事件发射需求，则本任务推迟 W2；不得写无人调用代码。
- **diff 预算**：≤400。

### W1-T09 bootstrap 管理员工具（已批准，附验收条件）

- **depends_on**：W1-T01、W1-T05。
- **允许修改**：`backend/src/cyberlab/tools/create_admin.py`、`backend/tests/unit/test_create_admin_tool.py`。
- **禁止修改**：API 路由、其他模块、受保护路径。
- **新增测试名**：
  - `test_create_admin_tool.py::test_hashes_password`
  - `::test_requires_env_credentials`
  - `::test_refuses_existing_admin`
  - `::test_forces_password_change`
  - `::test_no_password_in_output`
  - `::test_username_policy`
- **内容**：一次性 CLI（`python -m cyberlab.tools.create_admin --username <数字字符串>`），不新增 `/auth/register` 或管理 API；用户名按 phase2 §5.19 校验（纯数字 1–15 位，字符串保留前导零）；ops 部署时执行一次。
- **验收条件（a–g 用户 2026-12-07 批准；h–j 按 R-021）**：
  - a. 密码不得经命令行参数传入；只允许交互输入、stdin 或环境变量。
  - b. 创建的管理员 `must_change_password=true`，首次登录强制 `PASSWORD_CHANGE_REQUIRED`。
  - c. 仓库（含 `.env.example`）不得出现默认管理员密码。
  - d. 幂等：管理员已存在时拒绝执行，不得静默覆盖。
  - e. 哈希复用应用内同一 Argon2 函数与参数（不得另写一套）。
  - f. Preflight 必须说明 CLI 使用哪个 DB 角色；除非 §2.6 明确允许，不得使用 `cyberlab_migrate`。
  - g. 日志与控制台输出不得包含密码。
  - h. 用户名必须为纯数字字符串 1–15 位（`^[0-9]{1,15}$`），由命令行参数传入；代码、文档、`.env.example` 不得写死 `admin`；按字符串处理并保留前导零，不得转整数/数值归一化；非法格式拒绝创建并非零退出。
  - i. 重名（`ux_users_username` 精确匹配）拒绝执行并输出 `USER_EXISTS`，不得静默覆盖；纯数字无大小写问题，不引入 `lower()` 查重或 advisory lock。
  - j. 登录语义由 T01 覆盖：仅精确匹配；格式不符按账号不存在处理（dummy Argon2 + 统一 401）。
- **预算（R-036）**：≤180（Preflight 估算 170）；80% 停点 144；超 180 或超估算 10% 先停下拆分，不得先写后拆。
- **R-036 实现细则（2026-12-09 用户批准）**：密码 env 变量 `CYBERLAB_BOOTSTRAP_ADMIN_PASSWORD`（仅 CLI 读取，不进 ConfigService，不在 `.env.example` 写值）；来源优先级 env > 交互 `getpass` > 非 TTY stdin；不得经 argv。`display_name` 默认等于 username，不新增 CLI 参数。用户名已存在一律输出 `USER_EXISTS` 并非零退出（不区分原角色），不覆盖。允许在 `create_admin.py` 内最小实现 `usr_<26 位 Crockford Base32 ULID>`，不新增依赖/工具文件/`__init__.py`。DB 角色 `cyberlab_api` + `SessionFactory`，不得用 `cyberlab_migrate`；复用 `domain/auth/password.hash_password`。可加 `test_user_id_format`。

### W1-T08 OpenAPI 导出与提交校验（W3，不在 W1）

- **depends_on**：全部 §3.3 路由实现（W3+）。
- **允许修改**：`backend/src/cyberlab/tools/export_openapi.py`、`backend/tests/test_openapi_export.py`、`artifacts/openapi.json`（生成物，提交需用户授权）、CI 漂移检查（ops PR）。
- **禁止修改**：业务路由之外、受保护路径（CI 变更走 ops）。
- **新增测试名**：
  - `test_openapi_export.py::test_export_matches_routes`
  - `::test_excludes_internal_and_docs`
- **内容**：按 phase2 §5.18 生成 `artifacts/openapi.json`（sort_keys/indent/ensure_ascii=False + 换行），`info.version=PHASE2_VERSION`；排除 `/internal/v1/*`、`/docs`、`/redoc`、`/openapi.json`；保留 `/healthz`；`/range` 四方法展开；WS 放入 `x-cyberlab-websocket-paths`。
- **预期审计**：C-04 在产物完整后转 PASS；C-08 待前端 schema。
- **diff 预算**：≤300（不含生成物）。

### W1-A01 / A02（audit/*，T07 之后串行）

- **depends_on**：W1-T07（A02 还需 0003 已合入）。
- **允许修改**：`scripts/contract_audit.py`、`tests/contract/**`。
- **禁止修改**：业务代码、docs、CI、其他受保护路径。
- **A01 测试名**：`--self-test` 新增 `c19_section513_key_mismatch`（§5.13 键集与 §2.3.2 不一致须 FAIL）、`c19_section513_key_match`。
- **A02 测试名**：`--self-test` 新增 `c18_missing_grant_negative`（缺一条 GRANT 须 FAIL）、`c18_overgrant_negative`（多授权仍 FAIL）。
- **要求**：与 builder 不并发写盘；diff 经用户批准后合入；C-18 完成前只能表述“无多授权”。

## 4. 试点（T07）与四项检查

试点任务 = **W1-T07**。试点完成后，用户按四项检查：
1. Preflight 质量；
2. 会商耗时与额度；
3. reviewer 发现；
4. 审计差分（C-18 NI→PASS，PASS 13→14，NI 15→14）。
试点通过前，不对其他任务做 Preflight。

## 5. 安全验收（reviewer 逐条核对）

### W1-T01

- JWT 固定 HS256；拒绝 `alg=none`；校验 `exp`。
- 密钥来自环境变量 `CYBERLAB_JWT_KEY`（或 `/run/secrets/jwt_key`），有最小长度校验；无默认值。
- 不存在的账号执行 dummy Argon2 校验。
- 用户名纯数字规则（R-021）：登录输入字母、空、超 15 位等不符合 `^[0-9]{1,15}$` 的值，一律按账号不存在处理（dummy Argon2 + 统一 401 `INVALID_CREDENTIALS`），不得返回 422/400 或不同错误码；403 `USER_DISABLED` 仅在用户名与密码均正确后返回。
- 每请求回查 DB `users.status` 与 `users.role`；授权只用 DB 值，不信令牌内 role。
- `PASSWORD_CHANGE_REQUIRED` 状态下除 `/auth/me`、`/auth/change-password` 外一律 403；logout 豁免留给后续任务，T01 不实现（R-030）。
- 日志不含密码、令牌、Authorization 头；失败登录日志中的用户名（学号/工号）只记 `<redacted>`，不记完整原始输入；不得用无盐哈希（1–15 位纯数字熵低），不新增 HMAC 设计（R-030）。可记 request id、来源 IP、失败原因码。

### W1-T06

- 说明客户端 IP 取法：只读 `X-Real-IP`，忽略客户端 `X-Forwarded-For`；Nginx（web）必须覆写 `X-Real-IP: $remote_addr`，API 不对外发布；缺失/非法头按 `unknown` 单桶，不退回客户端可控头（R-033）。
- 限流存储位置与进程数一致（v1 单实例进程内；多实例声明不满足）。
- 429 不泄露账号是否存在（不存在/存在同状态、同 `Retry-After`）。
- 429 与失败登录日志不得记录完整用户名/原始输入；用户名只记 `<redacted>`（R-030/R-031）。

### W1-T07

- 按 phase2 v1.6 §2.6 逐格授权：`W=INSERT`（learning_signals/terminal_tickets×api、policy_events×llm_gateway 仅 INSERT；evaluation_revisions×api=`R+W`；均无 UPDATE/DELETE）；events=api `R+W`/worker `W`/SM `W`，不得擅自收紧/放宽；42 个 `-` 格均有显式 `REVOKE ALL`。
- `REVOKE ALL ON SCHEMA public FROM PUBLIC` 后 migrate 角色仍能运行 `alembic upgrade head`，须有测试。
- 序列权限覆盖 `events_seq_seq`（api/worker/sandbox_manager）。
- downgrade 路径测试（撤销授权、可重新 upgrade）。

### Preflight 附加核对

- 后端实际数据库驱动：当前 `db/session.py` 与 `alembic/env.py` 使用 **asyncpg**；若后续改为 psycopg 异步，Preflight 必须说明 Windows 本地事件循环处理（如 SelectorEventLoop 策略）并给出验证。

## 6. 缺项与责任分配

| 项 | 责任任务/角色 | 说明 |
|---|---|---|
| 应用 DSN = cyberlab_api | OPS-W1-01（ops） | compose/Dockerfile 当前未接线且缺 Dockerfile；api 容器注入 `cyberlab_api` DSN；builder 不可写 docker/ |
| 迁移 DSN = cyberlab_migrate | OPS-W1-01（ops） | migrate 容器注入 `cyberlab_migrate` DSN；或新增独立 `CYBERLAB_MIGRATE_DATABASE_URL` |
| 41 键种子 | 已存在（0002） | T04 与 §5.13 41 行表逐键核对；C-19 41/41 PASS |
| 首个管理员 | W1-T09 | `cyberlab.tools.create_admin` CLI，ops 执行；不新增 API |
| OpenAPI 导出/校验 | W1-T08（W3） | 见任务明细 |

**OPS-W1-01 当前为 GAP**：`docker-compose.yml` 引用 `docker/api.Dockerfile` 等文件不存在，且 api/migrate 未设置 `CYBERLAB_DATABASE_URL`。该项不阻塞本地单测/集成测试（测试用环境变量），但阻塞 Compose 演示链路；须由 ops 单独 PR 补齐。

**OPS-W1-01 验收条件（用户 2026-12-07 批准）**：
- a. Dockerfile 基础镜像固定版本（`python:3.12-slim`，能固定 digest 则固定）；容器以非 root 用户运行。
- b. 密钥不得明文写入 compose；仓库只放 `.env.example`。
- c. api 容器不得挂载 Docker socket；sandbox_manager 的 Docker 访问方式留到沙箱波次单独审查，W1 不处理。
- d. 三个 Dockerfile 不含任何真实凭据。
- **排期**：仓库只有一个工作目录，ops 分支不得与 builder 执行同时进行；排在 T07 试点四项检查之后、W2 开始之前。

## 7. 审计预期（以实测为准）

| 阶段 | PASS | NI | 说明 |
|---|---|---|---|
| 当前 | 13 | 15 | W0 基线 |
| T07 后 | 14 | 14 | C-18 NI→PASS（仅无多授权） |
| T01 后 | 17 | 11 | C-07/C-13/C-15 NI→PASS（C-15 若拆 T00a 则随 T00a） |
| W1 结束 | 17 | 11 | C-01/C-21/C-25/C-26 仍 NI；不得宣称 PASS |

## 8. 待确认/假设

1. JWT 密钥路径：`CYBERLAB_JWT_KEY` env → `/run/secrets/jwt_key`；ops 在 `.env.example`/compose 登记。
2. 密码有效下限 = max(8, `auth.password_min_length`)。
3. ConfigService LISTEN 通道/兜底：`cyberlab_events` + seq 查询 + 1s 轮询。
4. events payload 形态：TypedDict/dataclass（不新增 Pydantic 契约类）。
5. 分域 90% 覆盖率：conftest 用 coverage API 断言 `domain/auth` ≥90%，不改 pytest.ini 门禁值。
6. 首个管理员由 ops 运行 T09 CLI 创建；用户名由命令行参数传入（纯数字字符串 1–15 位，不得写死 `admin`）；W2 后由 `/admin/users` 管理。
7. T03 是否在 W1：由 Preflight 依据 §3.8 事件需求决定；无调用则不写。
8. 用户名规则按 phase2 §5.19（R-021）：纯数字 1–15 位、字符串保留前导零；登录格式不符统一 401；创建/导入格式非法 400 `VALIDATION_ERROR`、重名 409 `USER_EXISTS`；CSV 的 UTF-8 BOM、首尾空白行、`E+` 科学计数法测试随导入实现（W2+）补齐；新增夹具/种子/测试账号一律数字字符串（如 `0000000001`），不得使用 `admin`/`student01`/`alice`；存量非数字夹具仅登记；T01/T06 日志脱敏按 governance §5.3.5。

## 9. 流程

- 本任务包经用户批准后，仅对 **T07** 做 Preflight；Preflight 结果先给用户看会商记录，再进入 Execute。
- T07 试点通过前的四项检查后，才排下一任务 Preflight。
- A01/A02 与 builder 串行，不并发写盘。
