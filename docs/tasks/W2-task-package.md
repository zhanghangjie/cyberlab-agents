# W2 任务包与 R-044 契约裁决包

当前基线为 main `31ce081`、phase2 v1.19、governance v1.5。W2 入口已通过。原入口及历次预算、未决选项保留作追溯，以本节、末尾交付表与最新 R-044 为准。

## 1. 入口、顺序与范围

- 已合并 T04b、T03 A、Classes（#101）、CSV（#105、#106）。下一步依次为 T03 B1/B2 → admin/users 与账号恢复 → weights → quotas → 通用配置与恢复 → E01 → E02 → 交接。
- 本次授权恢复 B1/B2。新增恢复能力是范围决定，具体接口须先由 architect 固化到 phase2。通用配置须完成 T04b、完整 T03、41 键校验表及共享版本规则。配额配置与实际执行分别在 W2 和后续执行阶段验收。
- T04b 先于任何 W2 admin 配置 PUT 与 `system.config_updated` 发射任务。通用配置阶段还依赖 T03 与键级规范固化。
- T03 在业务事务内先写 `events`，提交后再通知。回滚无通知；通知用于唤醒，数据来自数据库。[phase2 §5.4](../phase2-architecture.md#54-eventbus--sse)
- R-039 冻结 W0/W1，后续仅追加，既有契约、表、路由、测试和安全语义禁止删除或改写。涉及变更须停止、裁决并升版。
- 保留 T06 `CONDITIONAL` 和 auth 未部署状态。W3 安全项与 W4 backlog 在 W2 范围外。

## 2. 允许文件、估算与停点

`S` = `backend/src/cyberlab`，`T` = `backend/tests`。各行仅允许所列候选文件，数字为该阶段预计 diff 行数，按新增加删除累计。Preflight 核定文件和估算。

| 阶段 | 允许文件与逐文件估算 | 估算 / 上限 / 80% 停点 |
|---|---|---:|
| T04b A：GAP-T04c-02，codec 设置失败关闭连接并抛出，修正 `start()` 文档 | `S/common/config/__init__.py` 40，`T/unit/test_config_service.py` 30 | 70 / 100 / 80 |
| T04b B：独立 LISTEN、1s 轮询、重连全量加载、保留上次有效快照、停止清理 | `S/common/config/__init__.py` 84，`T/unit/test_config_service.py` 26，`T/integration/test_config_listen.py` 65 | 175 / 250 / 200 |
| T03 A1：事件类型和 payload 校验 | `S/events/types.py` 54，`T/unit/test_event_types.py` 20 | 74 / 95 / 76 |
| T03 A2-1：事务内写入与临时库验收（已合并） | `S/events/store.py` 实际 54，`T/integration/test_event_store_bus.py` 实际 124 | 实际 178，原 A2 上限/停点 180 / 144 |
| T03 A2-2：提交后通知与故障验收（已合并） | a：`S/events/bus.py` 实际 18；b：`T/integration/test_event_store_bus.py` 实际 36（+34/-2） | 实际 54 / 60 / 48 |
| T03 B：`/events/stream`，作用域、批次授权与断线重放（历史估算，见末尾重估） | `S/realtime/sse.py` 100–115，`S/api/v1/events.py` 45–55，`S/main_api.py` 3–5（仅挂载），`T/integration/test_events_sse.py` 125–150 | 273–325 / 225 / 180 |
| admin/users：列表、创建、修改、一次性凭据及审计 | `S/api/v1/admin_users.py` 75，`S/api/schemas/admin_users.py` 35，`S/common/db/repositories/users.py` 60，`S/main_api.py` 8，`T/integration/test_admin_users.py` 65 | 243 / 320 / 256 |
| classes PR 1：三条班级与成员读取路由（已合并） | `S/api/v1/classes.py` 49，`S/api/schemas/classes.py` 30，`S/common/db/repositories/classes.py` 48，`S/main_api.py` 4，`T/integration/test_classes.py` 61 | 192 / 单 PR 250 |
| classes PR 2a：教师建班与隔离 PATCH 验收 | `S/api/v1/classes.py` +39/-3，`S/api/schemas/classes.py` +15/-0，`S/common/db/repositories/classes.py` +24/-1，`T/integration/test_classes.py` +50/-5 | 137 / 单 PR 250 |
| classes PR 2b：共享成员写入与隔离验收 | `S/api/v1/classes.py` +27/-2，`S/api/schemas/classes.py` +4/-0，`S/common/db/repositories/classes.py` +45/-3，`T/integration/test_classes.py` +66/-2 | 149 / 单 PR 250 |
| classes PR 3：管理员写入与审计同批启用 | `S/api/v1/classes.py` 28，`S/common/db/repositories/classes.py` 12，`S/events/types.py` 11，`S/events/store.py` 5，`T/integration/test_classes.py` 54，`T/unit/test_event_types.py` 10；提交钩子如需 `S/api/deps.py` 另估 14 | 120–134 / 单 PR 250 |
| CSV A 解析与逐行结果 | `S/domain/classes/csv_import.py` 62，`S/api/schemas/classes.py` 21，`T/unit/test_class_csv_import.py` 36 | 119 / 150 / 120 |
| CSV B 导入与审计 | `S/domain/classes/csv_import.py` 54，`S/api/v1/classes.py` 30，`S/common/db/repositories/classes.py` 45，`T/integration/test_class_csv_api.py` 78 | 207 / 250 / 200 |
| weights：班级及全局四维权重 | `S/api/v1/classes.py` 24，`S/api/v1/admin_weights.py` 25，`S/common/db/repositories/weight_configs.py` 45，`S/api/schemas/weights.py` 25，`T/integration/test_weights.py` 60 | 179 / 230 / 184 |
| quotas：管理员配额读取与更新 | `S/api/v1/admin_quotas.py` 32，`S/domain/quotas/service.py` 55，`S/api/schemas/quotas.py` 28，`S/main_api.py` 8，`T/integration/test_admin_quotas.py` 70 | 193 / 250 / 200 |
| 通用配置 GET/PUT（待批） | `S/api/v1/admin_system_config.py` 45，`S/common/config/admin.py` 52，`S/common/db/repositories/system_config.py` 26，`S/main_api.py` 20，`T/integration/test_admin_system_config.py` 60 | 203 / 265 / 212 |

- T04b 任务合计 **245 / 350 / 280**，沿用 R-024 与 W1 任务包；禁止 `main_api.py`、admin 路由及配置写入或发射。T03 禁止修改 ConfigService 或接入配置事件发射端。
- T03 A2-2 在 `496ec4a` 实计 54 行，T03 累计 **307 行**（75 + 178 + 54）。R-044 将 T03 总预算调整为 **650/520**，硬余额 **343 行**，距总停点 **213 行**。B 仍按 phase2 v1.15 估算 **273–325 行**，T03 预计累计 **580–632 行**。B 的 **225/180** 仍生效，估算超过阶段硬上限 **48–100 行**。阶段 B 暂缓，Execute 为 BLOCKED，83–92 行内部子段搁置，保留全部真实库验收。
- 后续重启 B 时按两段重估并各自列验收。B1 拟用 132–158 行覆盖范围、批次授权、游标入口、水位及相关验收，路由留待 B2 挂载。B2 拟用 141–167 行覆盖监听、轮询、断线续读、实际 API 挂载及完整真实库验收。分 PR 累计差分，完整交付预计仍为 273–325 行；启动前须核定逐文件预算、许可路径并裁决阶段预算缺口。
- 每个 PR 最多 **250 行**，按新增与删除行数之和计。较大的任务按可审查边界拆分，任务和阶段差分继续累计。低风险或生成物的放宽留待单独裁决。
- 迭代运行定向检查，复用同一提交的测试结果和审查结论。完整验收以最终提交的一轮全量门禁为准，各 PR 保留必要的合并门禁和安全、契约审查。
- `main_api.py` 仅允许追加路由挂载。流内短事务复用鉴权及 LISTEN 启停的接线须在现有允许范围内先行只读核对。
- 已完成的 A2-2 以 `289944b` 的 phase2 v1.14 为基线，以下为当时的过程预算。A2-2a 实现提交后通知，A2-2b 补集成验收。两段累计按新增与删除行数之和计。每段单独核对差分，首达 A2-2 48 行或 T03 累计 400 行即停下报告，续行另行审批。硬上限分别为 60 行和 500 行。
- A2-2 两段走同一个 Draft PR。迭代只跑相关定向用例和差分检查；最后一版提交由 CI 跑一轮全量门禁及 dev 审计，随全量套件回归 A2-1，并做独立审查。提交发生实质修改时，以新最终提交为准。
- Classes 按 phase2 v1.18 验收。PR 1 实计 250 行，PR 2a（`246cc2e`）实计 211 行，累计 461 行。PR 2b 和 PR 3 分立，现估 149 行及 120–134 行，预计累计 610、730–744 行。累计硬上限 750 行，过程停点 600 行，单 PR 硬上限 250 行，均按新增与删除之和核算。到 600 行先核对实际差分、PR 3 余量和必要验收；确认仍能在 750 行内保留全部验收后，按本次授权续行。若预计超限或需要扩大许可路径，停下报告。Execute 依各段授权，PR 2b 和 PR 3 的验收完成后集中提交手动合并清单，保留依赖顺序。
- PR 3 追加许可限 `S/events/types.py` 登记班级事件、`S/events/store.py` 约束管理员可见性与关联字段、`T/unit/test_event_types.py` 同步 49→50 的事件注册表计数并验证新增事件。若需要改 `S/api/deps.py` 的提交后通知钩子，先提请单独授权。管理员写入和审计在同一候选提交对外启用。PR 2a 仅对外启用教师专用 POST /classes。PATCH、成员添加和成员移除在 PR 2a/2b 的隔离 ASGI 应用中验收，三条共享写路由与管理员事务审计在 PR 3 同批启用。
- 通用禁止路径适用于每个业务任务：允许清单外路径、`docs/`、`scripts/`、`.github/`、`.claude/`、`.codex/`、`docker/`、`config/`、迁移、依赖清单、现有 auth 和限流实现、现有测试期望。允许的 `main_api.py` 差分仅追加路由挂载。
- `classes` 限班级及成员管理，CSV 限成员导入，T03 B 限现有两种 scope 的 SSE。作业、教师看板、成绩导出、事件历史查询需要另定任务范围。
- R-028：每阶段单独授权；每完成一个文件执行 `git diff --stat`，计入新增文件；达到阶段或任务任一 80% 停点立即停下报告。主会话核验后再放行下一阶段，估算超限先拆。
- 验收须运行任务测试、完整后端门禁和 dev 审计，记录真实退出码和逐项审计差分。T04b 预期 C-19/C-24 保持 PASS。按治理要求独立审查；既有 PASS 不下降，NI→PASS 与批准预期一致。

## 3. 拟增测试名

| 阶段 | 测试 |
|---|---|
| T04b A | `test_connect_codec_failure_closes_connection` |
| T04b B | `test_listen_reload`、`test_polling_fallback`、`test_stop_cancels_listener`、`test_reconnect_reloads`、`test_reload_invalid_keeps_last_good` |
| T03 A1 | `test_49_event_types`、`test_payload_no_flag_hidden` |
| T03 A2-2b | `test_store_then_notify_after_commit`、`test_rollback_emits_no_notification`、`test_notification_commit_unconfirmed_keeps_business_and_event` |
| T03 B | `test_sse_replays_visible_events_after_cursor`、`test_sse_rejects_cross_class_scope`、`test_sse_revalidates_each_batch`、`test_sse_initial_watermark_and_polling`、`test_sse_validates_last_event_id` |
| admin/users | `test_admin_create_user_returns_initial_password_once`、`test_admin_create_invalid_username_returns_400`、`test_admin_create_duplicate_username_returns_409`、`test_non_admin_cannot_manage_users`、`test_admin_user_change_is_audited` |
| classes | `test_class_members_scoped_to_teacher`、`test_class_member_add_and_remove`、`test_cross_class_member_write_forbidden` |
| CSV | `test_csv_utf8_bom`、`test_csv_preserves_leading_zero`、`test_csv_boundary_blank_rows_fail`、`test_csv_rejects_scientific_notation`、`test_csv_existing_member_is_skipped` |
| weights | `test_class_weight_precedes_global`、`test_weight_sum_invalid`、`test_future_weight_activation` |
| quotas | `test_admin_quota_round_trip`、`test_invalid_quota_update_leaves_config_unchanged`、`test_non_admin_cannot_update_quotas` |
| 通用配置（待批） | `test_invalid_config_value_leaves_no_row_change_or_event`、`test_config_update_stores_event_before_notification`、`test_config_update_reloads_listener` |

T03 A2 复用 `migrated_database`，以 API、worker 和 sandbox manager 的实际授权取得独立连接。验证锁在取号前取得并维持至提交或回滚，后续写入者在释放锁后才可取号并提交。事务锁与权限段覆盖顺序可读、事务原子性、回滚空洞和 worker、sandbox manager 表级 INSERT-only，记录各角色覆盖及锁等待对吞吐及尾延迟的影响。

A2-2 的最小验收覆盖三项。

- 用真实监听连接确认业务提交前无通知。业务提交后才调用通知，通知事务获 PostgreSQL 确认后返回 `notified`，监听端收到对应 `seq`。
- 用最小调用流程参数化业务回滚与业务提交结果未知，断言均未调用通知且未自动重放。实际业务写接口的接入在对应写接口阶段验收。
- 在通知事务提交确认处注入故障，断言返回 `missed`，并用独立授权连接查证已提交业务行和事件各一份。通知仍可能送达，监听端是否收到通知不影响该测试结论。

T03 B 使用迁移后的临时 PostgreSQL、实际 `cyberlab_api` 授权读取连接，以及独立的写入或授权变更连接。

- 以两班数据验证 session/class 归属与查询层可见性、跨班拒绝、班级流排除空 `session_id`，以及学生退班后仍可读取本人既有 session。
- 在流开启后以独立事务提交禁用、凭据变更、角色变化或任教归属撤回。验证批次读取与授权处于同一一致快照，发现失效后结束当前流，重连按现有规则重新鉴权。
- 无游标时验证空库起点、已有历史排除和初始水位两侧并发提交；有游标时验证严格大于、序号空洞、前导零、合法超前值及空值、重复头、非 ASCII、非数字、超过 19 位和越界返回统一 400。
- 用真实监听验证提交通知唤醒，并验证漏通知、乱序通知的 1 秒轮询补读，以及断线后以最后 SSE ID 续读。

真实 PUT 到热加载由通用配置阶段验收。

Classes 以迁移后 PostgreSQL、实际 API 数据库角色和真实鉴权验收。PR 1 覆盖两班三角色、同一 403 防枚举、授权范围内 404、role_view 与分页、退班后的列表及详情。PR 2a/2b 保留以下验收，并覆盖归档 DELETE 优先 409、活跃班未知成员 404 且均无写入，PATCH name 省略与 1/128/129 Unicode 码点边界及空串/null 拒绝后无写，建班 201 与不同的 cls_{ULID}、批量新增/复加/全 active 恒 200。PR 2a/2b 覆盖整批失败无写、复加与软删除、归档阻写、并发成员变更、携幂等头无写、PATCH 省略与 null、建班 term 缺省和显式 null 均持久化 NULL 并响应 null、term 的 32/33 码点边界，以及运行时 OpenAPI 的可选、可空与长度约束。PR 3 覆盖管理员写与审计同事务、回滚不通知、提交后通知、通知未确认保留持久记录、教师写不产生该管理员事件，以及可见性和载荷约束。现有成员管理和越权用例继续适用。

## 4. P0 裁决包

### P0-1 事件游标（阻塞 T04b/T03 相关 Execute）

**逐字证据。** phase2 §2.2 L464 为“`seq BIGSERIAL NOT NULL UNIQUE`”；§3.7 L1752 为“按 `seq > last` 升序重放”，L1753 允许回滚空洞；§5.4 L2403 写明“业务事务内写 `events` → 提交后 `pg_notify('cyberlab_events', seq)`”。§2.6 L946 允许三个角色写事件。R-024 Q6 采用 seq 高水位，热加载细则仍待固化。

**可观察后果。** 事务 A 先拿低 seq，事务 B 后拿高 seq 却先提交；读者推进至高 seq 时，A 还不可见。A 提交后，旧谓词无法再选中 A。同一问题可发生在 SSE 重放与 T04b 配置变更监听，包括通知遗漏后轮询。单靠回滚空洞、客户端去重或等固定时间无法确定低位是否还会提交。

| 影响维度 | A：写入端保证提交顺序 | B：重放契约恢复迟提交事件 |
|---|---|---|
| 数据结构与保证 | 保留 `events/seq` 和现有索引。所有写入者在分配 seq 前取得同一事务级锁，持有至提交或回滚。须覆盖 API、worker、sandbox manager 及迁移或混跑期间的写入路径。 | 保留不可变 `events/seq`。候选为新增持久发布映射，独立递增 `delivery_offset`，`event_id` 唯一。发布器串行分配并提交 offset，依靠唯一映射幂等恢复。 |
| 查询与恢复 | 继续使用 `seq > cursor`。允许回滚空洞；提交后通知即使乱序或丢失，也只影响唤醒，轮询按序查库。T04b 继续复用 seq 高水位。 | 发布器扫描已提交且未映射的事件，不能只按旧 seq 高水位前移。迟提交事件获得更晚的 offset。SSE 以 offset 索引续读，T04b 消费同一持久高水位；回滚无可发布行，重启后继续补齐。 |
| 性能与运维 | 全局写入串行，会增加长事务下的等待、尾延迟和锁顺序风险。读侧结构成本小，需验证写入吞吐与部署过渡。 | 保留业务事务并行。增加发布延迟、查询、索引、存储和运维依赖；评估待发布积压、重启追平和迁移成本。有限回看窗口无法覆盖任意迟提交。 |
| 兼容性 | 保留整数 `Last-Event-ID` 的 seq 含义；仍需明确所有写入者的约束与切换方式。 | 既有整数 seq 无法直接当作 offset；须裁决版本化游标或迁移/重同步策略。外部事件身份和已有 seq 保留，追加新结构及语义须另行审批、估算。 |

**用户选择 A 或 B，当前均未定案。** 待改 phase2 §2.2/§2.5/§2.6、§3.7、§5.4、§5.13，使所选保证与 R-024 Q1/Q2/Q4/Q5/Q6 一起固化；B 另固化游标兼容和过渡。验收候选覆盖反序提交条件、回滚空洞、通知遗漏/乱序、重启与断线续读、权限过滤。若选 A，验证并发写者无法形成反序；若选 B，验证迟提交行仍可重放。任何新迁移或写路径变更均另做文件授权与估算。

### P0-2 至 P0-6 后续写接口裁决

| 编号 | 逐字证据与缺口 | 供用户裁决的选项与影响 | 待固化文档 |
|---|---|---|---|
| P0-2 · 41 键 | R-024 Q5：“取值范围属 W2 PUT 校验”；phase2 L2734：“422 `INVALID_CONFIG_VALUE`，不落库”。种子与 effect_scope 不能确定完整类型、范围、枚举及嵌套约束。 | 批准完整 41 键表后放行通用 PUT，或延期通用 PUT。须逐键确认 JSON 类型、范围/边界、键内与跨键约束和 422 判定，保留现有种子与生效语义。 | phase2 §2.3.2、§3.3、§5.13 |
| P0-3 · 用户管理审计 | phase1 US-017 L56：“Then 生效并审计”；phase2 §3.8 现有类型及 payload 无用户管理专用载体。 | 追加 EventBus 审计事件，统一重放与权限过滤但需新类型；或经批准使用独立持久审计载体，增加查询与治理契约。两案均须明确创建/禁用/改角色覆盖、访问者、事务边界及敏感信息排除。 | phase2 §3.3、§3.8、§5.4，独立载体涉及 §2 |
| P0-4 · 权重选版 | phase2 L376：“解析顺序仅 class > global”；L371–373 每作用域最多一条 active，L1557 有 `effective_from: string \| null`。未来生效前后的选择规则未定。 | 由读取时点解析生效版本，需定义候选、优先级与并发；或由受控切换维护当前 active，需定义切换时机、重试、原子性与延迟。两案均须明确空值及历史快照语义。 | phase2 §2.2、§3.3–§3.5、§5.9 |
| P0-5 · quotas | phase2 L1404：“`QuotaConfig` → `QuotaConfig`”，列 409/422；未规定跨键一致性或 409 触发。 | 明确整批原子写入及并发冲突返回 409，或明确契约允许的其他冲突处理。须裁决版本/冲突条件、回滚与通知粒度，以及和通用配置并发时的行为。 | phase2 §3.3、§5.4、§5.13 |
| P0-6 · 通用配置阶段 | phase2 L1405–1406 已登记 GET/PUT；R-026 要求 T04b 在 admin PUT 与事件发射之前。路由存在无法决定波次。 | 批准在 W2 末尾单列（依赖 T04b、T03 与 P0-2），或整体延期。前者纳入上表估算，后者维持本波窄范围。 | 任务包、R-044；接口语义仍由 phase2 固化 |

T03 原总上限 650 行，原停点 520 行，方案裁决见 R-044 最新追加记录。涉及契约的选项由 architect 升版 phase2 后才可实现，T04b/T03 的相关 Execute 仍待授权。

## 5. 只读核查记录与 T04b 待办

| 注册角色与运行标识 | 实际任务与结果 |
|---|---|
| `architect` · `/root/r044_architect` | 只读比较事件游标 A/B，核对后续写接口与所需升版章节，两案均待裁决。注入「防幻觉校验（强制）」与仓库角色定义第 45 行一致。 |
| `contract-consultant` · `/root/r044_contract` | 只读独立核对反序提交、现行读写保障及后续缺口，确认属契约与排期决策。注入「你只找证据，不产生决策」与仓库角色定义第 25 行一致。 |

两角色均实际完成核对。现有产品目标明确，本轮未触发 `requirements-analyst` 调用。

文档批准并合并后，实际启动注册的 `builder` 做只读 T04b Preflight。交付 ≤40 行，包含任务理解、证据、疑问、自查结果、逐文件估算、阶段与任务预算及停点。记录运行标识并交用户批准，Execute 单独授权。

本 PR 预算为本文件约 110 行、决策日志 R-044 +1、PROGRESS +1，合计约 112，上限 150，80% 停点 120。草案和裁决包同存本文件。只允许这三个 docs 文件，保持 Draft，等待用户批准。

### CSV 执行补充（R-044，phase2 v1.19）
Classes PR3 与本契约合入 main 后按 A → B 推进。两段合计预计 326 行，累计上限 375，停点 300，单 PR 不超过 250。达到任一停点由主会话核对实际差分、余量和验收，均符合时续行。A 仅解析，不启用路由。B 复用班级授权、事务锁和管理员审计。
保留表中五项验收。A 补表头、坏文件、重复学号、限额与行号。B 用真实 PostgreSQL 验证混合行计数、文件失败零写、身份冲突、退班复加、并发唯一冲突、一次性密码哈希与重试不泄露、跨班防枚举、归档、幂等头拒绝、审计回滚与提交后通知。


## 当前交付与退出条件（R-044 追加）

### SSE 重启预算

T03 A 实计 307。下表替代 B 原 225/180 及暂缓记录。T03 累计 675/540，B 合计最多 368。单 PR 最多 250，按增删合计。达到任一停点主会话核对实际差分、后段余量及完整验收，符合即续行。后段按实际余额收紧。

| 阶段 | 许可路径与逐文件复估 | 估算 / 上限 / 停点 | 交付 |
|---|---|---|---|
| B1 | `S/realtime/sse.py` 66，`T/integration/test_events_sse.py` 96 | 162 / 180 / 144 | 范围、逐批重验、SQL 可见性、水位和游标，真实库，不挂路由 |
| B2 | `S/realtime/sse.py` 48，`S/api/v1/events.py` 61，`S/main_api.py` 2，`T/integration/test_events_sse.py` 95 | 206 / 206 / 165 | 挂载、监听、轮询、断线续读、撤权断流、心跳、阻塞发送时限、应用生命周期与资源释放 |

保留原 T03 B 五项测试和全部真实库验收。首批授权在 200 前完成，短事务在发帧前结束。通知仅唤醒，持续授权和可见性以数据库为准。

### 新增范围与估算

以下是规划估算，实施前按正式契约复估。每项单独核算，超过单 PR 250 行先拆，优先复用已有夹具。无新增依赖或生产部署授权。

| 归属 | 候选路径与估算 | 合计 / 上限 / 停点 | 最小验收 |
|---|---|---|---|
| admin/users 账号恢复 | `S/api/v1/admin_users.py` 25、`S/common/db/repositories/users.py` 20、`S/events/types.py` 10、`T/integration/test_admin_users.py` 50 | 105 / 150 / 120 | 管理员授权后重置并审计，临时密码只返回一次、不记录，强制改密，旧密码和旧令牌失效。拒绝越权，不借恢复启用禁用账号。覆盖 CSV 成功但响应丢失 |
| 通用配置恢复 | `S/common/config/admin.py` 25、`S/common/db/repositories/system_config.py` 30、`T/integration/test_admin_system_config.py` 55 | 110 / 150 / 120 | 复用版本、有效快照与审计，验证重启后可取得可信恢复来源。按当前规则重验，带版本原子写回为新版本，冲突或非法值无写无通知，提交后按生效范围验证，保留历史 |
| W2-E01 P0 | `T/integration/test_w2_identity_flow.py` 105、`T/integration/test_w2_config_flow.py` 85 | 190 / 250 / 200 | 对下列五条流程用真实鉴权和迁移后的临时 PostgreSQL 取证，提交后由独立连接核验 |
| W2-E02 P1 | `T/integration/test_events_sse.py` 30、`T/integration/test_config_listen.py` 25、`T/integration/test_class_csv_api.py` 35、`T/integration/test_classes.py` 20 | 110 / 150 / 120 | 只补证据缺口，性能观测单列环境与结果，不把空转当通过 |

### E01 业务流程

1. 管理员创建教师 → 教师建班 → CSV 建号入班 → 学生首次登录受限 → 改密后访问。
2. 加入 → 教师查看 → 退班 → 班级可见性更新，保留本人既有会话，其他班仍隔离。
3. SSE 连接 → 独立事务禁用 → 下一批终止，重新连接拒绝。
4. 管理员改配额 → 审计与通知 → 配置重载 → 实际读取新值。另验真实通用 PUT 到热加载。
5. 全局权重 → 班级覆盖 → 未来版本到期 → 按时点选版，已有快照不变。未实现的评价消费者留后续验收。

### E02 稳定性与恢复

- 并行 SSE、断线续读、数据库短暂中断、漏通知轮询、重复启停，记录断点、恢复耗时和连接数，检查无漏读、越权和连接累积。
- 并发成员变更核验最终状态及审计。用合成数据对接近 500 行的新账号导入实测耗时、内存峰值和失败行数，不记录密码，不降低哈希强度。
- 每项给出提交、环境、命令、断言与实测结果。复用等价证据，未运行或缺消费者单列，不宣称已验收。

### 工程习惯与交接

- 先查治理 §2.2.1，复用已有结论。普通问题不重复会商。新风险只暂停受影响部分。按依赖顺序批量交付，合并前检查目标为 main。
- 路由只编排，复用统一鉴权、仓储、事件与配置服务。保持明确事务边界、可读命名、类型和错误语义。不得靠压行、弱化断言或取消负向测试凑预算。
- 每个模块留可复用接口与真实调用证据。相同提交复用有效结果，迭代定向、最终全量。不为未来假设引入消息集群、独立配置中心、复杂控制台或大规模压测平台。
- 退出须核对账号管理及恢复、班级导入、权限隔离、事件续读、权重与配额及配置生效和恢复、关键管理员审计、E01/E02 证据、后续波次复用边界。汇总通过、失败、NI 和遗留项，更新交接后结束 W2。

### US-017 用户管理与账号恢复（R-044，phase2 v1.20）

替代原 admin/users 单段 320 行估算。U1–U3 累计 550/440，U4 独立 150/120。单 PR ≤250。每次达到停点复核增删量、余量和必要验收，条件满足即续行。复用已有授权和管理员可见 EventBus，禁止将一次性凭据写入日志、审计或重放缓存。

| 阶段 | 许可与逐文件估算（相对 S，测试相对 T） | 合计 | 必验 |
|---|---|---:|---|
| U1 查询 | api/v1/admin_users.py 30、common/db/repositories/users.py 17、main_api.py 2、integration/test_admin_users.py 48 | 97 | DB 角色、分页、组合筛选和敏感字段排除 |
| U2 创建 | api/v1/admin_users.py 65、api/schemas/admin_users.py 23、common/db/repositories/users.py 30、events/types.py 13、events/store.py 6、unit/test_event_types.py 15、integration/test_admin_users.py 62 | 214 | 生成与指定密码、唯一冲突、拒幂等头、事务回滚、通知和载荷限制 |
| U3 修改 | api/v1/admin_users.py 38、api/schemas/admin_users.py 20、common/db/repositories/users.py 25、integration/test_admin_users.py 70、api/v1/classes.py 10、integration/test_classes.py 25 | 188 | null、禁用与改角色、锁后复核、并发互降权、教师建班、归档班恢复与改角色串行、拒绝及无变化无事件 |
| U4 恢复 | api/v1/admin_users.py 28、api/schemas/admin_users.py 6、common/db/repositories/users.py 8、integration/test_admin_users.py 72 | 114 | CSV 丢失凭据恢复、旧密码及 JWT 失效、强制改密、禁用不解禁、自重置与 OIDC 拒绝、并发和回滚 |

保留既有验收。管理员事件按 §3.8.3 登记，事件计数 50→51。读取权限负向验收在现有事件查询接口实现时接入，W2 验证两种 SSE 范围均排除用户事件，不把未实现的历史查询计为通过。

### 权重选版与写入（R-044 P0-4，phase2 v1.21）

原 179 行估算未涵盖审计、并发及历史选版，改为两段，累计 500，停点 400，单 PR ≤250。每段到 200 先核对剩余量。S 和 T 沿用上文。契约与本任务包单独交付，phase2 50、任务包 10、R-044 2、PROGRESS 2，上限 150。

| 阶段 | 逐文件估算 | 必验 |
|---|---|---|
| WT1 选版与模型 187 | S/api/schemas/weights.py 40、S/common/db/repositories/weight_configs.py 92、T/integration/test_weights.py 55 | 复用真实迁移与种子，同快照班级优先、未来生效、同刻排序、旧版本保留、并发串行 |
| WT2 路由与事件 233 | S/events/types.py 15、S/events/store.py 8、T/unit/test_event_types.py 20、S/api/v1/classes.py 22、S/api/v1/admin_weights.py 54、S/main_api.py 2、T/integration/test_weights.py 112 | 保留前表测试名，锁后权限、跨班、归档、幂等头、非法总和无写、重复写、审计回滚与提交后通知、敏感字段拒绝 |

未接入评价消费者前不得宣称评估链路已验收。E01 复用实际读取入口验证生效，不回写既有快照。

### R-044 交付修订（用户授权，即日起适用于未开始阶段）

本次文档估算为任务包 9、治理 5、决策 2、交接 9、进度 2，上限 45，停点 36。未开始阶段按治理末节替代单 PR 250 硬限，独立任务预算不变。已验收记录保留。

W2 退出前核验以下两项。
- 配置写入继续暂缓。解禁前由 architect 固化最小共享版本规则。配额、单键与恢复共用校验及事务，按固定顺序锁定受影响和关联键，比较读取版本，冲突 409、非法 422，失败无写无通知。仅保存恢复所需的初值和已提交版本，恢复按当前约束重验后追加新版本。沿用 PostgreSQL 和现有审计及提交后通知。不提前建设通用版本框架、配置中心或新消息服务。
- E01 按五条真实流程逐条关联入口、权限拒绝、独立连接核验和审计证据。先复用已验身份与班级流程，再补跨入口旧版本冲突、重启恢复与热加载。E02 记录断流恢复及并发结果。未接入消费者单列，不能用模块测试代替整链验收。

### R-044 配置交付（用户解除暂缓，phase2 v1.22）

本节取代前文配置暂停与旧估算。保留原验收及逐阶段停点，按既有 S、T 根目录计。每阶段到 80% 核对，按依赖批次提交，单 PR 不超过 500 行。文档 phase2 约 150、任务包 20、R-044 4、进度 2，上限 250。

| 阶段 | 逐文件估算 | 上限 / 停点 |
|---|---|---|
| V 校验 | common/config/validation.py 165、unit/test_config_validation.py 90 | 330 / 264 |
| C CSV 兼容 | api/v1/classes.py 6、domain/classes/csv_import.py 10、integration/test_class_csv_api.py 26 | 60 / 48 |
| M 历史来源 | backend/alembic/versions/0004_config_history.py 50、test_migrations.py 14、test_grants.py 24、conftest.py 12、integration/test_config_history.py 60 | 210 / 168 |
| W 版本和审计 | common/db/repositories/system_config.py 90、common/config/admin.py 115、events/types.py 18、events/store.py 10、unit/test_event_types.py 20、integration/test_config_writes.py 65 | 400 / 320 |
| Q 配额 | api/v1/admin_quotas.py 38、domain/quotas/service.py 55、api/schemas/quotas.py 28、main_api.py 3、integration/test_admin_quotas.py 90 | 280 / 224 |
| G 通用与恢复 | api/v1/admin_system_config.py 80、api/schemas/system_config.py 35、main_api.py 3、integration/test_admin_system_config.py 150、common/config/admin.py 25、common/db/repositories/system_config.py 20 | 400 / 320 |
| E01 第四条 | integration/test_w2_config_flow.py 55，保留前 158 行 | 累计 250 / 200 |

V 按 41 键逐项核验合法和非法数据。M 保留 0003 权限与版本断言并验证新 head、回放及回滚，真实非 API 角色不得伪造历史。W/Q/G 验证锁后授权、版本冲突、关联键一致性、原子回滚、审计通知和跨重启重验恢复。E01 从真实路由到独立读取和监听生效。配额执行和未接入消费者按原波次划分。

### W 复估和联合验证（R-044，v1.22 不变）

本次记录预算为任务包 12、决策日志 3、进度 4 行，上限 35，停点 28。保留原 Q、G、E01 验收。W 累计上限 480，停点 384。
- W1 需要逐键验证未建版记录与 0002 种子一致，并保留 JSONB 精度。common/db/repositories/system_config.py 95、common/config/seed_digests.py 45、common/config/codec.py 30、events/types.py 20、events/store.py 22、unit/test_event_types.py 20，估 232，上限 300，停点 240。
- W2 写服务及测试 common/config/admin.py 115、integration/test_config_writes.py 65，估 180，按前段实际余量复核。验收覆盖所有初始摘要、版本完整性和事务回滚。

### W2 配置联合验收记录（尚待合并）
- 组合树 fcf1a31 与交付 596a83a 文件相同。临时 PostgreSQL 16，python -m pytest backend/tests -q 通过 399 项，覆盖 92.12%，2 项 JWT 测试密钥警告。python -m pytest tests/contract -q 通过 15 项，dev 审计 20/0/8。
- E01 五条定向通过，配置入口经独立连接确认提交与通知顺序及实际监听读取。历史恢复验证重建连接池与 ASGI 应用后重验并追加版本。完整进程重启、实际配额执行及评价消费者不计通过。
- 代码与配置授权专项复核未发现阻断项。#124、#125 手动合并后核对 main，再对齐 codex/w2-config-api 并验 CI。W2 未退出。
