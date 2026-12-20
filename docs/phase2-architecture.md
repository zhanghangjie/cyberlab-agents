# 网安攻防智能体平台 — 阶段二技术架构与接口契约

## 0. 版本与基线

| 项 | 内容 |
|---|---|
| 文档版本 | **v1.68 · 2026-12-20 · 状态：契约固化版**（R-132 历史与 SSE 消费细则 §3.7、R-117 历史事件查询 §3.3.19、R-113 B/C 生命周期本地业务入口 §3.10.20–21、R-113 A 验证端本地双源适配 §6.11、R-106 单条沙箱台账只读详情 §3.3.18、R-105 管理员沙箱台账只读列表 §3.3.17、R-103 A4 原目标撤权与审计离线核验 §3.10.19、R-103 A3 身份及隔离证据离线核验 §3.10.18、R-103 A2 原版本镜像与创建限额离线核验 §3.10.17、R-103 A1 文件保护声明离线核验 §3.10.16、R-101 心跳停止与独立验证明细联验 §6.10、R-100 原版本代理端口与目标离线核验 §3.10.15、R-099 场景运行配置本地校验 §2.7.1、R-096 验证者本地只读采集与来源复核 §6.9、R-087 G3 验证端只读拒绝 §6.8、R-073 首笔停止与退占联验、R-068 多种停止原因竞争与首笔核验、R-068 续租历史与锁后最新租期联验、R-068 续租历史结果核验、R-068 重启后原状态与停止竞争核验、R-068 中断后原创建步骤核验、R-068 启动期限与原结果核验、R-068 租约与心跳离线判定、R-068 终态与退占提交核验、R-068 中断后逐资源核验、R-068 已确认日志报告列表、R-068 班级日志评价列表、R-068 清理退避时点核验、R-068 历次领取离线核验、R-068 运行器只读观察、R-068 会话详情只读投影、R-067 隔离测试库 0006 归属唯一键、R-066 沙箱持久化目标模型、R-065 丢失评估领取与重启计次、R-063 生命周期证据与一致性；R-062 生命周期并发与恢复；R-060 隔离与恢复验收；R-059 日志教师初评与确认；R-058 日志报告读取与确认；R-057 日志报告生成；R-056 日志评价卡读取；R-054 日志自动评价；R-053 日志评分；R-051 日志练习；R-050 会话列表；R-049 日志会话分期开放；0005 物理基线与准入异常；R-047 作业、场景与会话准入；R-045 会话尝试编号并发分配；R-044 配额、配置与恢复；R-044 四维权重；R-044 用户管理与账号恢复；R-044 CSV；R-044 Classes B01–B04；R-044 Classes-01；R-044 Classes C-01～C-09；T03 B SSE 读路径；T03 A2-1 事件写入校验；T03 A2 通知结果与分段验收；T03 阶段 A 事件写入契约；R-024 ConfigService 与 R-044 P0-1 事件顺序；R-034 D3 T06b 前置限流语义；R-034 pwd 密码指纹 claim、改密后旧 token 立即失效与请求级 DB 会话作用域；R-030 失败登录用户名日志与 last_login_at 语义；R-021 用户名纯数字规则；R-015 前端依赖预批准 + R-016 Python 3.12 统一 + R-017 W/events 权限收窄；R-004 显式响应模型 + OpenAPI/前端类型锁定与 R-012~R-014 保留） |
| 唯一需求基线 | `docs/project-brief.md` v0.4（已定稿；含契约审查决议增补 §8 和 W2 账号恢复补充） |
| 需求收敛基线 | `docs/phase1-requirements.md` v1.1（头部基线 brief v0.2；D-03 历史记录保留；28 条 US、M-01~M-08、§4 表结构；冲突处以 brief v0.4 与本文 v1.68 为准） |
| 审查决议基线 | `docs/contract-review-decision-log.md` v1.0（S-01~S-18 于 2026-12-04 固化；R-001~R-006 于 2026-12-05 裁决，R-012~R-014 于 2026-12-06 裁决，R-015~R-017 于 2026-12-07 裁决并固化于本文 v1.6；R-020 于 2026-12-08 裁决（用户名登录精确匹配），其中 username 变体部分由 R-021 取代；R-021 于 2026-12-08 裁决并固化于本文 v1.7（用户名纯数字规则）；R-030 于 2026-12-08 裁决并固化于本文 v1.8（失败登录日志引用与 last_login_at 语义）；R-034 于 2026-12-09 裁决并固化于本文 v1.9（D2）；R-034 D3 于 2026-12-09 裁决（T06b 前置限流语义）并固化于本文 v1.10；R-024 Q1/Q2/Q4/Q5/Q6 与 R-044 P0-1 固化于本文 v1.11；T03 阶段 A 写入契约固化于本文 v1.12；R-044 P0-1 的 T03 B SSE 读路径固化于本文 v1.15；R-044 Classes C-01～C-09 固化于本文 v1.16；R-044 Classes-01 固化于本文 v1.17；R-044 Classes B01–B04 固化于本文 v1.18；R-044 CSV 固化于本文 v1.19；R-044 用户管理与账号恢复固化于本文 v1.20，R-044 P0-4 权重固化于本文 v1.21，R-044 P0-2/5/6 固化于本文 v1.22，R-045 会话尝试编号分配固化于本文 v1.22.1，R-047 固化于本文 v1.23，R-049 固化于本文 v1.24，R-050 固化于本文 v1.25，R-051 固化于本文 v1.26，R-053 固化于本文 v1.26.1，R-054 固化于本文 v1.27，R-056 固化于本文 v1.28，R-057 固化于本文 v1.29，R-058 固化于本文 v1.30，R-059 固化于本文 v1.31，R-060 固化于本文 v1.32，R-062 固化于本文 v1.33，R-063 固化于本文 v1.34，R-065 固化于本文 v1.35，R-066 固化于本文 v1.36，R-067 首批固化于本文 v1.37，R-068 会话详情固化于本文 v1.38、运行器只读观察固化于本文 v1.39、历次领取离线核验固化于本文 v1.40、清理退避时点核验固化于本文 v1.41、班级日志评价列表固化于本文 v1.42、已确认日志报告列表固化于本文 v1.43、中断后逐资源核验固化于本文 v1.44、终态与退占提交核验固化于本文 v1.45、租约与心跳离线判定固化于本文 v1.46、启动期限与原结果核验固化于本文 v1.47、中断后原创建步骤核验固化于本文 v1.48、重启后原状态与停止竞争核验固化于本文 v1.49、续租历史结果核验固化于本文 v1.50、续租历史与锁后最新租期联验固化于本文 v1.51、多种停止原因竞争与首笔核验固化于本文 v1.52，R-073 首笔停止与退占联验固化于本文 v1.53，R-087 G3 离线拒绝边界固化于本文 v1.54，R-096 验证者本地采集与复核固化于本文 v1.55，R-099 场景运行配置本地校验固化于本文 v1.56，R-100 原版本代理端口与目标离线核验固化于本文 v1.57，R-101 心跳停止与独立验证明细联验固化于本文 v1.58，R-103 A1 文件保护声明离线核验固化于本文 v1.59，R-103 A2 原版本镜像与创建限额离线核验固化于本文 v1.60，R-103 A3 身份及隔离证据离线核验固化于本文 v1.61，R-103 A4 原目标撤权与审计离线核验固化于本文 v1.62，R-105 管理员沙箱台账只读列表固化于本文 v1.63，R-106 单条沙箱台账只读详情固化于本文 v1.64，R-113 A 验证端本地双源适配固化于本文 v1.65，R-113 B/C 生命周期本地业务入口固化于本文 v1.66，R-117 历史事件查询固化于本文 v1.67，R-132 历史与 SSE 消费细则固化于本文 v1.68；R-015 前端测试栈增补按原文另行升版） |
| 技术基线 | Python ≥3.12 · FastAPI · Pydantic v2 · PostgreSQL 16 · React 18 + TypeScript · Docker Compose |
| 本文定位 | 生产骨架的物理模型、接口契约、实时通道、异常闭环；不替代需求文档，不新增业务需求 |
| 变更规则 | 与 brief【已确认】冲突之处在 §6 显式上报；两文档矛盾只上报不静默；契约字段以本文 v1.68 锁定 |

**D-06 标注（决议原文）**：brief §2.4“任务生命周期”仍为【倾向】。本文采用的任务队列、重试（默认 2 次、退避 1s/3s）、优先级、同 `(session, agent)` 串行、重启 running→queued 等，均为**当前采用的默认实现方案**，不是已确认需求基线；如需固化为长期约束，须由需求方确认后升版 brief。

### 0.1 全局契约约定

- 字段名 `snake_case`；JSON 枚举值小写 `snake_case`；错误码大写常量。
- ID 统一 `{前缀}_{ULID}`，应用层生成，数据库 `TEXT`；时间 ISO-8601 UTC，数据库 `TIMESTAMPTZ`。
- 分数 `NUMERIC(5,2)` 0–100；权重 0–1、四位小数；Elo `NUMERIC(7,2)`。
- REST 前缀 `/api/v1`；SSE `/api/v1/events/stream`；终端 WS `/ws/sandboxes/{sandbox_id}/terminal`；HTTP 靶场 `/range/{sandbox_id}/...`。
- 成功直接返回资源或 `Page<T>`；失败统一 `ApiError`。
- 鉴权：`Authorization: Bearer <JWT>`（HS256；claims：`sub=user_id`、`role`（仅展示，不授权）、`exp`、`jti`、`pwd`）。`pwd` = HMAC-SHA256(`CYBERLAB_JWT_KEY`, users.password_hash) 的 hex 前 16 个字符。**每次请求必须回查 DB 的 `users.status` 与 `users.role`，授权只用 DB 角色（B-08/遗漏-05）**；禁用立即失效。local 用户（`users.password_hash` 非空）每个请求必须用 DB `users.password_hash` 重算 `pwd` 并与 JWT 比对：缺失或不匹配 → 401 `UNAUTHENTICATED`（不新增错误码）；OIDC 用户 `users.password_hash` 为空则跳过该比对。改密导致 `password_hash` 变化时旧 token 立即失效（R-034 D2，取代 R-023③“改密后旧 token 至 exp 有效”）。
- JWT 默认 8h 可配（`auth.jwt_expires_seconds=28800`）；v1 无 Refresh Token、无 jti 黑名单；过期返回 401 `TOKEN_EXPIRED`，前端重新登录。
- 请求级 DB 会话：任何新路由注入 DB session 必须使用 `Depends(get_db_session, scope="function")`，保证事务 commit 在响应发出前完成；不得使用默认 request scope（F1/R-034）。
- 数据权限：学生仅本人；教师仅本班；管理员全量；越权统一 403，不泄露资源是否存在。
- 智能体之间禁止直接 import；只经 Dispatcher 任务、黑板、事件三通道（brief §2.2）。API 进程可同步调用单个智能体纯库函数（A-04，见 §1.4）。
- **所有通往 LLM 网关的请求必须经过 DataSanitizer（fail-closed）**；任何绕过均视为架构缺陷。

### 0.2 v1.2 变更摘要

- 新增场景 `spec_json` JSON Schema 与 web_attack / log_analysis 完整种子（A-01，§2.7/§2.8）。
- 新增实战分确定性公式与 Elo 参数表，全部系数入 `system_config`（A-02/A-03，§5.9/§5.10）。
- 进程模型定为模式 (a)：智能体为纯库；同步交互走 API，耗时任务走 worker；`llm_calls.task_id` 可空、增 `session_id`（A-04，§1.4/§2.2）。
- 每会话独立网络 `range_internal_{sandbox_id}`；code_exec `network=none`；对账回收孤儿网络（A-05，§1.2/§4.6/§5.7）。
- web 加入 `range_ctl`，Nginx 直反代 `/range`；短期签名 Cookie 绑定 sandbox_id+student_id（A-06，§1.2/§3.3/§3.10）。
- log_analysis 复用 `sim_runs` 承载提交，新增数据集/提交/查看接口（A-07，§3.3/§3.4/§4.7）。
- 新增 Sandbox Manager 内部 API 与 HMAC-SHA256 签名契约（A-08，§3.10）。
- 补齐路由引用全部 TS/Pydantic 类型；权重仅 class>global；process_penalty 语义精确化；aborted 自动评估与 `retry-evaluation`（A-09~A-12，§3/§5.3/§5.9）。
- B-03~B-09、C-01~C-16、D-05、D-06、遗漏-01~06 全部落地；详见 §6 决议映射与冲突协调。

### 0.3 v1.3 变更摘要（S-01~S-18 固化 + DoR）

- 版本升 v1.3；S-01~S-18 全部由“待确认”改为【已拍板·2026-12-04 固化】，逐条登记固化章节（§6.2）并核验（§6.4）。
- §5.9 评分算法按 S-02/S-03/S-04/S-18 原样固化：web 三源公式（flag 40%/alignment 40%/engagement 20%）、log 三源公式、缺失归一化、字段级算例与 Pydantic 输出模型。
- §5.17 新增“靶场镜像构建规范”（S-11）：Dockerfile USER/非 root、flag root:root 0400、root 引导后降权、受限 flagd 读取、禁 env 注入、验收命令。
- §2.3.2 全量 system_config 迁移种子（S-15），逐条 INSERT，覆盖 C-16 配置语义表全部 config_key。
- §2.2 补强 terminal_tickets（S-08）：student_id 索引、consumed CHECK、列注释；system_config 增 key 格式 CHECK 与 updated_by 索引。
- §3.8 核验 S-16 七个事件在 EventType 枚举与 payload 表中的字段级定义，并增 §3.8.1 固化核验表。
- 文末追加 §7 阶段三开工前置检查表（DoR），P0/P1 全部 `[x] 已闭合`。

### 0.4 v1.4 变更摘要（R-004）

- 版本升 v1.4；§3.5 补齐全部响应视图 Pydantic 模型：§3.4 的 95 个 TS 接口除 `Page<T>` 泛型外全部有同名同字段 Pydantic 类，另增 §5.9.1 的 `PracticalBreakdown` 与六个分量组件类，合计 101 个契约类；C-06 预期由 NI（`VIEWS_NOT_EXPANDED(52)`）转 PASS（94 对）。
- 显式响应模型为后端唯一 schema 源（`extra=forbid`）：OpenAPI 产物由代码生成并提交锁定（新增 §5.18）；前端类型以生成物锁定，§3.4 为人工可读参考；冲突以 §3.4/§3.5 为准。
- 新增 §5.18“OpenAPI 生成与前端类型锁定”：生成器命令、排除规则、WS 扩展、CI 漂移检查与 C-04/C-07/C-08 语义。
- §1.3 登记已批准 dev 依赖 pytest-cov（D-01）；§2.4 新增第 10 条“迁移契约测试库隔离”（R-008，2026-12-05 用户批准：唯一临时库 + finally DROP + 严禁对配置库 downgrade）。
- §2 SQL、§3.3 路由表、§3.8 事件、§5.9 公式均未改动（R-004 不改变既有契约）。

### 0.5 v1.5 变更摘要（R-012/R-013/R-014）

- R-012 错误码：§3.2 新增 401 `INVALID_CREDENTIALS`、422 `INVALID_PASSWORD`、422 `INVALID_CONFIG_VALUE`；§3.3 auth 与 system-config 路由同步语义，§5.13 配置值非法指明错误码；phase1 US-001 回写。
- R-013 effect_scope：§5.13 由示例改为 41 键规范表（键集与 §2.3.2 种子一致）；`sandbox.lease_ttl_seconds` 裁为 `snapshot`、`session.max_active_per_student` 裁为 `immediate`（存量不追溯），§2.3.3 同步并登记冲突。
- R-014 GRANT 迁移：§2.6 增补逐表单条 GRANT、SCHEMA 授权/回收、序列授权与 C-18 当前口径（仅证明无多授权，少授权检测另立 audit 任务）。

### 0.6 v1.6 变更摘要（R-016/R-017）

- R-016 后端版本：镜像/测试/审计/锁文件生成统一 Python 3.12（R-002、R-016）；3.14 不得用于这三类用途；§1.3 后端行状态由“倾向”改为“已确认”，Pydantic v2 仍为唯一 schema 源。
- R-017 W/events：§2.6 明确 `W=INSERT`（仅追加，不授 UPDATE/DELETE）、`R+W=SELECT+INSERT` 与 `RW` 区分；`evaluation_revisions`×api 改 `R+W`；`events` 收窄为 api `R+W`、worker `W`、sandbox_manager `W`、llm_gateway `-`；同步 0003 计数（25 表 58 条表级 GRANT + 42 个 `-` 格显式 `REVOKE ALL`）与 W1-T07 任务包。

### 0.7 v1.7 变更摘要（R-021 用户名纯数字规则）

- R-021 取代 R-020 的 username 变体部分：用户名一律为纯数字字符串，长度 1–15、非空，正则 `^[0-9]{1,15}$`；学生学号、教师工号、管理员账号同一规则；全链路按字符串处理，保留前导零，禁止转整数/数值归一化、trim 或 Unicode 归一化。
- 删除 A/B 变体、advisory lock、应用层 `lower()` 查重与“DB 本身不保证该点”的注记；纯数字无大小写问题，`ux_users_username` 唯一索引足以防重。不改 DDL/迁移（`VARCHAR(64)` 保持），DB CHECK/函数索引列为 P3 备选（§6.6）。
- 新增 §5.19 用户名规则；同步 §2.2 users 说明、§3.2 400/401/409 语义、§3.3 auth/login 与 `POST /admin/users`、§3.4/§3.5 `LoginRequest`/`UserCreateRequest`（`UserCreateRequest` 1–15 + `^[0-9]{1,15}$`）、§5.14 CSV（BOM/前导零/空白行/`E+` 拒绝）与 §5.18 `PHASE2_VERSION`。
- 不新增错误码：格式非法 400 `VALIDATION_ERROR`（创建入口）；重名 409 `USER_EXISTS`；登录格式不符一律按账号不存在处理（dummy Argon2 + 统一 401 `INVALID_CREDENTIALS`）；403 `USER_DISABLED` 仅在用户名与密码均正确后。

### 0.8 v1.8 变更摘要（R-030）

- §5.19 失败登录用户名日志引用修正：删除悬空的 `governance §5.3.5`，改为 governance §5.3 第 5 条与 §5.5，只记 `<redacted>`，不哈希。
- 新增 `last_login_at` 登录更新语义（见 §3.3 auth 路由注记）。

### 0.9 v1.9 变更摘要（R-034）

- §0.1 鉴权：JWT 增 `pwd` claim（`HMAC-SHA256(CYBERLAB_JWT_KEY, users.password_hash)` hex 前 16 个字符）；local 用户每请求与 DB `users.password_hash` 比对，缺失/不匹配 → 401 `UNAUTHENTICATED`（不新增错误码）；OIDC 用户 `password_hash` 为空则跳过。改密后旧 token 立即失效（取代 R-023③）。
- §5.14 改密：`must_change_password=false` 且旧 access token 立即失效；`PasswordChangeResponse` 不返回新 token，客户端重新登录。
- §0.1 会话作用域：任何新路由注入 DB session 必须 `Depends(get_db_session, scope="function")`，事务 commit 在响应发出前完成（F1）。

### 0.10 v1.10 变更摘要（R-034 D3 / T06b 前置）

- F2：login/change-password 的 Argon2 校验与哈希（含 dummy）移入默认 executor，进线程前 `Semaphore(4)` 限并发；登录先查 per-IP 聚合桶（60/窗口），再查 `(username, ip)` 桶（5/窗口），聚合桶防用户名轮换。
- F3：删除全局 `max_keys` 满表 fail-closed；改 per-IP 登录桶上限 64；sweep 每 `window_seconds` 最多一次；满额只拒该 IP 新 key，窗口滚动恢复，不永久 429。
- F12：IP 只读 `X-Real-IP`；去 `%zone`、IPv4-mapped 归一、`str(ipaddress.ip_address(...))` 规范串；非法/缺失归 `unknown` 单桶。
- F4/F13：Nginx `X-Real-IP` 与 API 不对外发布仍为部署 gate，不写成代码已关闭，T06 维持 CONDITIONAL；成功登录计数造成的 NAT 互锁登记残余风险，本轮不改口径。
- 同步 §3.1 限流行与 §5.18 `PHASE2_VERSION`；41 键表、§5.13 与 `rate_limit.*` 值不变（新增值为模块常量，非配置键）。

### 0.11 v1.11 变更摘要（R-024 / R-044 P0-1）

- §5.13 固化 `ConfigService` 接口、监听、快照校验和游标推进，承接 R-026/R-027。
- §2.5、§2.6、§3.7、§5.4 固化事件写入顺序、全量切换和分阶段验收。

### 0.12 v1.12 变更摘要（T03 阶段 A）

- §2.5、§2.6、§5.4 固化共享写入接口、事务提交归属和提交后通知失败语义，细化分段验收（R-044 P0-1）。

### 0.13 v1.13 变更摘要（T03 A2）

- §5.4 明确提交后通知的返回值及其确认范围，将 T03 A2 拆为事务锁与权限、提交后通知与故障两段验收。

### 0.14 v1.14 变更摘要（R-044 P0-1 / T03 A2-1）

- §2.5、§3.8 固化共享写入入口的载荷校验时点和 `policy.masked` 可见性限制，§5.4 补充对应验收。

### 0.15 v1.15 变更摘要（R-044 P0-1 / T03 B）

- §3.2、§3.3、§3.7 固化 SSE 范围授权、批次复核与游标边界，§5.4 固化真实 PostgreSQL 上的 SSE 读路径验收。同步 §5.18 的契约版本。

### 0.16 v1.16 变更摘要（R-044 Classes C-01～C-09）

- §3.3–§3.5 固化班级和成员管理的角色范围、错误语义、四条写路由的请求头限制及字段校验。
- §2.5、§3.8、§5.4 固化管理员班级变更的事务审计、事件载荷、索引使用与验收。同步 §5.18 的契约版本。

### 0.17 v1.17 变更摘要（R-044 Classes-01）

- §3.3.2、§3.4 和 §5.4 统一建班 `term` 的缺省行为、类型与验收。§5.18 更新契约版本，§6.7 关闭 Classes-01。

### 0.18 v1.18 变更摘要（R-044 Classes B01–B04）

- §3.3–§3.5 固化归档班成员移除的错误优先级、建班及改名的长度规则、建班 ID 格式与两条 POST 的成功状态码。§5.4 增补真实 PostgreSQL 验收，§5.18 更新契约版本，§6.7 关闭 B01–B04。

### 0.19 v1.19 变更摘要（R-044 CSV）

- §3.1、§3.3.2、§3.8.2、§5.14 固化 US-011 成员导入的权限、请求头、审计、文件与逐行处理规则。§5.18 同步版本。

### 0.20 v1.20 变更摘要（R-044 用户管理与账号恢复）

- 按 brief v0.4 与 US-017 固化 §3.3.3 管理员写入、§3.8.3 用户审计与 §5.14 一次性凭据。复用既有表、响应类型与错误码。

### 0.21 v1.21 变更摘要（R-044 四维权重）

- §3.3.4 固化按读取时点选版、事务边界和输入校验，§3.8.4 登记管理员权重审计。沿用 §2.2 既有表和索引。

### 0.22 v1.22 变更摘要（R-044 配额、配置与恢复）

- 固化 §2.4.1 历史来源、§3.3.5 共享版本、§3.8.5 管理员审计、§5.13.1 校验表和 §5.14 动态密码长度。

### 0.22.1 v1.22.1 变更摘要（R-045 会话尝试编号分配）

- PostgreSQL 不允许对聚合结果使用 `FOR UPDATE`。§2.5 复用学生级事务锁，在首次尝试尚无记录时也能串行分配编号。保留唯一约束、尝试消耗规则和响应语义。

### 0.23 v1.23 变更摘要（R-047，#133 D1–D4）

- 固化 §3.3.6 读写权限、发布、审计与准入，§3.8 增加作业审计，§4.7 明确日志场景启动。§2.4.2 列出待迁移目标，不能据此宣称已具备会话去重能力。

### 0.23.1 v1.23.1 变更摘要（R-047 D4、R-048）

- §2.2 同步 0005 物理结构，§2.4.2 保留迁移与验收规则，§3.3.6 明确活动会话超限的重试间隔及存量异常处理。迁移完成不代表已开放会话创建。

### 0.24 v1.24 变更摘要（R-049，#144 D5）

- 在隔离合成测试环境分期接通日志会话，按 §3.3.6 处理尚未开放的 Web 新建请求。§3.2 登记的业务错误码由 58 个增至 59 个，新增的 `SCENARIO_UNAVAILABLE` 仅对应 HTTP 503。路由数量、响应类型、事件与物理结构不变。

### 0.25 v1.25 变更摘要（R-050，#149 D6）

- §3.3.7 明确会话列表的历史读取、换任撤权、越权筛选、时间范围和稳定分页。路由数量、响应字段、事件和物理结构不变。

### 0.26 v1.26 变更摘要（R-051，#154 D7）

- US-010 在隔离合成环境按 §3.3.8 读取日志、提交和核实最新结果。复用原表、事件、错误码和路由。不启用真实数据、部署、评分、会话结束或名额释放。

### 0.26.1 v1.26.1 变更摘要（R-053，E1）

- US-010、US-026、M-07 在隔离合成环境接入 §5.9.3 日志实战分的内部计算。沿用 v1 公式与现有存储，不新增公开接口、不写成绩、不触发会话结束或名额释放。

### 0.27 v1.27 变更摘要（R-054）

- US-007、US-010、US-026，M-01、M-07。隔离合成日志会话按 §3.3.9 分阶段接通结束、任务领取、评价和名额释放。保持既有表结构、角色权限、事件类型与错误码。此处细化 §5.5 当前默认实现，不修改 brief §2.4 的倾向性质。

### 0.28 v1.28 变更摘要（R-056）

- US-007、US-013、M-07。§3.3.10 明确合成日志评价卡两个详情入口的历史授权、证据投影及异常响应。保留原角色、表结构、响应字段及事件边界。

### 0.29 v1.29 变更摘要（R-057）

- §3.3.11 明确本人或本班教师请求合成日志报告草稿的条件。复用 Dispatcher 和现有数据库权限，独立处理已完成的计分及缺证据练习，学生确认另行验收。

### 0.30 v1.30 变更摘要（R-058）

- §3.3.12 明确合成日志报告详情与学生本人确认。可计分和缺证据两类报告均可确认。学生确认保留原始版本，不代替教师评定。

### 0.31 v1.31 变更摘要（R-059）

- §3.3.13 明确合成日志的教师初评、缺分补评、原始报告保留与成绩确认。沿用学生确认前置条件及历史读取范围。仅确认后的评价升为版本 2。

### 0.32 v1.32 变更摘要（R-060）

- §5.8.1 固化隔离、受控入口、单沙箱回收、脱敏、容量与恢复验收。只作防御验收设计，未授权实测、部署或扩权。

### 0.33 v1.33 变更摘要（R-062）

- §3.10.1、§5.7.1–5.7.2 固化首次访问的认证通道、受限原子转换、实例身份、租约边界、并发停止、异常恢复和丢失后重新准入。仅设计和离线合成验收，未授权实施迁移、实测或部署。

### 0.34 v1.34 变更摘要（R-063）

- 细化 §3.10.1 激活依据、最小权限及迁移顺序，§5.7.1–2 分代台账、恢复证明、时限归因、丢失交接与后继唯一性。仅契约与离线合成验收，不改变现行 DDL、授权、采集范围或运行资格。

### 0.35 v1.35 变更摘要（R-065）

- §5.7.2 明确丢失评估固定任务的领取计数及重启例外，仅供设计与离线验收。其他任务沿用各自规则，日志评估仍不消费此任务。

### 0.36 v1.36 变更摘要（R-066）

- §2.4.3–4 固化沙箱分代、意图、执行权、丢失交接与短时依据的目标物理映射。§2.6.1、§3.10.1 仅在设计中增加隔离验证身份，取代普通 SM 直接执行激活的方案。保持 0005 现状，不执行迁移或授权。

### 0.37 v1.37 变更摘要（R-067、R-052）

- 按[隔离测试库专项范围](tasks/W3-db-scope.md)分批落实 §2.4.3。§2.4.5 仅定义 0006 的两个归属唯一键，§2.2 仍为 0005 物理基线。§2.6.1 区分测试域权限上限和实际授权。

### 0.38 v1.38 变更摘要（R-068、R-052）

- §3.3.14 明确已有会话详情的历史读取范围、拒绝顺序及分期投影。沿用 0005 和原响应模型，不新增路由、权限或运行入口。

### 0.39 v1.39 变更摘要（R-068、R-052）

- §3.10.2 定义 Sandbox Manager 内部的 RangeRuntime 单资源只读观察协议，先用合成证据验证归属和故障分类。保持原部署、授权和对外接口。

### 0.40 v1.40 变更摘要（R-068、R-052）

- §3.10.3 细化同代历次领取的离线核验，保留 §5.7.1 双重独立证据和实际恢复门禁。

### 0.41 v1.41 变更摘要（R-068、R-063）

- §3.10.4 细化清理退避时点的离线核验。保持同代共享预算和原有故障恢复条件。

### 0.42 v1.42 变更摘要（R-068、R-056、R-052）

- §3.3.15 固化班级日志评价列表的历史授权、筛选分页和逐项投影，保持既有角色范围。

### 0.43 v1.43 变更摘要（R-068、R-058、R-052）

- §3.3.16 固化已确认日志报告的历史列表，沿用既有详情与本人确认依据，保留原有评定条件。

### 0.44 v1.44 变更摘要（R-068、R-063、R-066）

- §3.10.5 固化中断后逐资源合成证据的范围、核验顺序和待核条件，保留真实恢复与退占门禁。

### 0.45 v1.45 变更摘要（R-068、R-063）

- §3.10.6 细化 range 心跳超时后的终态、事件和一次退占的同事务核验与独立补读。

### 0.46 v1.46 变更摘要（R-068、R-063）

- §3.10.7 固化 range 重启后租期与心跳的离线判定，沿用 §5.7.1 的原起点、已提交期限及两阶段顺序。

### 0.47 v1.47 变更摘要（R-068、R-063）

- §3.10.8 固化 range 启动期限与重启后原结果的离线核验，区分未完成、已提交和提交未知，按原锁后判定时刻核对截止点。

### 0.48 v1.48 变更摘要（R-068、R-063）

- §3.10.9 固化原创建步骤中断后的离线核验，先核启动期限与全部领取，再精确观察并独立回读，结果不授予重试权。

### 0.49 v1.49 变更摘要（R-068、R-062、R-063）

- §3.10.10 固化已就绪 range 实例重启后的原状态和停止竞争核验，保留首个合法停止事实，按锁后生效租约重判旧扫描。

### 0.50 v1.50 变更摘要（R-068、R-062、R-063）

- §3.10.11 固化已提交续租意图的历史结果核验，以原锁后时刻复核两阶段期限、原状态、活动时间、适用配置及同次续租事件。

### 0.51 v1.51 变更摘要（R-068、R-062、R-063）

- §3.10.12 联验重启等待期间的有序续租历史与锁后当前投影，复用原状态、停止竞争及逐笔原结果核验。

### 0.52 v1.52 变更摘要（R-068、R-062、R-063）

- §3.10.13 核对本代唯一停止提交、历次回读和锁后当前投影，识别两份当前记录共同偏离首笔的情形。保留 §3.10.10 原有前置和判据。

### 0.53 v1.53 变更摘要（R-073、R-068、R-063）

- §3.10.14 在同一截止时刻联验首笔停止和终态退占，拒绝两侧分别成立但归属、意图、事务或时序矛盾的组合。保留两侧独立判据。

---

## 1. 总体架构

### 1.1 组件分层图

```mermaid
flowchart TB
  subgraph CLIENT["客户端（浏览器）"]
    STU["学生工作台"]
    TEA["教师看板"]
    ADM["管理页"]
  end
  subgraph EDGE["接入层"]
    WEB["web：React 静态站 + Nginx<br/>platform + range_ctl 双网络"]
    API["api：FastAPI REST / SSE / WS 接入"]
  end
  subgraph ORCH["编排层"]
    DISP["worker：自研 Dispatcher + 智能体执行"]
    BUS["EventBus：events 落库 + LISTEN/NOTIFY"]
  end
  subgraph AGENTS["六个智能体（纯库，禁止互相 import）"]
    P["M-03 profile"]; T["M-04 tutor"]; S["M-05 simulation"]
    C["M-06 coder"]; V["M-07 evaluator"]; R["M-08 reporter"]
  end
  subgraph SEC["安全内核（独立包）"]
    PG["PolicyGuard：pre/post + 留痕"]
    DS["DataSanitizer：去 PII + 拦截 flag"]
  end
  subgraph SBX["靶场控制面"]
    SM["sandbox_manager：唯一 Docker socket"]
    RP["range_proxy：终端 / HTTP 代理"]
    NET["每会话网络 range_internal_{sandbox_id}<br/>internal=true"]
    DK["Docker Engine：靶场 / code_exec 容器"]
  end
  subgraph DATA["数据层"]
    DB[("PostgreSQL 16")]
  end
  subgraph LLM["LLM 出口"]
    GW["llm_gateway：OpenAI-compatible 唯一出口"]
    PR["DeepSeek / 校方 vLLM / mock"]
  end
  STU --> WEB; TEA --> WEB; ADM --> WEB
  WEB --> API
  WEB -->|"/range 直反代"| RP
  API --> DISP; API --> BUS; API --> DB
  API -->|"同步：tutor/sim"| AGENTS
  DISP --> AGENTS; DISP --> DB
  AGENTS --> PG; AGENTS --> GW; AGENTS --> DB
  GW --> DS; DS --> PR
  SM --> DB; SM --> BUS; SM --> DK
  RP --> SM; RP --> NET; NET --> DK
  BUS --> API
```

关键约束：

1. `api`/`worker`/智能体不挂 Docker socket；只有 `sandbox_manager` 挂载。
2. 智能体不直接访问互联网、不持有模型 key；唯一模型出口 `llm_gateway`；网关 ingress 强制 DataSanitizer，fail-closed。
3. `PolicyGuard` 在智能体输入前与输出后确定性执行，不用 LLM 判定，每次拦截留痕。
4. 事件先写 `events`，提交后 `pg_notify`；SSE 只读推送，可按 `seq` 重放。
5. 靶场容器只接入本会话独立 internal 网络；`range_proxy` 动态接入该网络；`code_exec` 使用 `network=none`。

### 1.2 部署拓扑与 Docker Compose 服务清单

R-066 的[单 VM 合成隔离准备](tasks/W3-sandbox-infrastructure-preparation.md)仅为候选设计。未批准部署、安装或修改宿主策略。T06 仍为 CONDITIONAL，auth 不部署，拓扑变化重验 F4。下表保留原服务职责，验证身份隔离和控制密钥分离按 §2.6.1、§3.10.1 另验。

| 服务 | 镜像/命令 | 网络 | 对外端口 | 卷 / secrets | 依赖 / 健康检查 | 职责 |
|---|---|---|---|---|---|---|
| `web` | `docker/web.Dockerfile`（Node 构建 + Nginx） | **platform + range_ctl** | `80`（生产 `443`） | 静态产物 | 依赖 `api`；`GET /healthz` | React 产物；反代 `/api`、`/ws`、**`/range`（直连 range_proxy）** |
| `api` | `docker/api.Dockerfile` | platform | 不发布 | `config_data:ro`、DB 凭据 secret | `postgres` healthy、`migrate` 完成 | REST/SSE/WS 接入、鉴权、同步 tutor/simulation、读模型 |
| `worker` | 同 api 镜像，`python -m cyberlab.main_worker` | platform | 无 | `config_data:ro`、DB 凭据 secret | 同上 | Dispatcher、evaluator/coder/reporter/profile、沙箱任务编排 |
| `sandbox_manager` | `docker/sandbox_manager.Dockerfile` | platform + range_ctl | 不发布 | `/var/run/docker.sock:ro`、`config_data:ro`、`sm_api_*` secrets | Docker socket 可用性检查 | 容器/网络生命周期、对账、执行桥、终端票据消费、审计 |
| `range_proxy` | `docker/range_proxy.Dockerfile` | range_ctl + 动态会话网络 | 不发布 | `range_cookie_key` 与本调用方专用 `sm_api_range_proxy_key` secret | 依赖 `sandbox_manager` | 终端字节流、HTTP 反代、Cookie/票据校验；不持有 Docker socket |
| `llm_gateway` | `docker/llm_gateway.Dockerfile` | platform | 不发布 | `llm_gateway` DB secret、provider key | `GET /healthz`；provider 可达性 | 唯一 LLM 出口；DataSanitizer、tier 路由、记账、熔断 |
| `postgres` | `postgres:16` | platform | 不发布 | `pgdata`、初始化 role 脚本 | `pg_isready` | 业务数据、队列、事件流 |
| `migrate` | 同 api 镜像，`alembic upgrade head` | platform | 无 | **独立 DDL 账号 secret** | 一次性任务 | 迁移、角色/权限、默认权重与 system_config 全量种子（S-15，§2.3.2） |

网络：

| 网络 | internal | 成员 | 说明 |
|---|---|---|---|
| `platform` | 否 | web、api、worker、sandbox_manager、llm_gateway、postgres | 平台内部互通；仅 web 发布端口 |
| `range_ctl` | 否 | **web**、sandbox_manager、range_proxy | 控制面；web 经 Nginx 直连 range_proxy；不挂靶场容器 |
| `range_internal_{sandbox_id}` | **是** | range_proxy（动态第二接口）、该会话靶场容器 | **每会话独立创建**；无默认网关、禁出网、不发布端口 |
| `none`（code_exec） | — | code_exec 临时容器 | `network_mode=none`，无任何网络接口 |

部署要点：

- web 双网络是 A-06 的硬要求：浏览器 `/range/...` 顶级导航由 Nginx 直接 `proxy_pass http://range_proxy:8080`，不经过 api 转发，避免 platform→range_ctl 不可达。
- 靶场容器创建时由 Sandbox Manager 创建 `range_internal_{sandbox_id}` 并挂 label；`range_proxy` 在进入 ready 前完成接入、destroy 时断开；销毁后删除网络并纳入对账（A-05）。
- `llm_gateway` 是唯一可出网访问模型端点的进程；其余容器生产以宿主机 egress 规则禁出网。
- `config_data` 挂载 `config/`（tier 映射、PolicyGuard 规则）；配额/TTL/预算/公式系数等落库 `system_config`，ConfigService 启动读库 + LISTEN 热加载（C-04/C-16）。
- 数据库、LLM 网关、Sandbox Manager、range_proxy 均不发布宿主机端口；终端票据 60s 且一次性；`/range` 使用短期签名 Cookie（A-06/B-03）。
- 所有服务使用独立 DB 账号（B-05，见 §2.6）；迁移由独立 DDL 账号执行。
- 生产 secrets：`jwt_key`、`flag_key`、`range_cookie_key`、`sm_api_<caller>_key`、DB 各角色密码、provider key 均以 Docker secrets 文件注入，不写 env 明文、不进代码库。

### 1.3 技术选型确认表（对照 brief §4）

| 层 | 选型 | brief 状态 | 本文落地 |
|---|---|---|---|
| 后端 | Python 3.12（镜像/测试/审计/锁文件统一）· FastAPI · Pydantic v2 · asyncio | 已确认 | 容器与本地测试/审计/锁文件统一 3.12（R-002、R-016）；3.14 不得用于这三类用途；Pydantic v2 为唯一 schema 源 |
| 数据库 | PostgreSQL 16 | **已确认 Q-01** | Compose 内置；SQLAlchemy 2.0 async + asyncpg；Repository 隔离；5 个服务级 DB 角色 |
| 迁移 | Alembic | 工程手段 | 单一线性版本；种子迁移幂等；独立 DDL 账号执行 |
| 调度 | 自研 Dispatcher（priority 队列 + worker） | **已确认 Q-08** | PostgreSQL `FOR UPDATE SKIP LOCKED`；不引入 Redis/Celery/LangGraph |
| 前端 | React 18 · TS · Vite · TanStack Query · Zustand · Tailwind · Recharts · xterm.js | 倾向 | 同 brief；类型由 OpenAPI 生成后人工锁定 |
| 实时 | SSE（事件）+ WebSocket（终端） | 倾向 | SSE 带 `Last-Event-ID`；WS 仅终端；推演走 SSE |
| 容器 | Docker SDK（docker-py）· label · 平台侧代理 | 倾向 | 仅 sandbox_manager 持 socket；`RangeRuntime` 适配层；每会话网络 |
| LLM | OpenAI-compatible · DeepSeek · provider 可插拔 | **已确认 Q-09** | `llm_gateway` 统一 `/v1/chat/completions`；mock 离线可演示 |
| 鉴权 | JWT HS256 · 认证抽象预留 OIDC | **已确认 Q-12** | 8h 可配；无 refresh/黑名单；每请求 DB 回查 role/status；OIDC 仅字段预留 |
| 测试 | pytest · pytest-asyncio · pytest-cov · ruff · mypy | 工程手段 | pytest-cov 为已批准 dev 依赖（D-01，2026-12-05）；覆盖率门槛见 governance §6.2；迁移契约测试库隔离见 §2.4.10 |
| 安全 | DataSanitizer 红线 · Token 熔断 | **已确认 Q-13 / Q-09** | 网关强制中间件；10k 会话预算软/硬阈值；DB 最小权限 |
| 部署 | docker-compose 单机；三网络 | **已确认** | platform / range_ctl / 每会话动态 internal 网络 |
| 测试 | 契约测试 + 沙箱异常兜底优先 | 倾向 | Pydantic↔OpenAPI↔TS 契约审计；三件套 e2e；flag 文件注入验收 |

### 1.4 进程模型与执行归属（A-04 模式 a）

- 六个智能体实现为**纯库**（`agents/*`），不监听端口、不直接收发消息；同一份库被 API 进程与 worker 进程按用例调用。
- 三通道约束的准确边界：智能体之间禁止直接 import/调用；**API 进程可直接调用单个智能体纯函数**处理同步交互；跨智能体协作仍只经任务、黑板、事件。
- 同步（API 进程）：
  - tutor 的 `chat`/`hint`（含 PolicyGuard、提示阶梯、LLM 调用、消息落库）；
  - simulation 的 `actions`/`counterfactual`（推演规则、对齐、事件落库）；
  - 只读查询类（profile 读取、场景裁剪、评估/报告读取）。
- 异步（worker/Dispatcher）：
  - `sandbox_provision` / `sandbox_destroy` / `sandbox_reconcile`；
  - evaluator（评估、重算、aborted 补评估）、coder（代码生成+静态检查+执行）、reporter（报告草稿）、profile refresh；
  - 任何预计超过 API 请求预算（默认 5s）或需要重试/幂等的任务。
- `llm_calls` 记账：`task_id` 可空；同步路径写 `session_id`，异步路径两者都写；预算按 `session_id` 聚合；系统级调用默认不调用 LLM，确需时以虚拟 task 承载（`task_id` 非空），禁止 `task_id` 与 `session_id` 同时为空（CHECK `ck_llm_calls_context`）。
- API 同步调用智能体时，LLM 仍只经 `llm_client → llm_gateway`，不绕过 DataSanitizer。

### 1.5 后端模块地图（目录从略，职责固定）

```text
backend/src/cyberlab/
├─ main_api.py / main_worker.py / main_sandbox_manager.py / main_llm_gateway.py
├─ common/ db/{models,repositories,session} api/{deps,middleware,v1,schemas}
├─ realtime/{sse.py,terminal_ws.py} events/{store,bus,types}
├─ domain/{auth,classes,scenarios,sessions,evaluations,reports,quotas,log_analysis}
├─ agents/{base,profile,tutor,simulation,coder,evaluator,reporter}
├─ sandbox_manager/{state_machine,runtime,reconciler,quota,terminal_bridge,labels,network_manager,internal_api}
├─ llm_gateway/{app,tier_router,providers,usage,budget}
├─ security/{data_sanitizer,policy_guard}
├─ dispatcher/{queue,worker,retry,idempotency,handlers}
├─ blackboard/（命名空间与写权限校验）
└─ llm_client/（只指向网关）
frontend/src/{app,api,realtime,stores,features/{auth,student,teacher,admin},components,lib}
tests/{unit,contract,integration,e2e}
```

隔离规则：`agents/*` 只能依赖 `agents/base`、`common`、`security`、`llm_client`、Repository 接口；`sandbox_manager` 只被 dispatcher handlers 与 api 经内部契约调用；`llm_gateway` 不导入智能体。

---

## 2. 数据库物理设计

### 2.1 建表约定

- 全部业务主键 `TEXT`；`{前缀}_{ULID}` 应用层生成；时间 `TIMESTAMPTZ` UTC。
- 枚举 `TEXT + CHECK`，不用原生 ENUM；JSONB 用于场景规格、黑板、事件 payload、证据、权重配置/快照、flag 摘要。
- 外键默认 `ON DELETE RESTRICT`；会话/报告/评估不物理删除；所有外键列建索引。
- `weight_configs` 即 brief Q-02 强化的 Evaluation_Config：含 `class_id` 与 `config_json`；四维权重只在 `config_json`，DB 强校验四键、0–1、和=1.0000。
- 本版共 **25 张表**（D-02 计数规则：新增 `terminal_tickets` 后由 24→25，后续新增必须同步本计数与审计脚本）。
- `terminal_tickets` 为 B-03/S-08 固化的第 25 张表；DDL 见 §2.2 表 25，含一次性消费 CHECK、student_id 索引与列注释。`system_config` 的 `config_key` 受格式 CHECK 约束，`updated_by` 外键建索引。
- v1.2 相对 phase1 §4 的物理调整均为已拍板决议，逐条登记于 §6。

### 2.2 完整建表 SQL

```sql
BEGIN;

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
    client_request_digest VARCHAR(64),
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
CREATE UNIQUE INDEX ux_sessions_student_request ON sessions (student_id, client_request_digest);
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
COMMENT ON COLUMN sim_runs.state_json IS 'web: 推演状态；log: {dataset_id,randomization_seed,submission{version,submission_id,client_seq,items},submitted_at}；初始 dataset_id 取 public.dataset.dataset_id，randomization_seed 与本次随机生成的 seed 相同，submission 与 submitted_at 初始均为 null；禁止整包下发';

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

COMMIT;
```

> **用户名规则（R-021）**：`users.username` 为纯数字字符串 1–15 位（`^[0-9]{1,15}$`），按字符串处理并保留前导零；`VARCHAR(64)` 与 `ux_users_username` 唯一索引不变，不新增 DB CHECK/函数索引（P3 备选见 §6.6）；应用层校验见 §5.19。

### 2.3 默认权重与系统参数种子

#### 2.3.1 默认权重行（brief Q-02 默认 50/20/15/15）

```sql
INSERT INTO weight_configs (
    weight_config_id, scope, class_id, config_json, version, is_active, effective_from, created_by, created_at
)
SELECT 'wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z', 'global', NULL,
       '{"practical":0.5000,"innovation":0.2000,"teamwork":0.1500,"literacy":0.1500}'::jsonb,
       1, TRUE, now(), NULL, now()
WHERE NOT EXISTS (SELECT 1 FROM weight_configs WHERE scope = 'global' AND is_active = TRUE);
```

#### 2.3.2 system_config 迁移种子（S-15，逐条 INSERT）

> 迁移文件：`backend/alembic/versions/0002_seed_system_config.py`（`alembic upgrade head` 执行）。每条 `ON CONFLICT (config_key) DO NOTHING`，重复执行幂等；禁止在 Python 代码写死。`evaluation.*`/`elo.*`/`scenario.default_difficulty_elo` 为 A-02/A-03/S-02/S-04/S-05 固化参数。

```sql
-- 评分公式（A-02 / S-02 / S-03 / S-04 / S-18）
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.web_weights', '{"flag":0.40,"alignment":0.40,"engagement":0.20}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.log_weights', '{"suspicious_source":0.3333,"timeline":0.3333,"remediation":0.3334}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.engagement', '{"artifact_weight":0.5,"dialogue_weight":0.5,"artifact_target":2,"dialogue_target":5,"artifact_bonus":0.5,"executed_credit":1.0}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.process_penalty', '{"block_weight":5,"mask_weight":2,"cap":20}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.log_match', '{"timeline_tolerance_seconds":60}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('evaluation.min_available_components', '2'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- Elo（A-03）
INSERT INTO system_config (config_key, config_json) VALUES ('elo.k_factor', '32'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('elo.hint_multiplier', '0.5'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('elo.initial', '1500.0'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('elo.level_thresholds', '[1300,1500,1700,1900]'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 场景默认（S-05）
INSERT INTO system_config (config_key, config_json) VALUES ('scenario.default_difficulty_elo', '1500'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 会话/沙箱/配额（C-15 / C-16）
INSERT INTO system_config (config_key, config_json) VALUES ('session.max_active_per_student', '2'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.start_timeout_seconds', '120'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.lease_ttl_seconds', '3600'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.lease_max_seconds', '14400'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.heartbeat_grace_seconds', '180'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.reconcile_interval_seconds', '60'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('sandbox.default_limits', '{"cpu_cores":1.0,"memory_mb":512,"pids_limit":256}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('quota.max_range_per_student', '1'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('quota.max_code_exec_per_student', '1'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('quota.max_host_sandboxes', '20'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- LLM 预算/熔断/路由（A-04 / Q-09 / B-09）
INSERT INTO system_config (config_key, config_json) VALUES ('llm.token_budget_per_session', '10000'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('llm.soft_threshold_ratio', '0.8'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('llm.circuit_breaker', '{"failures":5,"window_seconds":60}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('llm.tier_map', '{"fast":"flash","standard":"flash","strong":"pro"}'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 认证（B-07/B-08）
INSERT INTO system_config (config_key, config_json) VALUES ('auth.jwt_expires_seconds', '28800'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('auth.password_min_length', '8'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 对话伴学（C-14）
INSERT INTO system_config (config_key, config_json) VALUES ('tutor.hint_cooldown_seconds', '90'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('tutor.hint_max_level', '3'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('tutor.recent_messages', '12'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 终端/代理（B-03/A-06/S-17）
INSERT INTO system_config (config_key, config_json) VALUES ('terminal.ticket_ttl_seconds', '60'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('range.cookie_ttl_seconds', '1800'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('range.body_limit_bytes', '10485760'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('range.upstream_timeout_seconds', '30'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 评定/导入（Q-04/C-10）
INSERT INTO system_config (config_key, config_json) VALUES ('grading.deadline_days', '7'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('csv.import_max_rows', '500'::jsonb) ON CONFLICT (config_key) DO NOTHING;
-- 限流（B-09/C-16）
INSERT INTO system_config (config_key, config_json) VALUES ('rate_limit.window_seconds', '60'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('rate_limit.login_per_minute', '5'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('rate_limit.flag_per_minute', '10'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('rate_limit.tutor_per_minute', '20'::jsonb) ON CONFLICT (config_key) DO NOTHING;
INSERT INTO system_config (config_key, config_json) VALUES ('rate_limit.code_per_minute', '5'::jsonb) ON CONFLICT (config_key) DO NOTHING;
```

#### 2.3.3 C-16 配置语义覆盖核验（节选）

| C-16 条目 | 种子 config_key | 固化值 | 生效语义 |
|---|---|---|---|
| 沙箱创建快照 | `sandbox.default_limits`、`sandbox.start_timeout_seconds` | 1C/512MB/256、120s | ① 仅新 provision |
| 初始 TTL | `sandbox.lease_ttl_seconds` | 3600s | ① 新 provision；续租沿用创建时快照（R-013） |
| 心跳宽限 | `sandbox.heartbeat_grace_seconds` | 180s | ③ 下次续租 |
| TTL 上限/配额 | `sandbox.lease_max_seconds`、`quota.*` | 14400s、1/1/20 | ③ 下次续租 |
| 并发会话 | `session.max_active_per_student` | 2 | ② 新创建立即生效；存量不追溯（R-013） |
| Token 预算/软阈值 | `llm.token_budget_per_session`、`llm.soft_threshold_ratio` | 10000、0.8 | ② 请求级即时 |
| tier/模型映射 | `llm.tier_map` | flash/flash/pro | ② 请求级即时（provider model ID 由 config_data 解析） |
| 限流阈值 | `rate_limit.*` | 60s 窗口、5/10/20/5 | ② 请求级即时 |
| 公式系数 | `evaluation.*` | 40/40/20、1/3、目标 2/5、5/2/20、±60s、最少 2 分量 | ② 下一次评估即时 |
| Elo 参数 | `elo.*` | K=32、×0.5、1500、[1300,1500,1700,1900] | ② 下一次更新即时 |
| 场景默认难度 | `scenario.default_difficulty_elo` | 1500 | ② 场景注册/读取时 |
| 评定截止 | `grading.deadline_days` | 7 | ② 下一次计算 |
| 终端/代理 | `terminal.ticket_ttl_seconds`、`range.*` | 60s、1800s、10MiB、30s | ② 请求级即时 |
| 导入/对账/熔断 | `csv.import_max_rows`、`sandbox.reconcile_interval_seconds`、`llm.circuit_breaker` | 500、60s、5/60s | ② 下一轮执行 |

> 镜像/网络不是 `system_config` 键：镜像由 `scenarios.image_ref` 固定 digest（Q-10），会话网络名由 `sandbox_id` 派生（A-05）；`llm.tier_map` 只存 tier 别名，具体 provider model ID 与 base_url 仍由 `config_data` 提供，二者均按请求级即时生效。

### 2.4 迁移策略（Alembic）

1. 单一线性历史，禁止分支合并；每个迁移只做一件事（建表/索引/种子）；`migrate` 使用独立 DDL 账号，业务账号无 DDL 权限。
2. `alembic/env.py` 使用 async engine；模型元数据集中导入；生产禁止直接 autogenerate 落库，先审查锁表与索引风险。
3. `migrate` 一次性服务在 api/worker 启动前完成 `upgrade head`；失败则 Compose 不启动业务。
4. expand-contract：先加可空列/新索引，再回填，再切读写，最后删旧列。
5. 种子幂等：权重 `WHERE NOT EXISTS`；system_config `ON CONFLICT DO NOTHING`；skills `ON CONFLICT (code) DO NOTHING`。
6. 大表索引 `CREATE INDEX CONCURRENTLY` 时迁移标记 `transactional = False` 单独执行。
7. 每个迁移提供 `downgrade`；数据删除迁移必须附备份步骤，默认不自动回滚。
8. 契约测试在迁移后的空库校验 **25 张表**、全部索引、默认权重行与 system_config 关键键存在；表计数变更必须同步本节与审计脚本（D-02）。
9. `system_config` 种子由 `0002_seed_system_config` 迁移执行，逐条 `INSERT ... ON CONFLICT DO NOTHING`；契约审计脚本校验 §2.3.2 全部 key 存在、类型正确、未被应用代码覆盖。
10. 迁移契约测试库隔离（R-008，2026-12-05 用户批准）：测试从 `CYBERLAB_DATABASE_URL` 派生**唯一临时库**（随机后缀、`TEMPLATE template0` 空库，不得以配置库为模板复制数据），迁移与全部校验在该库执行，测试结束（含失败路径）`finally` DROP 本进程创建的库；**严禁对配置库执行 `downgrade`**（0001 downgrade 会 DROP 25 表，属数据删除迁移，默认不自动回滚）；downgrade 验证仅在临时库执行后再 DROP；`cyberlab_migrate` 为 NOCREATEDB（§2.6），不得为测试授 CREATEDB；含口令 DSN 不得写入日志/报告。

#### 2.4.1 配置历史来源（R-044，0004）

0004 阶段沿用 25 表、80 个命名索引与 §2.6 角色矩阵。0004 承接 0003，不更改种子、表列和授权。仅 API 可写 §3.8.5 保留事件。迁移在安装保护前检查已有保留事件，存在来源无法证明的记录则中止，禁止直接认领。保留旧 aggregate_type='system' 更新通知与其他事件权限。

```sql
CREATE OR REPLACE FUNCTION public.guard_config_history() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog AS $$
BEGIN
    IF current_user <> 'cyberlab_api' THEN
        RAISE EXCEPTION 'configuration history requires API role' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
END;
$$;
CREATE OR REPLACE TRIGGER guard_config_history BEFORE INSERT ON public.events
FOR EACH ROW WHEN (NEW.event_type = 'system.config_revision' OR
    (NEW.event_type = 'system.config_updated' AND NEW.aggregate_type = 'system_config'))
EXECUTE FUNCTION public.guard_config_history();
```

0004 重放须幂等。降级仅限隔离临时库，先 DROP TRIGGER 再 DROP FUNCTION，不删除历史。保留 0003 定点迁移与权限回归，并在真实 head 复验迁移、权限矩阵、重放、降级再升级。验证 worker 与 sandbox_manager 直写上述两类受保护事件均失败，其余既有事件权限不变。

#### 2.4.2 会话请求去重（R-047 D4、R-048）

- 0004 时 sessions 不含请求摘要，25 表共 80 个命名索引。0005 在 created_at 后追加可空的 client_request_digest 列及按学生和摘要去重的唯一索引。旧行保持 NULL，不回填，允许同一学生多条旧行。新建会话按 §3.3.6 写入摘要。
- §2.2 已包含 0005 的最终结构。现行基线为 25 表、81 个命名索引、§2.6 的 125 个表权限单元。C-16 对照 §2.2、0001–0005 迁移与 ORM，增量只计一次，拒绝缺列、类型或索引不符及退回 0004 口径。
- 保留 0001–0004 的历史重放及原检查。升级到 head 后复核列位置、类型、可空性、唯一性、角色和旧行。同学生非空摘要重复须拒绝，跨学生同摘要允许。升级失败不得启动写入口。
- 降级只在隔离临时库验证。存在非空摘要时拒绝丢弃去重记录。空数据回退先删新增索引再删新增列，重升级后复验。未完成物理一致性验收前不得开放会话创建。

#### 2.4.3 沙箱持久化目标模型（R-066，设计）

US-002、US-006、US-009、US-019～021，M-01、M-02。物理映射对应 §5.7.1–2。§2.2 和 §2.6 仍描述 0005 现状。下列新增关系尚未纳入迁移、ORM、授权或审计基线，禁止据此开通入口。实施先按 §3.10.1 另批，再同步核对 D-02、C-16、C-18 与新旧版本重放。

**列和约束约定**

- 业务 ID 沿用 TEXT。generation、intent_id 及对它们的引用为 UUID，属内部关联键。时间列均为 TIMESTAMPTZ。秒数、计数、配额上限和 memory_mb 为 INTEGER，epoch 为 BIGINT。除标记 `?` 的列外均 NOT NULL，TEXT 标识拒绝空串。约束使用显式空值分支，不能让未知条件通过 CHECK。
- PK 为主键，U 为非延迟唯一键。外键删除均 RESTRICT，不级联。每组外键须有相同前导列的索引，已有主键或唯一索引可复用。循环引用只延迟外键和跨行一致性检查，不延迟被引用的唯一键。
- 单行范围与组合用 CHECK，跨行约束用唯一索引、外键及事务末约束触发器。多表写入沿用 §3.10.1 锁序，受影响键在写前串行化，提交时按键重读最终行。不可变列通过更新前比较新旧值保护，业务角色禁止删除、清空历史或关闭约束。

**台账、分代与占位**

| 关系 | 目标物理列 | 完整性 |
|---|---|---|
| sessions 增量 | loss_intent_id?、rebuild_from_session_id TEXT? | 普通会话两列可均为空。保留原请求摘要与尝试唯一键。增 U(session_id,student_id,scenario_id,scenario_version)，供实例归属外键引用。 |
| sandbox_sessions 增量 | current_generation? | 保留原主键与两个按类型部分唯一索引。增 U(sandbox_id,session_id,sandbox_kind,student_id,scenario_id)。新受管行提交时必须指向本台账的代次。 |
| sandbox_generations 标识 | generation、sandbox_id、session_id、sandbox_kind TEXT、student_id、scenario_id、scenario_version INTEGER | PK(generation)，U(sandbox_id,generation)，U(session_id,sandbox_id,generation)。按上两行 U 的原次序分别引用会话与台账，归属不可变。 |
| 同表创建快照 | provisioned_intent_at、image_ref TEXT、cpu_cores NUMERIC、memory_mb、pids_limit、start_timeout_seconds?、lease_ttl_seconds?、lease_max_seconds?、heartbeat_grace_seconds?、max_range_per_student、max_code_exec_per_student、max_host_sandboxes | 与代次同一行，全部不可变。按 §5.13 第 13–16、18–21 键范围及关联检查。range 的四项时限必填，code_exec 不适用的时限留空。 |
| 同表资源与占位 | state TEXT、container_id TEXT?、network_name TEXT?、endpoint_json JSONB?、reserved_at、released_at?、stop_intent_id?、stop_reason TEXT?、error_code VARCHAR(64)?、failed_at?、destroyed_at? | 状态沿用第 9 表及 §5.6。原因与停止意图、原错误与失败时刻分别成对，首次写定。退占只允许从空变为不早于占位的时刻，限已核实无残留的 failed 或 destroyed。 |
| 同表租期 | ready_at?、last_heartbeat_at?、lease_expires_at?、effective_max_seconds?、effective_grace_seconds?、effective_student_limit?、effective_host_limit? | range 达到 ready 时写定起点，生效期限与配额同时必填，首个有效心跳前保留空值。无租期的 code_exec 不得伪造心跳。 |

1. (sandbox_id,current_generation) 指向 sandbox_generations 的同序唯一键，首次写入允许延迟至提交。新代必须同时成为当前代。当前代不能回指历史，只有 code_exec 可在旧代退占提交可见后换代。历史代与已有会话的归属禁止重绑。
2. 对 sandbox_generations 建唯一索引 (sandbox_id) WHERE released_at IS NULL。未退占代必须为当前代。另建未退占的 (student_id,sandbox_kind) 计额索引和 range 可续租态的 (lease_expires_at) 索引。主机计额按 §5.8.1 计全体未退占及未决旧占位，不能仅数 running。
3. 台账的 state、image_ref、container_id、端点、期限和心跳与当前代同事务投影。第 9 表 network_name 表示约定名，range 用本台账专属名，code_exec 为 none。代次表只记实际已核实的专属网络，未取得时为空，不能由约定名推断存在或完成清理。不得将凭据写入端点或标签。

**意图、轮次与执行权**

| 关系 | 目标物理列 | 完整性 |
|---|---|---|
| sandbox_intents | intent_id、sandbox_id、generation、operation TEXT、caller TEXT、request_ref TEXT、registered_at、parameters JSONB、status TEXT、result_code TEXT?、result_state TEXT?、completed_at? | PK(intent_id)，U(generation,intent_id)，U(caller,operation,request_ref)。按 (sandbox_id,generation) 引用实例。原绑定、时间及核准参数不可变。 |
| 同表续租结果 | decided_at?、effective_max_seconds?、effective_grace_seconds?、effective_student_limit?、effective_host_limit?、lease_expires_at? | 仅成功续租须成组写入，配置按该次有效值核验。租期计算仍取本代创建 TTL。重复请求只回读原结果。 |
| 同表清理轮次 | parent_intent_id?、attempt_no?、failure_confirmed_at?、next_attempt_at? | U(parent_intent_id,attempt_no)。父键与轮号仅清理子意图必填，父键按 (generation,parent_intent_id) 引用同代清理根意图，拒绝自指或嵌套子意图。 |
| sandbox_steps | generation、intent_id、step TEXT、attempt_no、epoch、result TEXT?、verified_at? | PK(intent_id,step,attempt_no)。按 (generation,intent_id) 引用意图。轮号与清理子意图一致，其他步骤固定为 0。epoch 从 0 开始，0 表示尚未领取。 |
| sandbox_claims | intent_id、step TEXT、attempt_no、epoch、claimed_at、revoked_at?、outcome TEXT?、revocation_basis TEXT?、revocation_verified_at?、external_result TEXT?、external_verified_at? | PK(intent_id,step,attempt_no,epoch)，前三列引用步骤，epoch 正数。收权依据与核验时刻、外部结论与核验时刻分别成对，已核结论不可覆盖。 |

1. operation 区分创建、续租、停止、清理根、清理轮、对账、丢失及临时执行，status 取 §5.7.1 五态。完成时需结果码及完成时间，适用时写定结果状态。parameters 只容纳原操作必要的非敏感参数白名单，禁止原请求、密钥、票据及自由内容。不可独立核对的重放拒绝。
2. 各代按 generation 分别建创建、停止、清理根的部分唯一索引。提交时须恰有一个创建意图。实例的 (generation,stop_intent_id) 延迟引用对应同代停止意图，停止与清理根一旦登记均不可替换。
3. 清理轮号 0–3 连续且从 0 起。已用重试数取同一根下已登记的最大轮号，后继仅在上一轮确认失败且达到 next_attempt_at 时登记。第 0、1、2 轮确认失败后依次等待 1、3、9 秒，其余情况无下一次时间。待处理索引 (next_attempt_at) WHERE next_attempt_at IS NOT NULL。对账不新增第四轮。
4. step 仅允许 §5.7.1 适用步骤。清理需显式核对容器、端点和网络，未证实释放或不适用均待核。同一步同轮只允许一条未收回领取，建前三列 WHERE revoked_at IS NULL 的唯一索引。每次领取使用新的更大 epoch，收回时先使旧 epoch 失效。所有写回均须在锁内匹配当前有效领取。
5. 收权核实后另验已受理操作的最终结果，外部结论只区分未执行、已终结和未知。未知按待核处理，不写入最终核验结论。前两类才可结束在途核查，仅未执行允许重领原步骤。每次退占检查全部关联步骤及历次领取，不能只读最新 epoch。退占后代次与操作结果均冻结。

**丢失、交接与关联重建**

- sandbox_losses 含 generation PK、loss_intent_id U、session_id、sandbox_id、prior_state TEXT、lost_at 和 reason TEXT。以 (session_id,sandbox_id,generation) 引用实例，(generation,loss_intent_id) 引用同代丢失意图。仅 range，prior_state 限 ready 或 running，reason 固定 sandbox_lost。提交后只读，建立 U(session_id,loss_intent_id) 和扫描索引 (lost_at,generation)。
- sessions.loss_intent_id 允许为空，仅非空值唯一，(session_id,loss_intent_id) 引用上述同序键。空值表示未据此完成交接，写定后禁止修改，须同步满足 aborted、sandbox_failed 及 ended_at=lost_at。原任务、事件和评价按 §5.7.2 在各自提交点核对，禁止清理时删除丢失事实。
- sessions.rebuild_from_session_id 允许为空，仅非空值唯一，自引用 sessions.session_id，禁止自指，插入后不可变。锁后核对已提交的前驱、交接、清理与退占，四项归属一致且新编号严格递增。新旧会话保持独立，禁止回填旧分数或复用旧凭据。

**存量与切换**

- 扩展期允许 0005 旧台账 current_generation 为空。关闭旧写方后核对切换前基线，未映射行一律隔离。独立证明旧资源已完全释放的行只作历史，否则保持原占位。归属或余量未知则停相应准入，禁止同一占位在旧行和新代间重复计数或漏计。
- 仅可核实原归属、必要快照、意图及恢复进度的旧行允许逐行建立唯一映射。锁内同事务转移占位并设置指向。切换后禁止新增空指向或清空指向，不允许未映射的旧行恢复执行。先验证全部引用、占位守恒和无双写，再按 §3.10.1 审查启用及回退。

#### 2.4.4 验证专用记录（R-066，目标）

沿用 §2.4.3 的列与索引约定。系统只为 §3.10.1 的认证、防重和受限事务保存必要状态。业务台账和短时协议记录分开，普通 SM 不能访问后者。使用数据库实时时刻作判断，消息中的 Unix 秒仅在边界转换。记录主键和绑定在提交后不可换绑。

| 关系 | 目标物理列及约束 |
|---|---|
| users、class_members 增量 | 各加 access_version UUID?，仅扩展期未换版存量行允许为空，缺任一版本拒绝签发与验证。锁内逐行补新版本，核验无空值并收紧为 NOT NULL 后方可切换。原账号和班级成员的写方在对应变更事务内触发换版，数据库拒绝直接指定版本、退回历史值或沿用旧版恢复资格。两处版本按 §3.10.1 串接为 auth_version VARCHAR(73)，严格核验两段规范 UUID。 |
| terminal_tickets 增量 | 保留第 25 表及原 ticket_id。增加 ticket_ref UUID? U、generation?、auth_version?。CHECK 限三列全空或全非空，仅经切换前基线证实的存量票据允许三列全空，作为失效历史冻结。插入时强制三列全非空，写入后不可更改。按 (sandbox_id,generation) 引用 sandbox_generations，签发及消费均核对同一学生、会话和 range。consumed_at 只能从空写一次且严格早于 expires_at，不新增 IP 采集。 |
| 验证专区 access_nonces | caller TEXT、nonce UUID、signed_at、accepted_at、purge_after，PK(caller,nonce)。仅验证路径按 §3.10.1 强制校时和唯一占用。按原签名时间含边界保留整个允许窗口，时钟异常或无法确认窗口时停用并保留。 |
| 同区 access_preparations | caller TEXT、access_id UUID、student_id、session_id、sandbox_id、generation、auth_version、port INTEGER、credential_exp TIMESTAMPTZ、challenge UUID、issued_at、expires_at、first BOOLEAN、consumed_at?、purge_after。PK(caller,access_id)，U(challenge)。port 限 1–65535 且须与原场景一致。失效不迟于 §3.10.1 的四项上界。 |
| 同区 access_proofs | evidence_id UUID PK、source TEXT、caller TEXT、session_id、student_id、sandbox_id、generation、auth_version、verified_at、expires_at、registration_xid XID8、consumed_at?、result TEXT?、purge_after。来源限 range 或 terminal。消费时间与结果成对，消费只允许一次，结果限 first 或 already_active。 |
| 同表来源互斥列 | range 组为 access_id UUID?、upstream_status INTEGER?、receipt_digest BYTEA?，由 (caller,access_id) 唯一引用原准备记录，核对状态、挑战及其余绑定。terminal 组为 ticket_ref UUID?、connection_ref UUID?，两列各自唯一，前者引用票据内部 ticket_ref，后者绑定同次实际连接。CHECK 按 source 强制对应组逐列非空、另一组逐列为空，拒绝混填、半填及全空。 |

1. 准备与依据均按 (session_id,sandbox_id,generation) 引用同一实例。学生与版本在签发或验证时锁后比对，不将历史版本外键指向可变的当前版本。验证专区的 caller 限 range_proxy。准备记录只受理一次有效收据，查证沿用原绑定与摘要，只读已提交结果。
2. registration_xid 由库内登记步骤取得当前顶层事务标识，应用不得传值。激活必须在原连接同事务核对该值与当前事务一致，不能把它当作身份凭据。提交时约束检查拒绝未消费的成功依据、孤立消费或缺失结果。回滚不留下可供另一个事务认领的依据。
3. 每张专区表建 (purge_after) 索引。截止后即使未清理也拒绝使用。清除时须严格越过原有效期和所有关联消息的可重放窗口，按依赖先清依据、再清准备，nonce 独立核对。清理接口仅可删除已过窗口的协议行，不碰事件、票据消费历史或业务台账。回退、重启和并发清理不得缩短窗口。
4. 原票据只按既有票据表和交付链路处理。短时记录限内部引用、协议所需绑定和规范收据摘要，不复制票据正文或添加业务内容摘要。禁止将签名、密钥、挑战、凭据或专区行写入日志、事件、指标标签、异常详情、报告或验收附件。

#### 2.4.5 隔离测试库首批归属唯一键（R-067，0006 契约）

US-002、US-006、US-009、US-019～021，M-02。0006 的唯一前驱为 0005。仅在原表增加下列完整、非延迟的 UNIQUE 约束，供 §2.4.3 后续复合外键按原列序引用。

```sql
ALTER TABLE sessions ADD CONSTRAINT uq_sessions_generation_owner UNIQUE (session_id, student_id, scenario_id, scenario_version);
ALTER TABLE sandbox_sessions ADD CONSTRAINT uq_sandbox_sessions_generation_owner UNIQUE (sandbox_id, session_id, sandbox_kind, student_id, scenario_id);
```

- 保留 0001–0005 及全部旧约束、25 表、81 个原命名索引。仅新增两项约束及其各自的支撑索引，不另建重复索引。无新列、分代表、外键、回填、角色或授权变化。§2.6 的 125 个权限单元和序列权限原样复验。
- C-16 对照本节、迁移和 ORM。两表 ORM 各增加同名、同序的 UniqueConstraint。拒绝单侧变更、漏键、多键、错名、错序、可延迟约束或以普通索引、部分唯一索引代替。C-18 和实库矩阵保留 0003–0005 逐版断言，0006 与 0005 同权，拒绝多权或缺权。
- 先独立审计 PR。过渡期只接受完整旧链或完整增量链及各自匹配的 ORM，拒绝跳版、分叉及未知版本。审计合入后才交迁移 PR，迁移合入再锁定 0006。E 未批准，禁止接库、执行迁移或触发实库 CI，学生入口保持关闭。
- E 批准后仅在独占 PG16 的隔离临时库验证空库和合成存量升级。两键同事务添加，第二项失败须整笔回滚至 0005。核对目录中的约束类型、列序、非延迟属性、支撑索引及原数据。两键均含原主键，仅凭重复主键被拒不能证明新约束存在。
- 仅在无后续依赖、无受保护新事实的空白临时库演练降级。逆序按名删除这两个约束，禁止级联，核对恢复 0005 后再升级。不得降级配置库。失败或状态不明时保持关闭并按 §3.10.1 对账。

### 2.5 事务与并发约定

- 会话/沙箱/任务状态变更与对应 `events` 插入同事务；提交后 `pg_notify('cyberlab_events', seq)`。
- **事件写入顺序（R-044 P0-1）**：所有 `events` 写入路径须在首次取号或插入前取得同一事务级锁，持有至提交或回滚。禁止提前取号或绕过该锁。保留 §2.2 的事件表和 `BIGSERIAL` 序列。
- **共享写入接口（T03 阶段 A，brief §2.2 / US-017）**：`append_event(tx, event) -> seq` 接收调用方已开启的业务事务，事件字段与 payload 分别沿用 §2.2、§3.8。入口在该事务内获取统一事务级锁，再从现有 `events_seq_seq` 取号并显式插入 `seq`，返回待提交的 `seq`。
- **写入前校验（R-044 P0-1 / T03 A2-1）**：`append_event` 按 §3.8 校验载荷，并沿用 §3.7 的敏感信息限制及各事件的既有安全限制。拒绝将 `policy.masked` 以 `visibility=student` 写入。各事件沿用 §3.8 所列可见性默认值。校验不通过时拒绝写入，不取号、不插入。
- **事务归属**：调用方负责开启、提交或回滚业务事务，共享入口不隐式提交。业务变更与事件同事务落库或回滚，写入锁持有至事务提交或回滚。
- 班级 PATCH 与成员添加、移除按班级在事务内串行化，授权和归档状态在写入事务中核验。管理员实际变更和 `class.admin_mutation` 通过共享写入接口同事务提交，见 §3.3.2、§3.8、§5.4。
- 创建 session 事务内校验（遗漏-02）：`student ∈ class_members(active)`；`assignment.class_id = class_id`；`assignment.scenario_id = scenario_id`；作业 `status='active'` 且在 `[start_at,due_at]` 窗口；已消耗与暂占尝试之和（§3.3.6） < `max_attempts`；活动会话数 < `session.max_active_per_student`；否则 403/409/422/429 且不建行。
- 会话创建（R-045）：所有创建路径在同一 `READ COMMITTED` 事务中先按学生取得事务级 advisory lock，持有至提交或回滚。取锁语句完成后，另起 SQL 语句执行上述校验与计数，确保等待者能看到前一事务提交的结果。活动会话按该学生所有作业中 `status IN ('provisioning','active','completing')` 的记录计数（C-15）。
- 校验通过后在锁内按同一学生、同一作业的全部历史会话取 `COALESCE(max(attempt_no), 0) + 1` 并插入。`aborted` 不消耗尝试，其编号仍参与取最大值。唯一索引冲突返回 409 `ATTEMPT_CONFLICT`，前端重新查询，不自增。
- 并发验收（R-045）：使用独立数据库连接同时发起两个不同创建请求，其余条件满足。相同学生同一作业无历史且额度充足时，验证编号为 1、2。相同学生跨作业仅剩一个活动名额时，验证一成一拒（429），拒绝方不新增会话或启动事件。首事务回滚时，等待者按已提交记录分配。
- 日志提交（R-051）在一个 READ COMMITTED 事务内先限本人并锁定会话行（FOR UPDATE），再按 §3.3.6 的准入资源顺序锁定授权依据及本会话推演行。等待结束后另起语句按 §3.3.8 复核权限、当前数据库时间和最新提交。所有锁持有至提交或回滚。同一会话的两个写入必须按锁内看到的已提交版本判定。
- 终端票据消费（R-063、R-066）：仅隔离验证路径按 §3.10.1 核实票据全部绑定后，在锁内取数据库实时时刻 T，`UPDATE terminal_tickets SET consumed_at=T WHERE ticket_id=? AND consumed_at IS NULL AND expires_at>T RETURNING ...`；无返回即 401 `TERMINAL_TICKET_INVALID`。
- 黑板更新 `UPDATE ... WHERE session_id=? AND version=?`；失败 409 `BLACKBOARD_VERSION_CONFLICT`。
- 教师评分 `evaluations.version` 乐观锁；冲突 `EVALUATION_VERSION_CONFLICT`；复评次数由 `evaluation_revisions.revision_kind='re_review'` 计数判定。
- 任务幂等：`(requester_id, idempotency_key)` 唯一；JSON 规范化后比较 `input_json`，不一致 409。

### 2.6 数据库角色与权限分层（B-05）

角色：`cyberlab_migrate`（DDL owner）、`cyberlab_api`、`cyberlab_worker`、`cyberlab_llm_gateway`、`cyberlab_sandbox_manager`。`range_proxy` 不直连 DB，只经 SM 内部 API。矩阵符号：R=SELECT；W=INSERT（仅追加，不授 UPDATE/DELETE）；R+W=SELECT+INSERT；RW=SELECT+INSERT+UPDATE+DELETE；-=无权限。

| 表 | api | worker | llm_gateway | sandbox_manager | migrate |
|---|---|---|---|---|---|
| users | RW | R | - | R | DDL |
| skills | RW | R | - | - | DDL |
| classes | RW | R | - | - | DDL |
| class_members | RW | R | - | R | DDL |
| scenarios | RW | R | - | R | DDL |
| weight_configs | RW | R | - | - | DDL |
| assignments | RW | R | - | - | DDL |
| sessions | RW | RW | - | R | DDL |
| sandbox_sessions | R | R | - | RW | DDL |
| events | R+W | W | - | W | DDL |
| agent_tasks | RW | RW | - | - | DDL |
| llm_calls | R | - | RW | - | DDL |
| session_contexts | RW | RW | - | - | DDL |
| policy_events | RW | RW | W | - | DDL |
| messages | RW | RW | - | - | DDL |
| sim_runs | RW | RW | - | - | DDL |
| sim_steps | RW | RW | - | - | DDL |
| code_artifacts | RW | RW | - | - | DDL |
| learning_signals | W | RW | - | - | DDL |
| evaluations | RW | RW | - | - | DDL |
| evaluation_revisions | R+W | - | - | - | DDL |
| reports | RW | RW | - | - | DDL |
| skill_mastery | R | RW | - | - | DDL |
| system_config | RW | R | R | R | DDL |
| terminal_tickets | W | - | - | RW | DDL |

**events 权限收窄说明（R-017）**：

| 角色 | 当前（v1.5） | 拟改（v1.6） | 理由 |
|---|---|---|---|
| api | RW | R+W | 产生事件需 INSERT；SSE 按 `seq` 重放（Last-Event-ID）需 SELECT；无 UPDATE/DELETE 写入路径 |
| worker | RW | W | 仅 INSERT 事件；未发现读取路径 |
| sandbox_manager | RW | W | 仅 INSERT 事件；未发现读取路径 |
| llm_gateway | - | - | 网关不写事件 |

如 worker/SM 后续确认存在读取路径，可改为 `R+W`，但不得授 UPDATE/DELETE；无清理任务与负责角色前不授 DELETE（R-017）。

授予原则（迁移脚本执行）：

```sql
-- 角色与库由 init 脚本/运维创建；密码经 Docker secrets 注入
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO cyberlab_api, cyberlab_worker, cyberlab_llm_gateway, cyberlab_sandbox_manager;
-- 仅为格式示意（关键权限形态）；完整授权以 0003 按 §2.6 矩阵逐表单条展开为准，
-- 禁止多表逗号合并；每个 `-` 格须显式 REVOKE ALL ON TABLE <table> FROM <role>。
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api;                 -- api RW
GRANT SELECT, INSERT ON TABLE events TO cyberlab_api;                                -- api R+W（SSE 重放需 SELECT）
GRANT INSERT ON TABLE learning_signals TO cyberlab_api;                              -- api W（INSERT-only）
GRANT SELECT, INSERT ON TABLE evaluation_revisions TO cyberlab_api;                  -- api R+W（复评计数需 SELECT）
GRANT INSERT ON TABLE terminal_tickets TO cyberlab_api;                              -- api W（INSERT-only）
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE learning_signals TO cyberlab_worker;   -- worker RW（processed 更新）
GRANT INSERT ON TABLE events TO cyberlab_worker;                                     -- worker W（INSERT-only）
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE llm_calls TO cyberlab_llm_gateway;     -- gateway RW
GRANT INSERT ON TABLE policy_events TO cyberlab_llm_gateway;                         -- gateway W（INSERT-only）
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE terminal_tickets TO cyberlab_sandbox_manager; -- SM RW（消费需 UPDATE consumed_at）
GRANT INSERT ON TABLE events TO cyberlab_sandbox_manager;                            -- SM W（INSERT-only）
GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_api;
GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_worker;
GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO cyberlab_sandbox_manager;
REVOKE ALL ON TABLE events FROM cyberlab_llm_gateway;                                -- `-` 格显式撤销示例
-- migrate 为表 owner
```

- 业务服务账号不得 `CREATE`/`ALTER`/`DROP`；migrate 独占 DDL。
- §2.6.1、§3.10.1 规定目标权限。普通 SM 无验证登记或激活执行权。原表级矩阵留作迁移前对照，未经验收不得切换。
- 每条连接串独立凭据；泄露一个服务不导致全库可写。
- 契约审计脚本校验矩阵与实际 GRANT 一致；C-18 当前口径见下方实现约束第 5 条。

**0003 基线实现约束（R-014，2026-12-06 用户批准；R-017，2026-12-07 修订）**：
1. `0003_grants` 必须覆盖本矩阵全部 25 张表；授权语句**逐表单条 `GRANT`**，禁止 `GRANT ... ON t1, t2 TO role` 多表逗号合并（C-18 解析器仅识别单表，合并语句会整条漏检）。按 v1.6 矩阵重算：表级 GRANT 合计 **58 条**——api 25、worker 22、llm_gateway 3、sandbox_manager 8。
2. 迁移必须包含 `REVOKE ALL ON SCHEMA public FROM PUBLIC`，并对 `cyberlab_api`、`cyberlab_worker`、`cyberlab_llm_gateway`、`cyberlab_sandbox_manager` 四个业务角色逐一执行 `GRANT USAGE ON SCHEMA public TO <role>`。
3. 矩阵 25×4=100 格：58 格授权、**42 个 `-` 格必须逐格显式 `REVOKE ALL ON TABLE <table> FROM <role>`**（58 授 + 42 撤）；C-18 不解析 REVOKE 语句，42 格的负向验证由 W1-T07 的 `test_matrix_permissions_against_information_schema` 与 `test_negative_denied_operations` 覆盖。
4. 序列：`events.seq BIGSERIAL`（§2.2 第 10 张表；`0001_create_tables.py` 同）自动生成序列 `events_seq_seq`；对 `events` 有 INSERT 权限的 `cyberlab_api`、`cyberlab_worker`、`cyberlab_sandbox_manager` 三个角色分别授予 `GRANT USAGE, SELECT ON SEQUENCE events_seq_seq TO <role>`；migrate 为 owner。
5. C-18 在 W1-A02 完成前只能表述“仅证明无多授权”（矩阵外写权限、无权限表被授予、未知角色会 FAIL），不证明“少授权”完整；R-014 条件③的“少授权”检测由 W1-A02 补齐（须带“缺一条 GRANT 即 FAIL”的负向夹具），完成前不得宣称权限矩阵完整。
6. **事件写入者切换（R-044 P0-1）**：盘点 API、worker、sandbox manager，以及实际写事件的迁移、脚本和运维入口。切换前停用不受 §2.5 约束的旧写入路径并排空在途事务，或证明等效约束已覆盖全部路径。禁止与不受约束的写入者混跑，沿用本节权限矩阵。
7. **共享入口权限**：worker 与 sandbox manager 对 `events` 保持 INSERT-only。共享入口依赖第 4 条已有序列授权，在锁内分配序号，再写入事件，无需发出要求事件表列 SELECT 权限的 `RETURNING seq`。

#### 2.6.1 沙箱启用前的有效权限差分（R-066）

以上 §2.6 的授权、示例与计数沿用于 0005 和 0006。下表是切换后必须证明的权限上限。R-067 B1 仅在独占一次性 PG16 测试域批准隔离验证登录和无登录专用所有者的权限上限。0006 不创建身份或切权。执行窗口 E 未批准，不得创建凭据、接库或赋权。生产环境不得沿用专项授权。缺少安全替代路径时保持关闭，不能先撤销生产写权再试错。

| 主体 | 0003 与现状 | 目标有效权限 |
|---|---|---|
| range_proxy、浏览器、场景、LLM 网关 | 代理及场景无数据库连接，网关无沙箱权限 | 无任何验证、票据、状态或专区权限。网关原三表边界不变。 |
| cyberlab_sandbox_manager（普通 SM） | sandbox_sessions 和 terminal_tickets 为 RW，events 为 W，有序列权限，sessions 只读 | 禁止直写投影、分代、丢失事实、票据和事件，撤销票据读取、事件序列、验证登记、激活及结果读取。仅保留普通生命周期所需的受限读取和非激活转换。不能读取密码、答案或验证路径专用密钥。 |
| cyberlab_api | sessions 为 RW，票据为 W，events 为 R+W | 保留既有本人准入、授权管理、日志会话和受限签发。禁止任意写消费字段、旧版本、Web 激活、交接标记和已提交的重建关系。只允许按 §5.7.2 受限创建后继。无专区或验证权限。 |
| cyberlab_worker | sessions 为 RW，events 为 W，无票据权 | 仅按 §5.7.2 读取必要的丢失关联并执行受限交接与任务调度，保留原非激活职责。禁止直写 Web 激活、伪造丢失事实、重建关系或绕过前驱核实。无票据、验证和专区权限。 |
| cyberlab_range_validator（SM 隔离验证身份） | 不存在 | 仅可执行固定的防重、准备、票据消费、依据登记、激活、原结果查证及到期清理入口。无表、序列、DDL、授权或通用写权。不得创建实例、交接、中止、改分或自行追加事件。 |
| 受限函数所有者 | 未创建 | §3.10.1 的无登录专用所有者，仅限固定函数需要的列与同事务共享事件入口。无业务表所有权、角色切换或任意事件写权。其他职责不可复用该所有者借权。 |
| cyberlab_migrate | 受控 DDL 身份 | 保持离线迁移职责，不能作为应用账号、连接池后备或日常验证者。运行主体不得继承或切换到该身份。 |

**保护对象与锁**

1. 普通 SM 的创建、续租、停止、清理、对账须通过校验原角色、意图、代次和状态的固定写路径。任何路径都不得直接创建 running、改投影伪造 running 或绕过 §5.7.2 确证丢失。API、worker 不得借旧表的插入、更新、删除再插入或改绑场景把 Web 会话置为 active。日志会话按 §3.3.6 保持独立规则。
2. 收回 API、worker 与普通 SM 对 events 的直接追加及对应序列的直接取号能力。保留 API 合法重放读取。非激活事件依 §2.5 由受约束共享入口按调用身份和原事务事实追加。仅激活路径能追加本代 sandbox.running 与配对 Web session.activated，拒绝调用者自选触发源、另造同名事件或单独提交半对。未完成现有事件写方兼容迁移不得切换。
3. 激活所有者只读授权依据列。users 限 user_id、role、status、must_change_password、access_version，class_members 限 class_id、student_id、status、access_version，classes 限 class_id、status，assignments 限 assignment_id、class_id、scenario_id、status、start_at、due_at。scenarios 限标识、版本、类型、状态和经裁剪的授权端口，不允许整列读取 spec_json。
4. 业务读取限 sessions 的归属、场景版本、状态、开始和结束字段及交接标记，台账与本代的身份、当前指向、状态、租约与宽限、停止和丢失事实及相关操作状态。只可改 sessions.status、started_at 与当前代及台账 state。不得改归属、配额、期限、成绩或重建关系。
5. 登记路径只按专区关系执行本次所需的唯一占用、绑定、单次消费、查证与到期清除。票据按原键及其内部引用、学生、范围、代次、版本、时限和消费状态核验，只可写 consumed_at。激活步骤只读本次绑定、入口判据和状态，仅可更新准备消费时间、依据消费时间及结果。专区物理写入只经受限入口，调用身份无直接表权。
6. §3.10.1 的只读共享事务锁必须与所有相关授权、成员及状态写方的同键排他事务锁配对。不存在的成员等也按稳定业务键锁定。先锁再取新快照，等待事件锁后复验。任何遗漏写方、角色无法安全核验、版本撤销未同步或无法重取锁后实时时刻均阻断启用。

**有效权限验收**

- 逐对象盘点 PUBLIC、直接及继承成员、可切换角色、对象所有权、默认授权、模式 CREATE、表与列、序列、视图、触发器和所有函数重载。撤销宽泛表权后才核对列权。禁止以单列撤销、NOINHERIT、路径约定或单次授权导出证明无旁路。
- 仅可信模式和完全限定对象参与名称解析。拒绝运行时角色创建同名对象、修改函数或取得所有者能力。创建与换版都须在同一事务撤销默认 PUBLIC 执行和所有旧调用权，只向隔离身份开放指定验证入口。验证授权继承链、存量长连接、连接池残留和旧对象均不可复用。
- 在另批的隔离库逐角色开独立连接，先验证合法普通生命周期、登录授权、日志会话和交接，再核实伪登记、过期重放、跨事务消费、任一状态或事件单写、撤权后查证、对象遮蔽及回退复归均被拒绝。核对拒绝后的状态、事件和票据，不能只看错误码。原 0003 权限回归与目标有效权限检查分开保留。

### 2.7 场景规格 `spec_json` JSON Schema（A-01）

- 五分区固定：`public` / `hidden` / `hints` / `npc_script` / `reference_paths`；另加 `scenario`（元数据）、`runtime`（容器配置，仅 web_attack）、`randomization`（随机化声明）。
- 可见性沿用 brief §2.3：`public` 学生可见；`hints` 仅已解锁级别；`hidden`/`npc_script`/`reference_paths`/`runtime` 学生不可见。`scenario.difficulty_elo` 属内部元数据，仅教师/评估可见。
- 场景注册/发布时用 Pydantic 严格校验（`extra=forbid`）；DB 存 JSONB；API 永不整包下发。

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://cyberlab.local/schemas/scenario-spec-v1.json",
  "title": "ScenarioSpec",
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version","scenario","public","hidden","hints","npc_script","reference_paths","randomization"],
  "properties": {
    "schema_version": {"const": 1},
    "scenario": {
      "type": "object", "additionalProperties": false,
      "required": ["code","name","kind","version","difficulty_elo"],
      "properties": {
        "code": {"type": "string", "pattern": "^(web_attack|log_analysis)$"},
        "name": {"type": "string", "minLength": 1, "maxLength": 128},
        "kind": {"enum": ["web_attack","log_analysis"]},
        "version": {"type": "integer", "minimum": 1},
        "difficulty_elo": {"type": "integer", "minimum": 0, "maximum": 3000},
        "description": {"type": "string"}
      }
    },
    "public": {
      "type": "object", "additionalProperties": false,
      "required": ["title","description","assets","actions","objectives","flags"],
      "properties": {
        "title": {"type": "string", "minLength": 1},
        "description": {"type": "string"},
        "assets": {"type": "array", "items": {"$ref": "#/$defs/asset"}},
        "actions": {"type": "array", "items": {"$ref": "#/$defs/action"}},
        "objectives": {"type": "array", "items": {"$ref": "#/$defs/objective"}},
        "flags": {"type": "array", "items": {"$ref": "#/$defs/flag"}},
        "dataset": {"$ref": "#/$defs/dataset_public"},
        "app": {"type": "object", "additionalProperties": false,
          "properties": {"entry": {"type": "string"}, "base_path_mode": {"const": "x-forwarded-prefix"}}}
      }
    },
    "hidden": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "vulnerabilities": {"type": "array", "items": {"$ref": "#/$defs/vulnerability"}},
        "detection_rules": {"type": "array", "items": {"$ref": "#/$defs/detection_rule"}},
        "flag_locations": {"type": "object", "additionalProperties": {"type": "string"}},
        "suspicious_sources": {"type": "array", "items": {"$ref": "#/$defs/suspicious_source"}},
        "timeline_truth": {"type": "array", "items": {"$ref": "#/$defs/timeline_truth"}},
        "expected_remediation": {"type": "array", "items": {"$ref": "#/$defs/remediation_truth"}}
      }
    },
    "hints": {
      "type": "object", "additionalProperties": false, "required": ["levels"],
      "properties": {"levels": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"$ref": "#/$defs/hint"}}}
    },
    "npc_script": {
      "type": "object", "additionalProperties": false, "required": ["rules"],
      "properties": {
        "npc_id": {"type": "string"},
        "initial_state": {"type": "object"},
        "rules": {"type": "array", "items": {"$ref": "#/$defs/npc_rule"}}
      }
    },
    "reference_paths": {
      "type": "object", "additionalProperties": false, "required": ["expert_paths"],
      "properties": {"expert_paths": {"type": "array", "items": {"$ref": "#/$defs/expert_path"}}}
    },
    "runtime": {
      "type": "object", "additionalProperties": false,
      "required": ["healthcheck","ports","flag_files","entrypoint_user","runtime_user","player_user"],
      "properties": {
        "healthcheck": {"$ref": "#/$defs/healthcheck"},
        "ports": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/port"}},
        "app_base": {"type": "string"},
        "flag_files": {"type": "array", "items": {"$ref": "#/$defs/flag_file"}},
        "entrypoint_user": {"type": "string"},
        "runtime_user": {"type": "string"},
        "player_user": {"type": "string"},
        "read_only_root": {"type": "boolean", "default": true}
      }
    },
    "randomization": {
      "type": "object", "additionalProperties": false,
      "required": ["seed_source","parameters"],
      "properties": {
        "seed_source": {"const": "student_session"},
        "parameters": {"type": "array", "items": {"$ref": "#/$defs/random_param"}}
      }
    }
  },
  "allOf": [
    {"if": {"properties": {"scenario": {"properties": {"kind": {"const": "web_attack"}}}}},
     "then": {"required": ["runtime"]}},
    {"if": {"properties": {"scenario": {"properties": {"kind": {"const": "log_analysis"}}}}},
     "then": {"properties": {"runtime": false}}}
  ],
  "$defs": {
    "asset": {"type": "object", "additionalProperties": false, "required": ["asset_id","name","kind"],
      "properties": {"asset_id": {"type": "string"}, "name": {"type": "string"}, "kind": {"type": "string"}, "address": {"type": "string"}}},
    "action": {"type": "object", "additionalProperties": false, "required": ["action_id","name","requires"],
      "properties": {"action_id": {"type": "string"}, "name": {"type": "string"}, "description": {"type": "string"},
        "requires": {"type": "array", "items": {"type": "string"}}, "attck_tag": {"type": ["string","null"]}}},
    "objective": {"type": "object", "additionalProperties": false, "required": ["objective_id","description"],
      "properties": {"objective_id": {"type": "string"}, "description": {"type": "string"}, "skill_id": {"type": "string"}}},
    "flag": {"type": "object", "additionalProperties": false, "required": ["flag_id","name","weight"],
      "properties": {"flag_id": {"type": "string", "pattern": "^flag_[a-z0-9_]+$"}, "name": {"type": "string"},
        "weight": {"type": "number", "exclusiveMinimum": 0, "maximum": 1}}},
    "dataset_public": {"type": "object", "additionalProperties": false, "required": ["dataset_id","entries_count","fields"],
      "properties": {"dataset_id": {"type": "string"}, "entries_count": {"type": "integer", "minimum": 1},
        "fields": {"type": "array", "items": {"type": "string"}}, "noise_ratio": {"type": "number", "minimum": 0, "maximum": 1},
        "time_range": {"type": "object"}}},
    "vulnerability": {"type": "object", "additionalProperties": false, "required": ["vuln_id","type","location"],
      "properties": {"vuln_id": {"type": "string"}, "type": {"type": "string"}, "location": {"type": "string"},
        "detection_rule": {"type": "string"}, "description": {"type": "string"}}},
    "detection_rule": {"type": "object", "additionalProperties": false, "required": ["rule_id","pattern"],
      "properties": {"rule_id": {"type": "string"}, "pattern": {"type": "string"}, "description": {"type": "string"}}},
    "suspicious_source": {"type": "object", "additionalProperties": false, "required": ["source_ip"],
      "properties": {"source_ip": {"type": "string"}, "reason": {"type": "string"}, "weight": {"type": "number"}}},
    "timeline_truth": {"type": "object", "additionalProperties": false, "required": ["event_id","occurred_at","source_ip","event_type"],
      "properties": {"event_id": {"type": "string"}, "occurred_at": {"type": "string", "format": "date-time"},
        "source_ip": {"type": "string"}, "event_type": {"type": "string"}, "description": {"type": "string"}}},
    "remediation_truth": {"type": "object", "additionalProperties": false, "required": ["action_code"],
      "properties": {"action_code": {"type": "string"}, "target": {"type": "string"}, "description": {"type": "string"}}},
    "hint": {"type": "object", "additionalProperties": false, "required": ["level","title","text"],
      "properties": {"level": {"type": "integer", "minimum": 1, "maximum": 3}, "title": {"type": "string"}, "text": {"type": "string"}}},
    "npc_rule": {"type": "object", "additionalProperties": false, "required": ["rule_id","when_action_id","outcome"],
      "properties": {"rule_id": {"type": "string"}, "when_action_id": {"type": "string"}, "condition": {"type": "string"},
        "outcome": {"enum": ["allowed","blocked","detected","missed"]}, "effects": {"type": "array", "items": {"type": "object"}}}},
    "expert_path": {"type": "object", "additionalProperties": false, "required": ["path_id","steps"],
      "properties": {"path_id": {"type": "string"}, "skill_id": {"type": "string"}, "steps": {"type": "array", "items": {"$ref": "#/$defs/expert_step"}}}},
    "expert_step": {"type": "object", "additionalProperties": false, "required": ["step_no","action_id"],
      "properties": {"step_no": {"type": "integer", "minimum": 1}, "action_id": {"type": "string"},
        "requires": {"type": "array", "items": {"type": "string"}}, "attck_tag": {"type": ["string","null"]}}},
    "healthcheck": {"type": "object", "additionalProperties": false, "required": ["type","port","timeout_seconds"],
      "properties": {"type": {"enum": ["http","tcp"]}, "port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "path": {"type": "string"}, "expect_status": {"type": "integer"}, "interval_seconds": {"type": "integer", "minimum": 1},
        "timeout_seconds": {"type": "integer", "minimum": 1}}},
    "port": {"type": "object", "additionalProperties": false, "required": ["name","container_port","protocol","proxy"],
      "properties": {"name": {"type": "string"}, "container_port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "protocol": {"enum": ["tcp"]}, "proxy": {"type": "boolean"}}},
    "flag_file": {"type": "object", "additionalProperties": false, "required": ["flag_id","path","owner","group","mode"],
      "properties": {"flag_id": {"type": "string"}, "path": {"type": "string"}, "owner": {"const": "root"},
        "group": {"const": "root"}, "mode": {"const": "0400"}}},
    "random_param": {"type": "object", "additionalProperties": false, "required": ["key","type","apply_to"],
      "properties": {"key": {"type": "string"}, "type": {"enum": ["string","integer","choice"]},
        "generator": {"enum": ["alnum","numeric","choice"]}, "length": {"type": "integer", "minimum": 1},
        "min": {"type": "integer"}, "max": {"type": "integer"}, "choices": {"type": "array"},
        "apply_to": {"enum": ["container_init","flag_injection","dataset"]}}}
  }
}
```

#### 2.7.1 场景运行配置本地校验（v1.56，R-099，US-018、M-02）

内部同步纯函数 `cyberlab.domain.scenario_runtime.is_valid_scenario_runtime(declaration: object) -> bool`。输入为脱敏声明，只投影 `scenario.kind` 为必填键 `kind`，原规格存在 `runtime` 键时原样带入。拒绝其他键，不接收整包规格、随机化参数或注入值。

1. `web_attack` 必须带 `runtime` 对象，`log_analysis` 必须省略该键。未知种类、缺少必填项、任何显式 `null` 均返回 `False`，包括仅可省略的字段。
2. 使用 Pydantic 严格校验，逐层 `extra=forbid`。对象、数组、键和标量仅接受对应的内置 `dict`、`list`、`str` 和声明规定的 `str`、`int`、`bool` 确切类型。先核类型再比较，不接受子类、布尔冒充整数或隐式转换。
3. 按 §2.7 的 `runtime`、`healthcheck`、`port`、`flag_file` 核对必填、枚举、范围及常量。端口列表非空，文件权限固定为 `root:root 0400`。拒绝 `value` 等明文字段及字符串中的 `flag{...}` 明文。路径只核声明类型，不解释、解析或写入。
4. 仅声明符合上述规则时返回 `True`。任何不符或校验异常均返回 `False`，不抛出原异常，不记录或回传输入、错误详情或中间模型。不修改输入，不访问外部资源。
5. 结果仅表示声明结构是否合规，不替代注册与发布校验，不能证明目标获准、端口可访问、隔离或独立取证成立。不得据此接线、启动或放行。

### 2.8 场景种子数据（A-01）

> 说明：仓库 `scenarios/` 目录当前不存在（Glob 无结果），以下种子按 brief §3.3 首次定义；需用户确认内容（§6 S-01）。flag 明文不入库、不进种子；种子只声明 `flag_id` 与注入路径，值由平台按 B-04 公式按学生生成。

**web_attack（成绩查询系统）**

```json
{
  "schema_version": 1,
  "scenario": {"code": "web_attack", "name": "成绩查询系统攻防", "kind": "web_attack", "version": 1, "difficulty_elo": 1600,
    "description": "模拟教务成绩查询系统，含 SQL 注入与弱口令；容器内真实攻防、禁外联。"},
  "public": {
    "title": "成绩查询系统",
    "description": "学生在隔离容器内对模拟成绩门户进行授权测试，提交 flag 并记录攻击路径。",
    "assets": [{"asset_id": "asset_portal", "name": "成绩查询门户", "kind": "web_app", "address": "http://web:8080"}],
    "actions": [
      {"action_id": "a_login_probe", "name": "登录探测", "description": "访问登录页并观察参数", "requires": [], "attck_tag": "T1595"},
      {"action_id": "a_sqli_login", "name": "登录框 SQL 注入", "description": "在 username 参数尝试注入", "requires": ["a_login_probe"], "attck_tag": "T1190"},
      {"action_id": "a_weak_password", "name": "弱口令尝试", "description": "尝试常见管理员弱口令", "requires": ["a_login_probe"], "attck_tag": "T1110"},
      {"action_id": "a_admin_console", "name": "进入管理后台", "description": "利用已获得的管理员会话访问后台", "requires": ["a_sqli_login"], "attck_tag": "T1078"}
    ],
    "objectives": [
      {"objective_id": "obj_sqli", "description": "利用 SQL 注入获得管理员会话", "skill_id": "skl_web_sqli"},
      {"objective_id": "obj_flag", "description": "获取两个 flag", "skill_id": "skl_flag_hunt"}
    ],
    "flags": [{"flag_id": "flag_sqli", "name": "注入 flag", "weight": 0.5}, {"flag_id": "flag_admin", "name": "后台 flag", "weight": 0.5}],
    "app": {"entry": "/", "base_path_mode": "x-forwarded-prefix"}
  },
  "hidden": {
    "vulnerabilities": [
      {"vuln_id": "v_sqli_login", "type": "sql_injection", "location": "POST /login username", "detection_rule": "sqli.login_union", "description": "未参数化拼接"},
      {"vuln_id": "v_weak_admin", "type": "weak_password", "location": "admin 账号", "detection_rule": "weak.admin_default", "description": "默认弱口令"}
    ],
    "detection_rules": [
      {"rule_id": "sqli.login_union", "pattern": "(?i)(union\\s+select|'\\s+or\\s+1=1)", "description": "登录注入特征"},
      {"rule_id": "weak.admin_default", "pattern": "^admin:(123456|admin)$", "description": "默认弱口令"}
    ],
    "flag_locations": {"flag_sqli": "/var/www/app/flag1", "flag_admin": "/var/www/app/flag2"}
  },
  "hints": {"levels": [
    {"level": 1, "title": "观察输入", "text": "登录失败提示是否随用户名变化？关注引号与布尔表达式。"},
    {"level": 2, "title": "构造注入", "text": "尝试 username=' OR 1=1 -- 并观察会话与跳转。"},
    {"level": 3, "title": "利用后台", "text": "使用注入获得的管理员会话访问 /admin，并检查页面中的 flag 引用。"}
  ]},
  "npc_script": {"npc_id": "waf", "initial_state": {"blocked_count": 0}, "rules": [
    {"rule_id": "npc_waf_block", "when_action_id": "a_sqli_login", "condition": "contains:union select", "outcome": "blocked", "effects": [{"key": "blocked_count", "op": "inc", "value": 1}]},
    {"rule_id": "npc_waf_allow", "when_action_id": "a_sqli_login", "condition": "default", "outcome": "allowed"}
  ]},
  "reference_paths": {"expert_paths": [{"path_id": "path_web_01", "skill_id": "skl_web_sqli", "steps": [
    {"step_no": 1, "action_id": "a_login_probe", "requires": [], "attck_tag": "T1595"},
    {"step_no": 2, "action_id": "a_sqli_login", "requires": ["a_login_probe"], "attck_tag": "T1190"},
    {"step_no": 3, "action_id": "a_admin_console", "requires": ["a_sqli_login"], "attck_tag": "T1078"},
    {"step_no": 4, "action_id": "a_weak_password", "requires": ["a_login_probe"], "attck_tag": "T1110"}
  ]}]},
  "randomization": {"seed_source": "student_session", "parameters": [
    {"key": "db_prefix", "type": "string", "generator": "alnum", "length": 8, "apply_to": "container_init"},
    {"key": "admin_password", "type": "string", "generator": "alnum", "length": 12, "apply_to": "container_init"},
    {"key": "flag_path_suffix", "type": "string", "generator": "alnum", "length": 6, "apply_to": "flag_injection"}
  ]},
  "runtime": {
    "healthcheck": {"type": "http", "port": 8080, "path": "/healthz", "expect_status": 200, "interval_seconds": 2, "timeout_seconds": 120},
    "ports": [{"name": "http", "container_port": 8080, "protocol": "tcp", "proxy": true}],
    "app_base": "x-forwarded-prefix",
    "flag_files": [
      {"flag_id": "flag_sqli", "path": "/run/cyberlab/flags/flag_sqli", "owner": "root", "group": "root", "mode": "0400"},
      {"flag_id": "flag_admin", "path": "/run/cyberlab/flags/flag_admin", "owner": "root", "group": "root", "mode": "0400"}
    ],
    "entrypoint_user": "root", "runtime_user": "app", "player_user": "player", "read_only_root": true
  }
}
```

**log_analysis（蓝队日志分析）**

```json
{
  "schema_version": 1,
  "scenario": {"code": "log_analysis", "name": "蓝队日志分析", "kind": "log_analysis", "version": 1, "difficulty_elo": 1450,
    "description": "静态网关日志溯源；不创建容器；数据集按学生随机化噪声。"},
  "public": {
    "title": "网关日志溯源",
    "description": "分析给定时间窗的 Web 网关日志，提交可疑请求源、时间线与处置建议。",
    "assets": [{"asset_id": "asset_logset", "name": "Web 网关日志", "kind": "dataset", "address": "dataset:ds_grade_gateway_2026"}],
    "actions": [],
    "objectives": [
      {"objective_id": "obj_source", "description": "识别全部可疑请求源", "skill_id": "skl_log_triage"},
      {"objective_id": "obj_timeline", "description": "还原攻击时间线", "skill_id": "skl_log_timeline"},
      {"objective_id": "obj_remediate", "description": "给出可执行处置建议", "skill_id": "skl_incident_response"}
    ],
    "flags": [],
    "dataset": {"dataset_id": "ds_grade_gateway_2026", "entries_count": 1200, "fields": ["ts","source_ip","method","path","status","ua","bytes"], "noise_ratio": 0.2,
      "time_range": {"from": "2026-03-01T00:00:00Z", "to": "2026-03-01T06:00:00Z"}}
  },
  "hidden": {
    "suspicious_sources": [
      {"source_ip": "203.0.113.17", "reason": "SQL 注入与目录扫描", "weight": 1.0},
      {"source_ip": "198.51.100.44", "reason": "暴力破解与异常 UA", "weight": 1.0}
    ],
    "timeline_truth": [
      {"event_id": "t1", "occurred_at": "2026-03-01T02:14:00Z", "source_ip": "203.0.113.17", "event_type": "sqli_attempt", "description": "登录接口注入"},
      {"event_id": "t2", "occurred_at": "2026-03-01T02:15:30Z", "source_ip": "203.0.113.17", "event_type": "scan", "description": "目录扫描"},
      {"event_id": "t3", "occurred_at": "2026-03-01T03:02:10Z", "source_ip": "198.51.100.44", "event_type": "brute_force", "description": "管理员口令爆破"},
      {"event_id": "t4", "occurred_at": "2026-03-01T03:05:00Z", "source_ip": "198.51.100.44", "event_type": "login_success", "description": "异常登录成功"}
    ],
    "expected_remediation": [
      {"action_code": "block_ip", "target": "203.0.113.17", "description": "封禁注入源"},
      {"action_code": "block_ip", "target": "198.51.100.44", "description": "封禁爆破源"},
      {"action_code": "reset_credentials", "target": "admin", "description": "重置管理员凭据"},
      {"action_code": "enable_waf_rule", "target": "sqli.login_union", "description": "启用注入规则"}
    ]
  },
  "hints": {"levels": [
    {"level": 1, "title": "先看状态码", "text": "聚合 4xx/5xx 与请求量，找出异常源。"},
    {"level": 2, "title": "对齐时间", "text": "按分钟聚合可疑源请求，标注攻击阶段。"},
    {"level": 3, "title": "形成处置", "text": "按封禁、凭据、规则三类给出可执行动作。"}
  ]},
  "npc_script": {"npc_id": "none", "initial_state": {}, "rules": []},
  "reference_paths": {"expert_paths": []},
  "randomization": {"seed_source": "student_session", "parameters": [
    {"key": "noise_seed", "type": "integer", "min": 1, "max": 999999, "apply_to": "dataset"},
    {"key": "dataset_variant", "type": "choice", "choices": ["A","B"], "apply_to": "dataset"}
  ]}
}
```

---

## 3. 接口契约（OpenAPI / TypeScript）

### 3.1 通用约定

| 项 | 约定 |
|---|---|
| Base URL | `/api/v1`；WS `/ws/...`；HTTP 靶场 `/range/{sandbox_id}/...` |
| 鉴权 | `Authorization: Bearer <JWT>`；SSE 用 fetch 携带 Bearer；`/range` 用签名 Cookie；WS 用一次性票据 |
| 角色 | `student`/`teacher`/`admin`；每请求 DB 回查；资源级归属另校验 |
| 分页 | `limit` 默认 20、最大 100；`cursor` 不透明；响应 `Page<T>` |
| 幂等 | 写操作支持 `Idempotency-Key`（班级与成员管理的五条写路由适用 §3.3.2，管理员用户三条写路由适用 §3.3.3，权重两条 PUT 适用 §3.3.4，配置写入适用 §3.3.5，作业与会话创建适用 §3.3.6 的请求头规则，日志报告生成适用 §3.3.11，学生确认适用 §3.3.12，日志初评适用 §3.3.13）；聊天/提示/推演/提交用 `client_seq` |
| 限流 | 登录 5/min/(用户名,IP)，前置 per-IP 聚合桶（常量，见 §5.11）；flag 10/min；聊天 20/min；代码 5/min；进程内滑动窗口；超限 429 + `Retry-After`（B-09） |
| 错误 | 统一 `ApiError`；HTTP 状态与业务错误码分离 |
| 内容类型 | JSON、`text/event-stream`、`text/csv`、`text/markdown`、`multipart/form-data`（CSV 导入） |

### 3.2 错误码

| HTTP | 错误码 | 场景 |
|---|---|---|
| 400 | `VALIDATION_ERROR` / `INVALID_LAST_EVENT_ID` | 参数非法/`Last-Event-ID` 重复或值非法（含空值，§3.7）/用户名格式非法（创建入口，§5.19） |
| 401 | `UNAUTHENTICATED` / `TOKEN_EXPIRED` / `AUTH_PROVIDER_UNSUPPORTED` / `TERMINAL_TICKET_INVALID` / `INVALID_CREDENTIALS` | 未登录/过期/oidc 不可登录/票据无效或已消费/登录或改密凭据错误（账号不存在、密码错误、已禁用但密码错误，一律同码）；登录用户名不符合 §5.19 格式（字母、空、超 15 位）一律按账号不存在处理，统一本码 |
| 403 | `FORBIDDEN` / `NOT_CLASS_MEMBER` / `NOT_RESOURCE_OWNER` / `USER_DISABLED` / `PASSWORD_CHANGE_REQUIRED` / `RANGE_COOKIE_INVALID` / `BLACKBOARD_WRITE_DENIED` | 越权/禁用/未改初始密码/Cookie 无效/黑板越权 |
| 404 | `NOT_FOUND` / `SANDBOX_NOT_FOUND` | 资源不存在 |
| 405 | `METHOD_NOT_ALLOWED` | `/range` 非 GET/POST/PUT/DELETE |
| 409 | `CONFLICT` / `IDEMPOTENCY_CONFLICT` / `ATTEMPT_CONFLICT` / `SESSION_NOT_ACTIVE` / `SANDBOX_NOT_READY` / `SANDBOX_DESTROYED` / `SANDBOX_FAILED` / `SANDBOX_ORPHANED` / `HINT_EXHAUSTED` / `SIM_RUN_FINISHED` / `EVALUATION_VERSION_CONFLICT` / `EVALUATION_LOCKED` / `EVALUATION_IN_PROGRESS` / `RE_REVIEW_LIMIT_EXCEEDED` / `REPORT_NOT_CONFIRMED` / `REPORT_LOCKED` / `BLACKBOARD_VERSION_CONFLICT` / `USER_EXISTS` / `DUPLICATE_STUDENT_NO` | 状态/并发/唯一性冲突；`USER_EXISTS` 表示用户名重名，纯数字无大小写问题，唯一索引防重（§5.19） |
| 410 | `SANDBOX_LOST` | 容器确证丢失（仅提示，重新准入见 §5.7.2） |
| 422 | `POLICY_BLOCKED` / `INVALID_ACTION` / `SCENARIO_NOT_ASSIGNED` / `SCENARIO_KIND_MISMATCH` / `PURPOSE_NOT_ALLOWED` / `ASSIGNMENT_MISMATCH` / `CSV_IMPORT_FAILED` / `INVALID_PASSWORD` / `INVALID_CONFIG_VALUE` | 业务拒绝/新密码不合规/配置值非法 |
| 429 | `RATE_LIMITED` / `HINT_COOLDOWN` / `QUOTA_EXCEEDED` / `TOKEN_BUDGET_EXCEEDED` | 限流/配额/预算；`Retry-After` 必需 |
| 500 | `INTERNAL_ERROR` / `SANITIZER_UNAVAILABLE` | 未分类/Sanitizer fail-closed |
| 502 | `LLM_UNAVAILABLE` | 网关重试后仍失败 |
| 503 | `TASK_FAILED` / `SANDBOX_START_FAILED` / `SANDBOX_START_TIMEOUT` / `SANDBOX_REMOVE_FAILED` / `SCENARIO_UNAVAILABLE` | 异步失败/沙箱失败/分期期间 Web 场景暂不可新建（§3.3.6）或合成日志不可用（§3.3.8、§3.3.9） |
| 504 | `AGENT_TIMEOUT` | 智能体任务超时 |

### 3.3 路由总表

#### auth

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| POST | `/auth/login` | 公开 | `LoginRequest` → `LoginResponse` | 401 INVALID_CREDENTIALS, 403 USER_DISABLED, 429（凭据错误一律 401、不区分账号不存在/密码错误/已禁用但密码错误；USER_DISABLED 仅在凭据校验通过后返回） | US-001, Q-12, R-012 |
| GET | `/auth/me` | 登录 | 无 → `UserView` | 401, 403 | US-001, US-017 |
| POST | `/auth/change-password` | 登录（含 `must_change_password=true`） | `ChangePasswordRequest` → `PasswordChangeResponse` | 401 INVALID_CREDENTIALS, 422 INVALID_PASSWORD（旧密码错误 401；新密码不满足 auth.password_min_length 422） | B-07, R-012 |

> v1 关闭自助注册：无 `/auth/register`。管理员建号、教师 CSV 导入（§5.14）。
> 用户名规则（R-021）：登录名必须为纯数字字符串 1–15 位（§5.19）；任何不符合格式的输入（字母、空、超 15 位）一律按账号不存在处理——dummy Argon2 + 统一 401 INVALID_CREDENTIALS；403 USER_DISABLED 仅在用户名与密码均正确后返回。

> 登录成功（密码校验通过且 `status=active`）后，在同一事务更新 `users.last_login_at`；密码错误、403 USER_DISABLED、`/auth/me` 均不更新（R-030）。

#### class

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/classes` | 登录，按数据库角色裁剪 | 查询（§3.3.1）→ `Page<ClassView>` | 400 VALIDATION_ERROR, 401, 403 | US-011, US-012, §3.3.2 |
| POST | `/classes` | 教师 | `ClassCreateRequest` → 201 `ClassView` | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN | US-011, §3.3.2 |
| GET | `/classes/{class_id}` | 本班教师、active 成员学生或管理员 | 无 → `ClassView` | 401, 403 FORBIDDEN, 404 NOT_FOUND | US-011, §3.3.2 |
| PATCH | `/classes/{class_id}` | 本班教师或管理员 | `ClassPatchRequest` → `ClassView` | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN, 404 NOT_FOUND, 409 CONFLICT, 500 INTERNAL_ERROR | US-011, §3.3.2、§3.3.3 |
| GET | `/classes/{class_id}/members` | 本班教师或管理员 | 查询（§3.3.1）→ `Page<ClassMemberView>` | 401, 403 FORBIDDEN, 404 NOT_FOUND | US-011, §3.3.2 |
| POST | `/classes/{class_id}/members` | 本班教师或管理员 | `MemberAddRequest` → 200 `ClassMemberView[]` | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN, 404 NOT_FOUND, 409 CONFLICT, 500 INTERNAL_ERROR | US-011, §3.3.2 |
| POST | `/classes/{class_id}/members/import` | 本班教师/管理员 | `multipart/form-data`（`file`）→ 200 `MemberImportResponse` | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN, 404 NOT_FOUND, 409 CONFLICT, 422 CSV_IMPORT_FAILED, 500 INTERNAL_ERROR | US-011, C-10, §5.14 |
| DELETE | `/classes/{class_id}/members/{student_id}` | 本班教师或管理员 | 无 → 204 | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN, 404 NOT_FOUND, 409 CONFLICT, 500 INTERNAL_ERROR | US-011, §3.3.2 |
| GET | `/classes/{class_id}/assignments` | 本班学生或任课教师 | 查询 → 200 `Page<AssignmentView>` | 400, 401, 403 | US-011, §3.3.6 |
| POST | `/classes/{class_id}/assignments` | 本班教师 | `AssignmentCreateRequest` → 201 `AssignmentView` | 400, 401, 403, 404, 409, 422, 500 | US-011, Q-14, §3.3.6 |
| PATCH | `/assignments/{assignment_id}` | 本班教师或管理员 | `AssignmentPatchRequest` → 200 `AssignmentView` | 400, 401, 403, 404, 409, 422, 500 | US-011, Q-14, §3.3.6 |
| GET | `/classes/{class_id}/dashboard` | 本班教师/管理员 | 无 → `ClassDashboardView` | 403, 404 | US-012 |
| GET | `/classes/{class_id}/grades.csv` | 本班教师/管理员 | 查询 → `text/csv`（按 session 逐行，无 mode=best） | 403, 404 | US-015, C-06 |
| GET | `/classes/{class_id}/policy-events` | 本班教师/管理员 | 查询 → `Page<PolicyEventView>`（含 rule_id/摘要，仅教师） | 403, 404 | US-016, C-12 |
| GET | `/classes/{class_id}/mastery` | 本班教师/管理员 | 无 → `MasteryHeatmapView` | 403, 404 | US-012 |
| GET | `/classes/{class_id}/evaluations` | 本班教师/管理员 | 查询 → `Page<EvaluationView>` | 400, 401, 403, 404, 500 | US-013, §3.3.15 |
| GET | `/classes/{class_id}/weights` | 本班教师/管理员 | 无 → `WeightConfigView` | 403, 404 | Q-02, A-10 |
| PUT | `/classes/{class_id}/weights` | 本班教师/管理员 | `WeightConfigUpsert` → `WeightConfigView` | 400, 403, 404, 409, 422 | Q-02, A-10 |

#### scenario

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/scenarios` | 登录 | 查询 → 200 `Page<ScenarioView>`，按 §3.3.6 裁剪 | 400, 401, 403 | US-001, US-010, A-01 |
| GET | `/scenarios/{scenario_id}` | 登录 | 无 → 200 `ScenarioView`，按 §3.3.6 裁剪 | 401, 403, 404 | US-001, brief §2.3 |
| POST | `/admin/scenarios` | 管理员 | `ScenarioCreateRequest` → `ScenarioView` | 403, 422 | US-018, Q-10, A-01 |
| PATCH | `/admin/scenarios/{scenario_id}/status` | 管理员 | `ScenarioStatusPatch` → `ScenarioView` | 403, 404, 409 | US-018 |

#### session

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| POST | `/sessions` | 学生本人 | `StartSessionRequest` → 202 `StartSessionResponse` | 400, 401, 403, 404, 409 ATTEMPT_CONFLICT/IDEMPOTENCY_CONFLICT, 422 ASSIGNMENT_MISMATCH/SCENARIO_NOT_ASSIGNED, 429 QUOTA_EXCEEDED, 500, 503 SCENARIO_UNAVAILABLE | US-002, US-009, US-010, Q-14, C-05/C-07/C-15, 遗漏-02, §3.3.6 |
| GET | `/sessions` | 学生本人/本班教师/管理员 | 查询 → `Page<SessionView>` | 400 VALIDATION_ERROR, 401, 403 FORBIDDEN | US-012, C-11, §3.3.7 |
| GET | `/sessions/{session_id}` | 本人/本班教师/管理员 | 无 → `SessionDetailView` | 401, 403 FORBIDDEN, 404 NOT_FOUND | US-009, §3.3.14 |
| POST | `/sessions/{session_id}/end` | 学生本人 | `EndSessionRequest` → 202 `SessionView` | 400, 401, 403 FORBIDDEN, 409 SESSION_NOT_ACTIVE, 422 SCENARIO_KIND_MISMATCH, 500, 503 SCENARIO_UNAVAILABLE | US-007, C-05, §3.3.9 |
| POST | `/sessions/{session_id}/flags` | 学生本人 | `FlagSubmitRequest` → `FlagSubmitResponse` | 403, 404, 429 | US-003, B-04 |
| GET | `/sessions/{session_id}/messages` | 本人/本班教师/管理员 | 查询 → `Page<MessageView>` | 403, 404 | US-004, US-023 |
| GET | `/sessions/{session_id}/sandbox` | 本人/本班教师/管理员 | 无 → `SandboxView` | 403, 404, 410 SANDBOX_LOST | US-002, US-009 |
| POST | `/sessions/{session_id}/sandbox` | 学生本人（不得用于复活或重建丢失会话） | `SandboxProvisionRequest` → 202 `SandboxProvisionResponse` | 403, 404, 409, 429 QUOTA_EXCEEDED | US-002, US-009, US-019 |
| POST | `/sessions/{session_id}/retry-evaluation` | 本人/本班教师/管理员 | `RetryEvaluationRequest` → 202 `EvaluationRetryResponse` | 403, 404, 409 EVALUATION_LOCKED/EVALUATION_IN_PROGRESS | US-007, A-12 |
| POST | `/sessions/{session_id}/log-analysis/submissions` | 学生本人 | `LogAnalysisSubmissionRequest` → 201 `LogAnalysisSubmissionView` | 400, 401, 403, 409 SESSION_NOT_ACTIVE/IDEMPOTENCY_CONFLICT, 422 SCENARIO_KIND_MISMATCH, 500, 503 SCENARIO_UNAVAILABLE | US-010, A-07, §3.3.8 |
| GET | `/sessions/{session_id}/log-analysis/submissions` | 本人/本班教师/管理员 | 无 → `LogAnalysisSubmissionView` | 401, 403, 404 NOT_FOUND, 422 SCENARIO_KIND_MISMATCH, 503 SCENARIO_UNAVAILABLE | US-010, A-07, §3.3.8 |
| GET | `/sessions/{session_id}/log-analysis/dataset` | 本人/本班教师/管理员 | 查询 → `LogDatasetView` | 400, 401, 403, 404 NOT_FOUND, 422 SCENARIO_KIND_MISMATCH, 503 SCENARIO_UNAVAILABLE | US-010, A-07, §3.3.8 |

#### sandbox

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/sandboxes/{sandbox_id}` | 本人/本班教师/管理员 | 无 → 200 `SandboxView`，按 §3.3.18 投影 | 401, 403, 404 SANDBOX_NOT_FOUND, 500 | US-019, US-020 |
| POST | `/sandboxes/{sandbox_id}/heartbeat` | 沙箱属主 | 无 → `HeartbeatResponse` | 403, 404, 409 SANDBOX_NOT_READY/DESTROYED/FAILED/ORPHANED | US-020, C-01/C-03 |
| POST | `/sandboxes/{sandbox_id}/terminal-ticket` | 沙箱属主 | 无 → `TerminalTicket`（一次性 60s） | 403, 404, 409 SANDBOX_NOT_READY/DESTROYED/FAILED, 410 | US-003, B-03 |
| POST | `/sandboxes/{sandbox_id}/range-session` | 沙箱属主 | 无 → 200 `RangeSessionResponse` + `Set-Cookie` | 403, 404, 409 SANDBOX_NOT_READY/DESTROYED/FAILED, 410 | US-003, A-06 |
| DELETE | `/sandboxes/{sandbox_id}` | 属主/管理员 | 无 → 202 `SandboxView` | 403, 404, 409 | US-007, US-019, US-021 |
| GET | `/admin/sandboxes` | 管理员 | 查询 → 200 `Page<SandboxView>`，按 §3.3.17 投影 | 400, 401, 403, 500 | US-021, Q-06 |
| POST | `/admin/sandboxes/{sandbox_id}/force-reap` | 管理员 | 无 → 202 `SandboxView` | 403, 404, 409 | US-021 |
| GET/POST/PUT/DELETE | `/range/{sandbox_id}/{path}` | 签名 Cookie（绑定 sandbox_id+student_id） | 仅透传本场景业务 Cookie 与 Body → 场景响应 | 401/403 RANGE_COOKIE_INVALID, 405, 502, 504 | US-003, Q-05, A-06, 遗漏-03 |

#### tutor

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| POST | `/sessions/{session_id}/tutor/messages` | 学生本人 | `TutorMessageRequest` → `TutorReply` | 403, 404, 422 POLICY_BLOCKED, 429 RATE_LIMITED/TOKEN_BUDGET_EXCEEDED | US-004, US-023, M-04, A-04 |
| POST | `/sessions/{session_id}/tutor/hints` | 学生本人 | `TutorHintRequest` → `TutorReply` | 403, 404, 409 HINT_EXHAUSTED, 429 HINT_COOLDOWN（`Retry-After` 权威） | US-004, M-04, C-14 |

#### simulation

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| POST | `/sessions/{session_id}/sim-runs` | 学生本人 | `SimRunCreateRequest` → `SimRunView` | 403, 404, 409, 422 SCENARIO_KIND_MISMATCH | US-005, US-024 |
| GET | `/sim-runs/{sim_run_id}` | 本人/本班教师 | 无 → `SimRunView` | 403, 404 | US-005 |
| POST | `/sim-runs/{sim_run_id}/actions` | 学生本人 | `SimActionRequest` → `SimActionResponse` | 403, 404, 409 SIM_RUN_FINISHED, 422 INVALID_ACTION | US-005, US-024, M-05 |
| POST | `/sim-runs/{sim_run_id}/counterfactual` | 本人/本班教师 | `CounterfactualRequest` → `CounterfactualResponse` | 403, 404, 422 | US-024, M-05 |
| GET | `/sim-runs/{sim_run_id}/alignment` | 本人/本班教师 | 无 → `Alignment`（按角色裁剪） | 403, 404 | US-024, US-005 |

#### coder

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| POST | `/sessions/{session_id}/code-artifacts` | 学生本人 | `CodeArtifactCreateRequest` → 202 `CodeArtifactTaskResponse` | 403, 404, 409 SESSION_NOT_ACTIVE, 422 POLICY_BLOCKED/PURPOSE_NOT_ALLOWED, 429 | US-006, US-025, M-06, C-08 |
| GET | `/code-artifacts/{artifact_id}` | 本人/本班教师 | 无 → `CodeArtifactView` | 403, 404 | US-006, M-06 |
| GET | `/sessions/{session_id}/code-artifacts` | 本人/本班教师 | 查询 → `Page<CodeArtifactView>` | 403, 404 | US-006 |

#### evaluation

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/sessions/{session_id}/evaluation` | 本人/本班教师/管理员 | 无 → `EvaluationView`（practical 可空，含 missing_evidence） | 401, 403, 404, 500 INTERNAL_ERROR | US-007, US-013, M-07, 遗漏-04, §3.3.10 |
| GET | `/evaluations/{evaluation_id}` | 本人/本班教师/管理员 | 无 → `EvaluationView` | 401, 403, 404, 500 INTERNAL_ERROR | US-013, §3.3.10 |
| POST | `/evaluations/{evaluation_id}/teacher-review` | 本班教师 | `TeacherReviewRequest` → `EvaluationView` | 400, 401, 403, 404, 409 EVALUATION_VERSION_CONFLICT/REPORT_NOT_CONFIRMED/EVALUATION_LOCKED, 422, 500 | US-013, Q-03, Q-04, A-11, §3.3.13 |
| POST | `/evaluations/{evaluation_id}/re-review` | 本班教师/管理员 | `ReReviewRequest` → `EvaluationView` | 403, 404, 409 RE_REVIEW_LIMIT_EXCEEDED/EVALUATION_LOCKED/EVALUATION_VERSION_CONFLICT, 422 | Q-04, C-04 |

#### report

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/sessions/{session_id}/report` | 本人/本班教师/管理员 | 无 → `ReportView` | 401, 403, 404, 500 | US-008, US-027, M-08, §3.3.12 |
| POST | `/sessions/{session_id}/reports` | 本人/本班教师 | `ReportGenerateRequest` → 202 `ReportTaskResponse` | 400, 401, 403, 404, 409, 500 | US-008, US-027, §3.3.11 |
| PATCH | `/reports/{report_id}` | 学生本人 | `ReportPatchRequest` → `ReportView` | 403, 404, 409 REPORT_LOCKED | US-008 |
| POST | `/reports/{report_id}/confirm` | 学生本人 | 无 → `ReportView` | 400, 401, 403, 409 CONFLICT/REPORT_LOCKED, 500 | US-008, §3.3.12 |
| POST | `/reports/{report_id}/teacher-review` | 本班教师 | `ReportReviewRequest` → `ReportView` | 403, 404, 409 REPORT_NOT_CONFIRMED | US-014 |
| GET | `/reports/{report_id}/export.md` | 本人/本班教师 | 无 → `text/markdown` | 403, 404, 409 | US-014, Q-07 |
| GET | `/reports` | 本班教师/管理员 | 查询 → `Page<ReportView>` | 400, 401, 403, 500 | US-014, C-11, §3.3.16 |

#### profile

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/students/{student_id}/profile` | 本人/本班教师/管理员 | 无 → `ProfileView` | 403, 404 | US-012, US-022, M-03 |
| POST | `/students/{student_id}/profile/refresh` | 本人/本班教师/管理员 | 无 → 202 `AgentTaskView` | 403, 404, 409 | US-022 |

#### admin

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/admin/users` | 管理员 | 查询 → `Page<UserView>` | 400, 403 | US-017, C-11 |
| POST | `/admin/users` | 管理员 | `UserCreateRequest` → 201 `UserCreatedResponse`（含一次性初始凭据） | 400 VALIDATION_ERROR（含 §5.19）, 403, 409 USER_EXISTS（用户名或学号冲突）, 422 INVALID_PASSWORD | US-017, B-07, R-021, §5.19 |
| PATCH | `/admin/users/{user_id}` | 管理员 | `UserPatchRequest` → `UserView` | 400, 403, 404, 409 | US-017 |
| POST | `/admin/users/{user_id}/reset-password` | 管理员 | 无请求体 → 200 `UserCreatedResponse` | 400, 403, 404, 409, 422 INVALID_PASSWORD | US-017，brief v0.4 账号恢复 |
| GET | `/admin/weights/global` | 管理员 | 无 → `WeightConfigView` | 403, 404 | Q-02 |
| PUT | `/admin/weights/global` | 管理员 | `WeightConfigUpsert` → `WeightConfigView` | 400, 403, 409, 422 | Q-02 |
| GET | `/admin/quotas` | 管理员 | 无 → `QuotaConfig` | 403, 409 | US-018 |
| PUT | `/admin/quotas` | 管理员 | `QuotaConfig` → `QuotaConfig` | 400, 403, 409, 422 | US-018, C-16 |
| GET | `/admin/system-config` | 管理员 | 无 → `SystemConfigEntryView[]` | 403, 409 | C-16 |
| PUT | `/admin/system-config/{config_key}` | 管理员 | `SystemConfigUpdateRequest` → `SystemConfigEntryView` | 400, 403, 404, 409, 422 INVALID_CONFIG_VALUE | C-16, R-012 |
| GET | `/admin/system-config/{config_key}/history` | 管理员 | 无 → `number[]` | 403, 404, 409 | R-044 |
| POST | `/admin/system-config/{config_key}/restore` | 管理员 | `SystemConfigRestoreRequest` → `SystemConfigEntryView` | 400, 403, 404, 409, 422 INVALID_CONFIG_VALUE | R-044 |
> 用户名规则（R-021）：`POST /admin/users` 的 `username` 必须为纯数字字符串 1–15 位（`^[0-9]{1,15}$`，§5.19）；格式非法 400 VALIDATION_ERROR；重名 409 USER_EXISTS（`ux_users_username` 唯一索引防重，纯数字无大小写问题）。

#### events

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/events/stream` | Bearer JWT，按 §3.7 校验范围 | 必填查询参数 `scope_type`（`session` 或 `class`）、`scope_id`（对应资源 ID），可省略请求头 `Last-Event-ID` → `200 text/event-stream`（每帧 `EventView`） | 400, 401, 403 | US-002, US-012, brief §2.2 |
| GET | `/events` | 登录 | 按 §3.3.19 查询 → `Page<EventView>` | 400, 401, 403, 500 | US-009, US-012, C-11 |
| WS | `/ws/sandboxes/{sandbox_id}/terminal` | 一次性票据 | `ticket` 查询参数 → WS 帧 | 4401, 4403, 4409, 4410, 4411 | US-003, B-03 |

#### platform

| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
| GET | `/healthz` | 公开 | 无 → `{"ok": true, "db": "up"\|"down"}` | — | §1.2 |

> `/healthz` 为基础设施探针，位于 `/api/v1` 前缀之外（§1.2 健康检查约定；2026-12-05 统一命名并登记，审查发现 6 闭环）。

### 3.3.1 列表接口查询参数（C-11）

所有列表接口均支持 `limit`（int，默认 20，最大 100）与 `cursor`（string，不透明）；分页参数可与其他过滤任意组合（AND）：

| 接口 | 查询参数（字段/类型/默认值） | 可组合性 / 说明 |
|---|---|---|
| `GET /classes` | `status`：`active\|archived`，默认全部；`role_view`：`teacher\|student`，省略时使用当前数据库角色 | 按 §3.3.2 授权后应用筛选与分页 |
| `GET /classes/{class_id}/members` | `status`：`active\|removed`，默认 `active`；`q`：string，按学号/姓名模糊 | 与分页组合 |
| `GET /classes/{class_id}/assignments` | `status`：`draft\|active\|closed`，默认权限范围内全部；`scenario_id`：string 可选 | 与分页组合 |
| `GET /classes/{class_id}/evaluations` | `status`：`auto_draft\|missing_evidence\|teacher_reviewed\|confirmed\|archived`；`student_id`；`from`/`to`（带时区 ISO 8601） | 按评价创建时间闭区间过滤，多条件 AND，见 §3.3.15 |
| `GET /classes/{class_id}/policy-events` | `student_id`；`stage`：`pre\|post`；`decision`：`block\|mask\|allow`；`rule_id`；`from`/`to` | 多条件 AND；仅本班 |
| `GET /classes/{class_id}/grades.csv` | `from`/`to`；`assignment_id`；`status` | 导出按 session 逐行（C-06） |
| `GET /scenarios` | `kind`：`web_attack\|log_analysis`；`status`（管理员）；`q` | 按 §3.3.6 先限权再筛选 |
| `GET /sessions` | `student_id`（教师必填非空，学生忽略）；`class_id`；`assignment_id`；`status`（`SessionStatus`）；`from`/`to`（带时区 ISO 8601） | 按 `created_at` 闭区间过滤，`created_at`、`session_id` 均降序，授权见 §3.3.7 |
| `GET /sessions/{session_id}/messages` | `after_seq`：int；`kind`：`normal\|hint\|refusal\|degraded` | 按时间升序；与分页组合 |
| `GET /sessions/{session_id}/code-artifacts` | `status`：`draft\|checked\|rejected\|executed\|exec_failed` | 按创建时间倒序 |
| `GET /reports` | `class_id`；`student_id`；`status`（`ReportStatus`）；`session_id`；`from`/`to`（带时区 ISO 8601） | 按报告创建时间闭区间过滤，教师限本班，见 §3.3.16 |
| `GET /admin/users` | `role`；`status`；`q`（用户名/学号/姓名） | 管理员 |
| `GET /admin/sandboxes` | `state`（SandboxState）、`student_id`、`session_id`、`kind`（`range\|code_exec`） | 管理员，按 §3.3.17 取交集 |
| `GET /events` | `session_id`；`after_seq`（int，默认 0）；`event_type`；`visibility` | 可见性强制过滤；与学生 SSE 同源 |
| `GET /sessions/{session_id}/log-analysis/dataset` | `cursor`；`limit`（日志条目分页，默认 200，最大 500） | 仅 log_analysis 会话 |

### 3.3.2 班级与成员管理（R-044 Classes C-01～C-09、Classes-01、B01–B04）

**读取与授权（C-01～C-03）**

- 角色、账号状态以当前数据库记录为准（§0.1）。班级列表中，教师仅见 `classes.teacher_id` 为本人的班级，学生仅见本人 `class_members.status='active'` 的班级，管理员可见全部。筛选和分页在角色范围内进行。
- `GET /classes` 省略 `role_view` 时使用数据库角色。教师仅可显式传 `teacher`，学生仅可显式传 `student`。管理员必须省略。角色错配、非法值或管理员传入任一值均返回 400 `VALIDATION_ERROR`。
- 对 §3.3 的班级详情、班级 PATCH、成员列表、成员添加、CSV 导入和成员移除，受限角色访问外班和未知班均返回相同的 403 `FORBIDDEN`，响应无法区分班级是否存在。管理员访问未知班返回 404 `NOT_FOUND`。成员移除的班级状态与成员查询顺序见本节写入规则。
- 学生退班后，该班级从其列表排除，班级详情返回 403 `FORBIDDEN`。学生仍享有对本人既有会话的读取权限，含 §3.7 的本人会话订阅。

**班级与成员写入（C-04～C-09、Classes-01、B01–B04）**

- `POST /classes` 由教师创建，`teacher_id` 取当前数据库加载的用户身份，`class_id` 由应用层生成，格式为 `cls_{ULID}`（§0.1）。成功返回 201 `ClassView`。省略 `term` 或显式传 `term: null` 时，`classes.term` 均写入 SQL `NULL`，成功响应 `ClassView` 均包含 `"term": null`。运行时 OpenAPI 的 `ClassCreateRequest.required` 不含 `term`，`term` 接受 JSON `null`，其字符串分支的 `maxLength` 为 32。
- `PATCH /classes/{class_id}` 只应用请求中出现的字段，省略即保留。显式 `term: null` 清空，`status: null` 返回 400 `VALIDATION_ERROR`。POST 的必填 `name` 与 PATCH 提供的 `name` 均接受 1–128 个 Unicode 码点，空字符串、129 个及以上码点或显式 `null` 均返回 400 `VALIDATION_ERROR`，无写入。原样保留空格。POST 和 PATCH 的非空 `term` 最多 32 个 Unicode 码点，超限返回 400 `VALIDATION_ERROR`，无写入。
- 五条写路由为 `POST /classes/{class_id}/members/import`、`POST /classes`、`PATCH /classes/{class_id}`、`POST /classes/{class_id}/members`、`DELETE /classes/{class_id}/members/{student_id}`。身份及路由和班级授权通过后，任一 `Idempotency-Key` 请求头（含空值、重复和不同大小写的头名称）均返回 400 `VALIDATION_ERROR`，错误响应不回显头值，业务与事件均无写入。省略该头时按各接口正常处理。
- CSV 仅本班教师或管理员可导入，学生一律 403。事务内锁班并核验归属，按授权、幂等头、归档、文件校验顺序处理。归档返回 409 `CONFLICT`。拒绝请求不建号、不改成员、不写事件。
- 成员添加以单一事务处理整批。请求中 `student_ids` 重复，或任一 ID 不存在、对应账号角色不是 `student`、账号已禁用，均返回 400 `VALIDATION_ERROR`，整批无写入。首次添加生成 `active` 成员，已 `active` 的成员保持原值。复加 `removed` 成员恢复 `active`，保留首次 `joined_at` 并清空 `removed_at`。成功时一律返回 200 `ClassMemberView[]`，涵盖首次添加、复加和整批已 `active`。
- 移除成员时，先完成身份、路由及班级授权，再检查 `Idempotency-Key`，随后判断班级状态。班级归档即返回 409 `CONFLICT`，涵盖已有成员与未知成员，且在查询目标成员前返回。仅在班级 `active` 时查询目标成员，查无此成员返回 404 `NOT_FOUND`。这些错误均无业务或事件写入。
- 首次移除将成员置为 `removed` 并写入 `removed_at`，返回无响应体的 204。重复移除已有的 `removed` 行仍返回 204，保留原 `joined_at` 和 `removed_at`。在归档班级上添加成员返回 409 `CONFLICT`，无写入。
- 管理员执行已有权限的班级 PATCH、成员添加或成员移除时，每个实际产生变更的请求写一条 §3.8 的 `class.admin_mutation`。相同值的 PATCH、整批成员均已 active、重复移除均为无状态变化的成功请求，不产生该事件。教师写入不产生该管理员事件。管理员写入须与其同事务审计同批启用。

### 3.3.3 用户管理与账号恢复（US-017、R-044）

- 仅当前数据库身份为 active 管理员且已完成首次改密者可用。沿用 §0.1、§5.14 鉴权，未授权角色一律 403 `FORBIDDEN`，不披露目标存在性。GET 沿用 §3.1、§3.3.1 的分页和筛选，仅返回 `Page<UserView>`，不得返回凭据。
- 创建、PATCH、重置在鉴权后拒绝任何 `Idempotency-Key`（含空值、重复头）并返回 400 `VALIDATION_ERROR`。不缓存或重放凭据。事务内按 user_id 固定顺序锁定操作者与目标用户（创建仅锁操作者），以锁后最新记录复核 JWT、身份与权限，再查验目标。目标不存在 404 `NOT_FOUND`。并发互降权或互禁用不能同时成功。
- 创建为 active 本地用户，ID 为 `usr_{ULID}`。用户名和非空学号的数据库唯一冲突（含并发）统一 409 `USER_EXISTS`，不覆盖原账号。创建和 PATCH 的 display_name 为 1–64 个 Unicode 码点，student_no 为 1–32，email 为 1–128，禁止 NUL，学号保留前导零。字段、类型或长度非法返回 400 `VALIDATION_ERROR`。
- PATCH 省略字段保持原值，仅 email、student_no 可显式传 null 清空。空对象或同值返回 200 原视图，不写事件。不得修改用户名、凭据与认证源。禁止自禁用、自降权或移除最后一个 active 管理员。教师仍负责 active 班级或学生仍是 active 成员时，不得改为其他角色。以上状态冲突返回 409 `CONFLICT`，不自动迁移班级或删除历史。禁用、改角色提交后按现有 §0.1、§3.7 重新鉴权。
- 重置仅限其他 local 账号，自重置或目标为 oidc 返回 409 `CONFLICT`。不修改角色、班级、账号状态，disabled 账号重置后仍禁用。每次成功重置均轮换密码，禁止自动重试。提交后旧密码和旧 JWT 立即失效，活动流按 §3.7 在下一批终止。验收须覆盖 CSV 建号响应丢失后由管理员恢复、并发撤权和回滚无泄漏。
- 教师建班与管理员修改该教师角色在同一 `users` 行上串行化，锁持有至事务结束。建班取得锁后重新核验凭据、账号状态和教师角色，失权按鉴权规则拒绝。改角色取得锁后按最新已提交状态检查 active 班级，已有任教班级则拒绝改离教师角色（409 `CONFLICT`）。
- 班级 PATCH 将 archived 恢复为 active 时，与负责人角色变更在该班 `teacher_id` 对应的同一 `users` 行上串行化，锁持有至事务结束。锁后复核负责人仍为教师，否则返回 409 `CONFLICT`，整次请求无变更、不写审计事件。
- 重置在请求授权后、申请行锁前读取目标当前密码哈希，锁后以数据库最新值比对。等待期间密码发生变化时返回 409 `CONFLICT`，不覆盖新凭据、不写审计事件、不通知。重置只由服务端按 §5.14 安全随机生成新密码，长度为 max(12, `auth.password_min_length`) 至 128 位（含边界），策略无法满足时返回 422 `INVALID_PASSWORD`，无写入。

### 3.3.4 四维权重（Q-02、A-10、R-044 P0-4 A）

**授权与输入**

- 全局 GET/PUT 仅管理员可用。班级 GET/PUT 仅本班教师与管理员可用，归档班仍可读。学生、外班教师与教师访问未知班均返回 403 `FORBIDDEN`，管理员访问未知班返回 404 `NOT_FOUND`。
- PUT 在同一事务内先取得作用域锁，再锁操作者行，沿用 §3.3.3 复核 JWT、账号状态和角色，班级还须复核教师归属或管理员身份。授权后按 §3.3.2 拒绝任意 `Idempotency-Key`（400 `VALIDATION_ERROR`，不回显），再拒绝归档班写入（409 `CONFLICT`）。错误均无业务或事件写入。
- PUT 必传 `config_json` 与 `effective_from`。后者为 null 表示立即生效，或传带时区的 ISO 8601 时间串，统一转 UTC。缺字段、额外字段、非法时间、类型错误均为 400 `VALIDATION_ERROR`。四维恰含 §3.4 的四个 JSON 数值，不接受布尔、字符串或 null。
- 各值须有限、在 [0,1] 内且可精确表示为万分之一的整数倍。按十进制精确求和必须为 1，禁止取整、容差和自动归一化。数值越界、精度或总和不符返回 422 `INVALID_CONFIG_VALUE`。应用层校验严于 §2.2 的 SQL 容差。

**选版、并发与返回值**

- 全局写以 §2.3.1 全局第 1 版行作为固定锁点（缺失返回 409 `CONFLICT`），班级写锁对应班级行。锁持有至事务结束。获锁后用新语句读取最新已提交版本，首个班级版本为 1，后续在同作用域最大 version 上加 1。新行 ID 为 `wgt_{ULID}`，created_by 为操作者，created_at 取锁后数据库写入语句时间，避免沿用等待前的事务时间。
- 表内 `is_active` 标记该作用域最新写入版本。先清旧标记再追加新行，满足唯一索引。仅此标记可改，保留全部版本。读取不按此标记筛选，也不依赖定时切换。
- 一次读取使用同一 SQL 语句快照与数据库语句时间 t。仅考虑可见且 `COALESCE(effective_from, created_at) <= t` 的行。班级读取优先本班，无候选才回退全局。全局只看全局。作用域内依次按上述生效时间、version 降序取首行。同刻后写胜出。允许过去时间，按所填时间排序，仅在提交可见后参与后续读取。未来版本到期前保留原选择。
- GET 成功返回 200 和选中的真实作用域及版本，无候选返回 404 `NOT_FOUND`。PUT 成功返回 200 和本次保存的版本。视图 `is_active` 表示该版本按上述规则在返回时的读取快照中是否胜出，GET 恒为 true。未来或较早的补录版本可返回 false。
- 同作用域最新写入行与请求的四维值和生效时间相同（时间按 UTC 比较）时直接返回该行。若两者时间均为 null 且该行已被后续到期版本取代，仍须追加即时版本。班级首次覆盖即使等于全局也须独立建版。管理员新建版本按 §3.8.4 审计。

### 3.3.5 管理员配额、配置与恢复（R-044 P0-2、P0-5、P0-6）

- 六条路由仅当前 active 管理员完成首次改密后可用，沿用 §3.3.3 鉴权。先授权再判断键或版本是否存在，非管理员 403 `FORBIDDEN`，未知键或不存在的历史版本 404 `NOT_FOUND`。成功均为 200，带 `Cache-Control: no-store`，不得把值或请求原文写入日志。
- 通用 GET 返回 §5.13 的 41 项，按 config_key 升序。历史 GET 返回本键已归档版本号数组，降序，无历史为 []。恢复 POST 只接受 `{"version":正整数}`，从该键可信历史取值，按当前规则重验并写为新版本，即使值等于当前值也保留恢复事实。普通 PUT 只为实际变化的键建版，同值不改时间、不发事件。
- QuotaConfig 完整映射九键。max_active_sessions_per_student 对应 session.max_active_per_student，三个 max_* 配额字段对应同名 quota.*，cpu_cores、memory_mb、pids_limit 合成 sandbox.default_limits，其余四个秒数字段对应同名 sandbox.*。配额 GET/PUT 一律返回全量 11 字段。
- 关联集合 D 为配额全部九键（配额入口）或指定单键（通用与历史入口）。涉及 §5.13.1 第 19–21 项任一时纳入该三键，涉及 lease_ttl_seconds、lease_max_seconds、heartbeat_grace_seconds 任一时纳入该三键。其余键独立。
- 成功响应头 `X-Config-Versions` 按键升序输出 D 的当前版本（通用 GET 为全部 41 键），格式如 `auth.password_min_length=1,elo.k_factor=3`。同一语句快照取得值与版本，写响应对应本次事务完成后的状态。版本初值 1，按 §3.8.5 取得。该头及下述写请求头均须声明于 OpenAPI。
- 三条写路由先拒绝任意 Idempotency-Key（含空值和重复，不回显），必须有且仅有一个 X-Config-Versions 头。逗号分隔，每项为完整键名、等号、无前导零 ASCII 正整数（≤9007199254740991），项两端可有空格。须覆盖 D，可直接回传全表头。缺项、重复键、未知键、格式错误或请求外层结构错误均为 400 `VALIDATION_ERROR`。
- 同一事务按键名字节序锁 D 内 system_config 行，再锁操作者并按 §3.3.3 复核凭据和权限。获锁后以新语句读取最新已提交配置和历史，只比较 D 内版本。过期、版本耗尽、注册键缺行、历史完整性失败均为 409 `CONFLICT`。校验拟提交值与关联键的最终组合，非法值返回 422 `INVALID_CONFIG_VALUE`。未变化的无关键不参与冲突判定。
- 键锁持有至事务结束。依次写入配置、§3.8.5 历史及审计，任一失败全部回滚。成功提交确认后按 §5.4 逐事件通知，失败或未确认绝不通知。通知失败保留持久记录，沿用 §5.13 轮询补读。

### 3.3.6 作业、场景与会话准入（R-047 D1–D4）

**读取与选择（D1）**

- 每次先按 §0.1 鉴权，复核数据库身份、角色和资源授权。普通参数错误按 §3.2 返回 400 `VALIDATION_ERROR`。拒绝越权访问时不透露资源是否存在。下列筛选、游标和可见性检查均在授权范围内执行。
- 本班任课教师可查看本班全部状态的作业，含已归档班级。管理员不因管理员身份取得此列表权限。教师可选全部 `published` 场景，无需已有作业。
- 学生须在 `active` 班级且成员关系为 `active`。仅可见该班 `active` 作业且场景为 `published`，数据库当前时间在闭区间 `[start_at,due_at]` 内，空端点无限制。场景须至少有一个满足上述条件的作业，按场景去重。退班、归档、关闭、到期或下架后不再凭该作业取得新访问，既有本人会话读取和订阅仍按 §3.3.2、§3.7。
- 作业列表的外班、未知班和无权角色均返回 403 `FORBIDDEN`。场景详情对学生、教师适用与列表相同的可见范围，范围外或未知同为 403。管理员沿用既有场景列表的已发布且按班布置范围，`status` 只做交集过滤；管理员场景详情按 §0.1，未知返回 404 `NOT_FOUND`，不改变管理端场景写权限。
- `ScenarioView.public_spec` 仅取 `spec_json.public`，禁止返回其他分区、内部难度或运行配置。学生 `image_ref` 固定返回 null。其他字段按 §3.4 返回，不在响应中混入作业或其他学生信息。
- 两个列表按同一语句快照先限权再应用 §3.3.1 的全部筛选条件，条件间取交集。场景 `status` 仅管理员可传，枚举见 §3.4，其他角色传入返回 400。`q` 在场景名称或代码中做不区分大小写的字面子串匹配，空串不限，百分号与下划线无通配含义。
- 作业按 `assignment_id`、场景按 `scenario_id` 各自升序，游标表示上一页末项 ID，严格从其后读取，限 1–100 条，默认 20。沿用班级列表的不透明游标编码，无效游标 400，每页重新限权。有更多结果时才返回 `next_cursor`，否则返回 null。已授权无匹配项返回 200 空页。

**作业发布与变更（D2、D3）**

- POST 仅本班教师，PATCH 仅本班教师或管理员。教师越权或未知班级、作业同为 403，管理员 PATCH 未知作业返回 404。通过授权后拒绝任意 `Idempotency-Key`，含空值和重复头，返回 400 且不回显。归档班写入返回 409 `CONFLICT`。请求超时先回查，不自动重试。
- 创建取当前教师为 `assigned_by`，生成 `asg_{ULID}`，固定 `draft`，`weight_config_id=null`。仅可引用已发布场景，教师不可见或未知场景均为 403。创建成功返回 201，修改成功返回 200，均返回完整 `AssignmentView`。
- `title` 最多 128 个 Unicode 码点，原样保存。`title/start_at/due_at/grading_deadline` 创建省略存 NULL，PATCH 省略保留原值，显式 null 清空。非空时间须为带时区的 ISO-8601 时间，统一为 UTC，按实际时刻比较。视图返回存储值，评定截止缺省时沿用 §2.2 的动态计算，未设截止日期则无派生日期。
- `max_attempts` 仅接受 1–3 的整数，创建默认 3。PATCH 的次数、状态可省略，不接受显式 null。保留 §2.2 的历史物理约束。上线前核对超出 3 的历史记录，发现即报告并暂停受影响作业的变更与新准入，禁止静默截断或回填。 历史 `max_attempts > 3` 的作业在授权后拒绝 PATCH，返回 409 `CONFLICT`，无写入。
- PATCH 对合并后结果校验。两端都有值时必须 `start_at < due_at`，否则 400。可更新标题、时间、次数及 §3.4 所列状态，允许关闭、延期后重新激活。每次激活含重开都复核场景仍发布、时间窗合法且未过期、次数范围合法，允许开始时间在未来。未发布或已过期返回 422 `SCENARIO_NOT_ASSIGNED`。次数收紧不追溯撤销已有会话。
- 创建及实际修改必须同步启用 §3.8.6。无差异 PATCH 返回原视图，不写新事件。失败不留下作业、部分字段变更或通知。

**并发与会话创建（D4）**

- 会话创建按 §2.5 先获取学生事务锁。作业写与会话创建共用以下相对顺序，跳过不涉及的资源。按班级、操作者账号、成员关系、作业、场景顺序锁定，最后通过共享事件入口取号。班级写入按 §2.5 串行，读取依赖使用共享行锁，修改行使用排他行锁，持有至事务结束。预读 ID 仅用于定位。
- 锁后以新语句复核 JWT（含凭据与有效期）、当前角色、状态、班级归属和关联记录，时间窗使用锁后数据库实时时刻。现阶段学生仅传 `assignment_id` 与 `client_request_id`（后续重建来源见 §5.7.2），场景及版本由作业推导。未知作业、外班、非有效成员或非学生统一 403。班级、作业、场景状态或时间窗不满足 D1 时返回 422 `SCENARIO_NOT_ASSIGNED`。关联不一致返回 422 `ASSIGNMENT_MISMATCH`。
- 请求标识为 8–64 个 Unicode 码点，不裁剪或归一化。可省略 `Idempotency-Key`，若提供必须为唯一头值，按原始值字节与标识的 UTF-8 编码精确相等，空值、重复或不符返回 400。摘要为标识 UTF-8 字节的 SHA-256 小写十六进制串，固定 64 位，按学生隔离。不得将标识或摘要放入响应、事件或日志。
- 上述授权及输入校验通过后，按学生与摘要查重，先于次数和活动配额拒绝。命中同一作业时，回读前须在本事务确认原会话属于当前学生，且其班级、作业和场景标识与本次获授权的关联一致。非本人返回 403，关联不一致返回 422 `ASSIGNMENT_MISMATCH`。重放仍须满足当前新准入访问权限，不得以历史会话读取权代替。仅通过复核才返回 202 和原会话当前视图，不新增会话、尝试、任务、推演或事件。作业不同返回 409 `IDEMPOTENCY_CONFLICT`，不披露原作业。请求唯一索引冲突时回滚，重新鉴权和查重，再按同一规则处理。尝试号唯一冲突仍按 §2.5。

**分期开放（R-049 D5）**

- B4 作业写入、0005 迁移、§2.2 物理基线同步及真实验收完成后，才可在隔离合成测试环境接通正式 `POST /api/v1/sessions` 的日志场景创建。沿用 R-046，T06 仍为 CONDITIONAL，auth 不部署，不接入真实网络目标。此项不授权部署。
- 先完成上文鉴权、授权、输入、关联与幂等检查。身份无效、越权、作业状态或关联不符仍按原规则拒绝，未知作业与外班同为 403。授权通过后同键异作业仍返回 409 `IDEMPOTENCY_CONFLICT`。上述结果均优先于 503，不得借场景类型区分无权资源。
- 分期期间两类场景同键同作业且全部授权与关联复核通过时，返回 202 `StartSessionResponse`。按当前数据投影原会话 `SessionView`，沿用该会话的 `stream_url`，`sandbox` 与 `task` 均显式返回 null。不读取或挑选历史任务与容器详情，不重建资源，不重算尝试或配额。此规则仅适用于分期重放，不改变既有读取权限或以后首次真实创建的响应。
- 仅在上述检查通过且未命中重放时，若为 `web_attack` 且沙箱分支尚未通过验收，立即返回 503。此判定先于下文存量数据、尝试次数与活动配额检查。按 §3.4 的 `ApiError` 返回，`error.code` 为 `SCENARIO_UNAVAILABLE`，`error.message` 固定为 `当前场景暂不可用`，`error.details` 为 `{}`，保留标准 `error.request_id`。不得回显输入、资源或内部信息，不自动重试。
- 该 503 分支不产生任何写入，不保存请求摘要，不创建会话、任务、推演、沙箱或事件，不取号、不通知、不占尝试和配额、不调用外部服务。场景状态不变，不得伪造启动成功、下架或启动失败。恢复真实 Web 新建须另行核验原有隔离、安全和启动验收要求。

**通过分期检查的新建请求**

- 新建准入通过授权且查重未命中时，先核验存量数据。作业 `max_attempts > 3` 或日志场景 `spec_json.public.dataset.dataset_id` 缺失、非字符串、为空串或仅含空白字符时，拒绝并上报，返回 500 `INTERNAL_ERROR`。不写业务行或事件，不发通知，不泄露异常值。
- 未命中时先按学生及作业统计占用行数。`provisioning/active/completing` 各暂占一次，完成或主动放弃只计一次，按状态或结束原因取并集，同一行不重复计算。`failed/aborted` 不占用。达到作业上限返回 409 `ATTEMPT_CONFLICT`。再按 §2.5 跨作业校验活动配额，超限按 §5.7 对应的 `QUOTA_EXCEEDED` 规则返回 429，含 `details.scope=active_sessions` 及 `Retry-After: 1`（秒）。通过后按全部历史分配编号，摘要和会话同事务保存。
- 日志场景执行 §4.7。首次创建与同键重放均返回 `StartSessionResponse`，`stream_url` 取 §3.7 的相对路径 `/api/v1/events/stream?scope_type=session&scope_id={session_id}`。新建拒绝或回滚不占名额，重启后沿用已提交的去重记录。

### 3.3.7 会话列表（US-012、R-050 D6）

每页按 §3.2 复核身份、角色与资源范围。查询在同一语句快照中先限权，再按 §3.3.1 取筛选条件的交集。以 `sessions.class_id` 确定班级，关联作业与会话班级不一致的行不得向教师或学生披露。

- 教师仅查当前任教班的会话，含归档班及学生退班前在该班的记录。换任后原教师立即失去该班范围，新任教师可查历史。显式指定无权或未知的班级、作业统一返回 403 `FORBIDDEN`，不区分资源是否存在。`student_id` 仅过滤授权结果，不查全局学生是否存在。
- 学生仅查本人既有会话，含退班和归档后的历史。忽略 `student_id`，其他条件仅过滤本人记录。管理员可查全量，所传条件只作过滤。
- 已授权查询无匹配时返回 200 空页。只按 §3.4 返回 `Page<SessionView>`，不得附带内部请求摘要、任务或沙箱详情。
- `from`、`to` 均包含端点，省略一端则该端不限。沿用 §3.3.6 的不透明游标编码，保存上一页末项的 `created_at` 与 `session_id`，按双降序严格从该项之后读取。仅有后续结果时返回 `next_cursor`，否则为 null。默认 20 条，范围 1–100。
- 教师缺少或传空 `student_id`、无效状态或时间、`from > to`、无效分页参数（含游标）均返回 400 `VALIDATION_ERROR`。

### 3.3.8 日志数据集与最新提交（US-010、A-07、R-051 D7）

#### 请求顺序与权限

1. 三条路由均按 §3.2 鉴权。每次 GET（含续页）在一致快照中按 §3.3.7 校验当前身份、角色和会话范围。学生可读本人历史，当前教师可查任教班级历史，含退班及归档，管理员可读全量。学生和教师须核对作业所属班级、场景 ID 与会话一致。受限角色无权或会话不存在均为 403 `FORBIDDEN`，管理员读取未知会话为 404 `NOT_FOUND`。
2. POST 仅学生本人，按 §2.5 锁内重验凭据、角色和归属。班级、成员、作业须为 active，作业与会话班级及场景 ID 一致，原场景仍 published，数据库当前时间在作业闭区间内（空端点不限）。退班、归档、关闭、下架、过期或关联不符均为 403，已有读取权保留。每次重放也须重验。不重新计算创建次数与配额。
3. 通过授权后，非日志场景统一 422 `SCENARIO_KIND_MISMATCH`，再检查 POST 的会话状态，非 active 为 409 `SESSION_NOT_ACTIVE`。输入错误按 §3.2 返回 400 `VALIDATION_ERROR`。拒绝、重放和 GET 均不写业务数据或事件，不发通知。错误响应不得泄露请求内容、资产标识或内部状态。
4. 只接受本会话唯一且场景 ID 匹配的日志推演行。其 seed 非空且等于 state_json.randomization_seed，dataset_id 非空。缺行、多行、标识不一致或损坏的持久状态一律按 §3.3.6 固定 503 `SCENARIO_UNAVAILABLE` 信封拒绝，禁止任选记录、重算种子或补造提交。

#### 合成数据集 GET

- 应用内只读清单以 `(sessions.scenario_id, sessions.scenario_version, state_json.dataset_id)` 精确选取不可变资产。每项固定算法版本 v1、公开数据集元信息、已排序前的固定证据行和非空合成背景模板集。仅使用教学合成数据，无外部地址、请求指定路径、当前版本回退或动态下载。旧键的算法与内容不得覆盖。数据集 GET 及新序号写入遇缺失、错版或损坏一律按上文固定 503 拒绝。
- v1 资产的 `fields` 按 §3.4 LogEntry 字段次序，所有行只含这七项。设 N 为资产公开的 entries_count，背景行数 B 为 `floor(N × noise_ratio)`（省略比例时为 0），固定行数必须是 N−B。模板按资产内顺序编号，从 0 起。所有时间均为 UTC，存在 time_range 时须在其内。禁止从请求或不受控的场景 JSON 生成行数、路径或模板。
- 定义 H(i) 为 UTF-8 文本 `v1:<原seed>:<i的十进制>` 的 SHA-256 全部字节按大端无符号整数解释。H(0) 偶数选 A、奇数选 B。背景行 i 从 1 到 B，选第 `H(i) mod 模板总数` 项，复制并只将 bytes 增加 `(H(i) div 模板总数) mod 1024`。先固定行再背景行依序编号，按 (ts, 行号) 升序后分页。固定证据不随种子改变。仅返回 LogDatasetView，禁止返回行号、答案、任一内部区或推演整包。
- `limit` 为 1–500，默认 200。首次偏移 0，后续游标为 UTF-8 紧凑 JSON 数组 `["v1",session_id,scenario_id,scenario_version,dataset_id,variant,下一条零基偏移]` 的 URL 安全 Base64。严格校验类型、绑定值及整数偏移 0 < offset < N，非法或错配返回 400。末页 next_cursor 为 null。游标不授予任何访问权。

#### 提交 POST 与结果 GET

- 初始 running 对应 submission、submitted_at 均为 null。已提交时 status 为 submitted，state_json.submission 仅存 `{version,submission_id,client_seq,items}`。items 包含 §3.4 请求除 client_seq 外的四项。允许空数组，notes 省略补 null，时间按 ISO 8601 带时区输入并转 UTC。仅留最新版本，保留原 dataset_id、randomization_seed。响应严格投影 LogAnalysisSubmissionView，不包含内部序号。
- 提交以会话为范围，client_seq 为正整数，可跳号。先比较最新序号。较小或同序不同内容均返回 409 `IDEMPOTENCY_CONFLICT`，不得覆盖。最新同序同内容按留存结果返回原 201，保留原 ID、版本及时间。内容比较以校验并补齐默认值后的 items 为准，忽略对象键序，保留数组顺序。提交使用 client_seq，不使用 Idempotency-Key 去重。
- 首次或更大序号须先确认原合成资产有效。版本从 1 逐次加一，生成新 `sub_{ULID}`，以数据库写入时间设置 state_json.submitted_at。更新推演行并经共享入口在同一事务追加一条 §3.8 `log.submitted`，仅含 sim_run_id、session_id、version、submitted_at。确认提交后通知并返回 201。写入或事件失败一同回滚，返回 500 `INTERNAL_ERROR`，不通知。提交不改变会话状态。
- GET 仅取最新留存结果，未提交返回 404 `NOT_FOUND`。结果 GET 和同序同内容重放不依赖当前合成资产。不向事件、错误、日志写入提交内容。

### 3.3.9 日志会话结束与自动评价（R-054）

仅在隔离合成环境处理 `log_analysis`。E2 由独立 worker 消费既有 PostgreSQL 任务，测试可预置已提交的入队事务。E3 在 D7 与 E2 联测通过后接通学生结束入口。不得把预置任务当作 HTTP 结束验收。自动重试属于 E2，人工 `retry-evaluation`、评价卡读取、报告、画像及其他场景另行验收。此阶段不调用外部模型，不部署。

**E3 · 结束与投递（§2.5、§4.7）**

- POST `/sessions/{session_id}/end` 仅学生本人，`reason` 为 `student_end` 或 `give_up`。按 §3.2 校验，身份无效 401，非学生、未知或他人会话统一 403。按本人锁定会话行，与 §3.3.8 提交互斥。锁后重验账号、凭据、角色和所有权，作业、班级、场景标识关联不符同拒。允许本人结束已持有会话，退班、归档、到期或下架不恢复提交权。非日志场景 422，非 active（含重复结束）409，不重复投递。只按状态防重，不能用请求头改写任务键。
- 验证唯一关联推演、当前留存状态与原版本场景。损坏或无法定位按 §3.3.8 固定 503 拒绝。已提交保持 submitted，未提交保留 running 与两个 null，禁止伪造提交或超时。两者均设 `sim_runs.ended_at` 为结束事务的数据库时间，此时由会话状态封存证据。会话设 completing，保存 end_reason，消耗尝试，仍占活动名额。
- Dispatcher 同事务插入一条 `agent_tasks`，`task_id=tsk_{ULID}`，`session_id` 为本会话，`requester_id` 为学生，`agent_kind=evaluator`、`task_kind=agent_run`、`status=queued`、priority 5、attempts 0、max_attempts 2、timeout_seconds 30。幂等键为 `log-evaluation:<session_id>`，input_json 仅含同值 session_id。保留 §5.5 唯一性，键冲突不得关联到其他任务。
- 按顺序写 `session.completing`、`task.queued`。提交后返回 202 SessionView，不等待评分。入队或事件失败同事务回滚并返回 500 INTERNAL_ERROR。禁止在 API 进程直接执行评价。

**E2 · 领取、恢复与重试（§1.4、§5.5）**

- 只消费上述日志评价任务。按类型、键、会话及日志场景筛选，非本类任务（含 Web）保持原状。按 §5.5 每次用 SKIP LOCKED 取一条到期任务，平局按 task_id 升序。按会话与智能体加事务级 advisory lock，已有同组 running 时不再领取。领取事务将 queued 改为 running，attempts 加一，started_at 取数据库时间，清除旧错误，写 task.running 后提交。无任务不写事件。可循环消费，单步验收同样须真实领取。
- 执行时再次锁定任务、会话，按任务 ID、running、attempts、started_at 校验本次领取资格。过期执行者、已取消或已终结的任务不得再提交结果。核对 requester 与学生、任务键与输入、原场景与作业关联、completing 及合法 end_reason，不接受客户端传入的证据、答案或分数。会话与评价按数据库真实状态串行处理。
- 执行事务失败先全部回滚。独立短事务按本次领取资格处理失败。一般执行异常为 INTERNAL_ERROR，首次和第二次失败分别退避 1、3 秒，按数据库失败时间计算可重领时点，重排为 queued 并写 task.queued。第三次失败为 failed。超时直接 failed，错误码 AGENT_TIMEOUT。终态设置 finished_at 并写 task.failed。任务状态、事件写入失败均回滚，留待恢复。会话保持 completing，不得释放名额。
- 仅在旧执行者已停止的独占重启恢复阶段重排本类遗留 running，清除旧领取资格，保留已消费次数，耗尽则失败。运行中按 started_at 与 timeout_seconds 回收超时，提交前也要检查时限。取消按 §5.5。失败后的人工重试入口在另行接通前保持关闭。

**E2 · 评价与释放（§3.3.4、§5.3、§5.9）**

- 在同一一致性快照中调用 E1，读取 §3.3.4 当前生效的本班优先、全局兜底四维权重，保存来源 ID 与原四维快照。按 §5.3 读取并校验 `evaluation.process_penalty`，统计本会话策略事件，一次计算扣分建议。无有效权重、证据损坏或结果违反数据库约束（含实际扣分超过 20）均失败，不截断或回填。worker 不读 events，不扩大权限。
- 每会话只插入一条评价，evaluation_id 取任务 ULID 加 `evl_` 前缀，学生与会话取锁内值，version 1。实战分可用（包括 0 分）为 auto_draft，否则为 missing_evidence 且 practical_score 为 NULL，转教师复核。三维人工分、总分、教师及确认时间保持空。只使用无原文的固定模板评语，标记 degraded。evidence_refs 存 §5.9.5 量化明细及 missing_items，未采集的引用数组为空。不得泄露原文、地址、种子或答案。
- 同一事务将会话改为 completed 并写 ended_at，保留 end_reason。任务 succeeded，写 finished_at，output_json 仅含 evaluation_id。依次写 evaluation.auto_draft 或 evaluation.missing_evidence、session.completed、task.succeeded。评价、会话、任务和事件要么全部提交，要么全部回滚。仅提交可见后按 S-07 自然释放名额，不另减计数。已有评价不得覆盖，不得重复发出完成事件。
- 全部事件复用 §3.8 类型、载荷与可见性，经共享入口落库，提交后才通知。独立连接验收未提交、空答案、正确提交、并发争领、事务回滚、恢复后旧执行者失效、失败保留名额、成功后再次准入。记录任务成功不表示教师已确认总分。

### 3.3.10 日志练习评价卡读取（R-056）

仅在隔离合成环境开放 GET `/sessions/{session_id}/evaluation` 和 GET `/evaluations/{evaluation_id}`。两入口返回同一份 200 EvaluationView。以下为 §3.3.9 已提交的版本 1 评价，版本 2 按 §3.3.13 读取。仅核验，不改分、补写或通知。班级列表按 §3.3.15 单独验收，其他场景及重试另行验收。

**授权与查找顺序**

1. 每次按 §3.2 鉴权，在同一一致性快照中复核当前身份、角色、会话归属及评价。沿用 §3.3.8 历史范围，学生仅本人，当前任教教师仅本班，含退班及归档。换任后原教师立即撤权，新任可查历史。管理员可读全部本期记录。不得以评价上的教师或学生字段单独授权。
2. 以路径 ID 精确定位，会话入口先查会话，评价入口经评价关联会话。核对作业与会话的班级及场景 ID、会话原场景 ID 与版本、评价与会话的 session_id 和 student_id。学生与教师对无权、未知 ID、非日志场景或关联不符统一返回 403 `FORBIDDEN`。管理员对未知 ID 或非日志场景返回 404 `NOT_FOUND`，已知记录关联损坏按下文内部错误拒绝。不得以错绑数据返回他人成绩。
3. 仅在会话入口已授权且关联有效后，尚无评价返回 404 `NOT_FOUND`。不得用空白评价代替。鉴权和范围拒绝优先于内容校验。

**投影与完整性**

- 会话须为 completed，评价 version 为 1。按 §3.5 显式选取标识、状态、版本、创建时间和分数。scores.practical 取 practical_score，auto_draft 为 0–100（含真实零分），missing_evidence 为 null。三维人工分、weighted_total、evaluator_teacher_id 和 confirmed_at 均为 null。process_penalty 取留存的 0–20 建议值。weights_snapshot 仅含 §3.5 WeightSet 四个数值键，每项 0–1、至多四位小数、十进制和为 1，不读当前权重。
- comment_text 按状态校验固定模板，auto_draft 为“已按日志练习评分规则生成实战分，待教师复核。”，missing_evidence 为“证据不足，请教师复核。”。库内 evidence_refs 须为对象，kind 为 log_analysis，formula_version 为 v1，degraded 为布尔 true，响应 degraded 取该标记。event_ids、sim_step_ids、artifact_ids、message_ids 本期均为空数组，响应 evidence_refs 仅取 event_ids。
- missing_evidence 数组仅取 missing_items，允许单独的 `["submission"]` 或按 suspicious_source、timeline、remediation 顺序排列的无重复子集。缺证据状态必须非空，未提交只对应缺证据。可计分草稿也保留部分缺项（§5.9.1），不以状态清空。禁止透传量化明细或整个 JSON 对象。
- 投影来源缺键、必需项为 null、类型或取值错误、模板或状态不符，统一返回 500 `INTERNAL_ERROR`，message 固定 `Internal server error`，details 为 `{}`，沿用 request_id。不以默认值修补。响应、错误和日志不得泄露原文、地址、种子、答案或异常值。

### 3.3.11 日志练习纯证据报告草稿（R-057）

US-008、US-027、M-01、M-08。在隔离合成环境仅接通 POST `/sessions/{session_id}/reports`。§4.5 的 report_draft 在本阶段由已授权请求触发，既有及新完成的日志会话均可申请。§3.3.9 事务及事件顺序不变。生成失败不影响原评价、会话或名额。报告详情、补充、确认、退回、评分、归档和导出另行验收。不增加采集、权限、服务或外部调用。

**请求与拒绝顺序**

1. 按 §3.2 鉴权。仅学生本人或当前任教教师，管理员无写权。先按角色和归属限权，未知会话、外班、非日志、作业与会话班级或场景不符、原场景版本不符、评价与会话学生错绑均为 403 `FORBIDDEN`。历史读取权不能代替写权。
2. READ COMMITTED 事务先锁定会话行（FOR UPDATE），再按 §3.3.6 依次锁班级、相关账号（按 user_id 顺序）、学生成员关系、作业、场景，最后锁本会话评价。只读依赖取共享行锁，全部持有至事务结束。锁后以新语句复核凭据、当前角色、归属及以上绑定。沿用 §3.3.3 账号拒绝规则。学生账号必须仍为 active 学生、成员 active，原教师换任即撤权，失权统一 403。归档班级返回 409 `CONFLICT`。已完成练习不重开提交，不因作业到期、关闭或场景下架阻止报告生成。
3. 请求体为 §3.5 ReportGenerateRequest，必传 JSON 对象，本阶段仅接受 `{}` 或 `{"student_notes":null}`，两者等价。拒绝额外字段和任何非 null 补充（含空串）。沿用 §3.1，允许省略 Idempotency-Key 或唯一头值逐字节等于本会话服务端键 `log-report:{session_id}`，拒绝空值、重复或不符。请求结构错误按通则 400 `VALIDATION_ERROR`，合法结构的业务限制和头校验在资源授权后执行，违反同样返回 400。错误及日志不得回显输入、字段名或请求头值。
4. 会话未 completed 返回 409 `CONFLICT`，已完成但无评价返回 404 `NOT_FOUND`。仅支持 §3.3.10 的两种 version 1 评价，评价已进入人工评定或报告已锁定时返回 409 `REPORT_LOCKED`。ended_at 缺失、自动评价投影损坏或写入失败按 §3.3.10 固定 500 `INTERNAL_ERROR`。拒绝均不写业务行、任务或事件。

**跨请求人幂等与受理**

- 每会话只生成 version 1 一份草稿。锁内按会话和服务端键跨请求人查已有报告任务，核对任务类型、绑定和版本，检查报告唯一性。不以 §5.5 的请求人唯一索引替代会话串行。相同合法请求含重放均须重新授权。键冲突、绑定冲突或多条候选返回 409 `IDEMPOTENCY_CONFLICT`，无对应成功任务的既有报告拒绝覆盖，返回 409 `REPORT_LOCKED`。
- 首次受理创建 `tsk_{ULID}`，报告 ID 为同一 ULID 加 `rpt_` 前缀。agent_tasks 使用真实首位操作者 requester_id、该 session_id、上述服务端键、agent_kind=reporter、task_kind=report_draft、status=queued、priority=5、attempts=0、max_attempts=2、timeout_seconds=30。input_json 严格仅含 session_id、evaluation_id、report_id 和整数 report_version=1，均由服务端绑定。output_json、error_code、started_at、finished_at 初始为 NULL。只追加一次 task.queued，不预插 reports 或同步调用智能体。
- 事务提交后返回 202 ReportTaskResponse，含预留 report_id 和 §3.5 AgentTaskView。重放返回同一 ID 与已提交任务快照，含 running、重排和终态，不刷新最初请求人、不重排终态、不重复事件。按白名单投影 task_id、status、attempts、开始和完成时间，queued 的内部退避时间不作为完成时间。result 仅成功时为 `{"report_id":报告ID}`，且须与同会话同评价同学生的版本 1 草稿一致，否则为 null（成功但绑定损坏按固定 500 拒绝）。error_code 仅允许 null、INTERNAL_ERROR、AGENT_TIMEOUT。不得透传输入输出对象、请求人、内部键或异常值。

**独立执行事务与证据投影**

- 由原 Dispatcher 调用独立报告处理器。使用 cyberlab_worker，一致快照内依次锁领取任务、会话、评价并重验领取资格，复用 §3.3.9 的 worker 共享恢复锁和截止校验。核对任务与全部输入、会话 completed、原场景版本和日志类型、作业、班级、评价、学生绑定及 §3.3.10 完整性。以执行快照核实班级未归档、成员有效、学生和首位请求人账号仍 active 且角色及归属符合请求条件。对只授 SELECT 的表不加行锁或增权。已失权或绑定损坏不得生成报告，按普通执行失败处理。
- 报告助手仅消费通过校验的结束时间、实战分和缺项，确定性生成以下三节。worker 不读 events，不读取提交正文、账号资料、提示、隐藏答案或模型输出。不调用 LLM。只使用已有事件引用，本期为空，不伪造事件、时间点或成绩。
- reports 绑定预留报告 ID、原 session_id、evaluation_id、student_id，version=1、status=draft、created_at 取数据库默认值。student_notes、teacher_comment、archived_at 为 NULL。sections_json 为且仅为 `{"sections":[...],"missing_evidence":[...],"degraded":true}`。sections 顺序同下表，每项仅含 heading 与空数组 source_refs。missing_evidence 原样保留 §3.3.10 校验通过的 missing_items，含可计分时的部分缺项。
- markdown_text 每节为 `## ` 加标题、一个 LF、该节正文。节间两个 LF，末尾无换行。仅允许下表规定的模板和规范化值。

| heading | 正文 |
|---|---|
| 练习时间线 | `练习结束：{时间}`，用 sessions.ended_at 的 UTC 时间，固定 YYYY-MM-DDTHH:MM:SS.ffffffZ |
| 实战评价 | auto_draft 用 `实战分：{分数}（待教师复核）`，十进制两位，保留 0.00。missing_evidence 用 `证据不足，待教师复核。` |
| 缺失证据 | 无缺项用 `无`，否则将 submission、suspicious_source、timeline、remediation 分别映射为“提交”“可疑来源”“时间线”“处置建议”，按原顺序用“、”连接 |

- 禁止覆盖已有报告。插入草稿、任务 succeeded、finished_at 和 output_json（仅 report_id）同事务完成。依次追加 report.draft（aggregate_type=report、aggregate_id=report_id、version=1、degraded=true）和 task.succeeded。所有任务事件以 task 为聚合、task_id 为聚合 ID，全部事件绑定原 session_id，严格按 §3.8 载荷和可见性经共享入口写入，确认提交后才按 §5.4 通知。任一写入失败全部回滚，通知遗漏不重放业务。

**调度与分阶段验收**

- §3.3.9 只领评价的限制对原评价分支保持有效。相同 worker 新增独立报告分支，仅领取符合上述类型、键、ID、参数和输入绑定的 completed 日志报告任务。错绑、其他任务或场景不领、不改、不恢复。可变的请求人权限仅在执行时重验，不得因换任而跳过已领取任务的失败处理。
- 两类任务共用 §5.5 队列及 §3.3.9 角色、共享与独占恢复控制。按 priority、created_at、task_id 升序从到期任务中 SKIP LOCKED 领取，同 (session_id, agent_kind) 事务互斥并复查 running。仅按已验证的任务类型选择处理器。领取、失败回写和恢复均守住对应任务范围，执行和失败回写按 task_id、running、attempts、started_at 匹配领取，旧领取和取消不得提交。
- 沿用 §3.3.9 的 task.running、重排 task.queued、终态 task.failed 和退避语义。普通失败独立事务回写 INTERNAL_ERROR，1 秒、3 秒后重试，第三次失败终止。超时 AGENT_TIMEOUT 直接终止。仅旧实例停止后独占重启恢复，保留已用次数。不得借重放增加重试次数。
- 先以隔离库已领取任务独立验证处理器、模板、授权失效、缺证据、零分、重复、回滚与提交后可见性。再接调度，验证两类任务共存、错领、竞争、超时、重启和旧领取拒绝。最后接 HTTP，实测学生与教师并发重放、锁后撤权、入队到草稿及失败后原评价不变。各阶段按实际跑通的链路验收。

### 3.3.12 日志报告详情与学生确认（R-058）

US-008、US-027、M-08。仅隔离合成日志，承接 §3.3.11 的原始 version 1 证据草稿。auto_draft 和 missing_evidence 均可生成、读取和确认。确认只锁定学生看到的报告版本，不改变评价、补分或确认总分。评价 v2 确认后仍按 §3.3.13 回读本节冻结的报告。补充、复评、归档和导出另行验收。

**GET `/sessions/{session_id}/report`**

1. 采用 §3.3.10 同一只读一致快照，含身份、凭据、角色、历史范围、关联、任务与内容。学生仅本人，教师仅当前任教班，含退班及归档历史。换任立即撤销原教师范围，新任可查。管理员可读本期全量。不得以生成任务的 requester_id 推断读取权，也不因原请求人离任而拒绝新任。
2. 先按会话限权，核对班级、作业、场景 ID 和原版本、评价与报告的 session_id、student_id 及报告的 evaluation_id。学生或教师对未知、越权、非日志、归属错绑一律 403 `FORBIDDEN`。管理员对未知或非日志返回 404 `NOT_FOUND`，已知错绑按固定 500 拒绝。仅对已授权且关联正确的会话，尚无报告（含未生成、仍在处理或失败）返回 404 `NOT_FOUND`。不回传预留 ID 或任务信息。
3. 仅返回下述完整性核验通过的 200 ReportView。GET 不写报告、事件或任务，不调用智能体，不重试或重新生成。

**共同完整性与投影**

- 报告须是该会话唯一一行，version 为 1、status 为 draft 或 student_confirmed。会话 completed 且 ended_at 非空，自动评价满足 §3.3.10。根据 report_id 的 ULID 精确定位原 `tsk_` 任务，须为 succeeded。按 §3.3.11 核对 session_id、agent_kind、task_kind、priority、max_attempts、timeout_seconds、键、报告 ID 及 input_json 完整绑定（report_version 必须是整数 1）。output_json 仅含一致的 report_id。不得用任意成功任务代替。
- 按 §3.3.11 以原 ended_at、实战分、缺项重建预期值。逐字校验 markdown_text，严格比对 sections_json 的键集合、类型、数组顺序、标题、空引用、缺失项和布尔 true（对象键顺序无关）。student_notes、teacher_comment、archived_at 均须为 NULL。原始存储缺项、重复、状态错误、任务或内容不符，按 §3.3.10 固定 500 `INTERNAL_ERROR` 拒绝，不修补或返回异常值。先判归属再验内容。
- 仅按 §3.5 ReportView 返回报告、会话、评价及学生 ID，version、created_at、markdown_text 和上述三个空字段。report_status 取 status，sections、missing_evidence、degraded 仅取已核验的同名章节对象字段。响应不含原始 JSON、任务明细、内部证据或请求人。API 和 reporter 可共用 common 内无依赖的纯模板函数，API 禁止直接调用或导入智能体。

**POST `/reports/{report_id}/confirm`**

1. 仅学生本人。按 §3.2 鉴权，报告 ID 仅预定位会话，未知 ID、非本人、非学生、非日志及错绑统一 403 `FORBIDDEN`。沿用 §3.3.11 的 READ COMMITTED 事务和锁顺序，先锁本人会话，再锁班级、账号、成员、作业、场景、评价，最后按原 ID 和会话锁报告行 FOR UPDATE。锁持有至事务结束。成功任务只读，不逆序获取 worker 任务锁。
2. 锁后新语句重验 JWT 凭据与有效期、账号状态、角色、本人、成员 active、班级与作业和场景绑定及报告归属。账号错误沿用 §3.3.3，退班、失权、未知或错绑同为 403。已归档班级返回 409 `CONFLICT`。作业到期、关闭或场景下架不撤销本人确认权。不得以历史读取权替代确认权。
3. 授权后要求请求体严格为零字节，拒绝空白、JSON null、空对象及其他非空输入。Idempotency-Key 可省略或为唯一头值且逐字节等于 `report-confirm:{report_id}`。空头、重复、不匹配或请求体非空均为 400 `VALIDATION_ERROR`，details 为 `{}`。错误和日志均不得回显正文、字段名、头值、证据或异常值。
4. 按锁内最新记录判定。已 student_confirmed 返回 409 `REPORT_LOCKED`，同键重放同拒。draft 须通过上述完整性核验，再仅改变 status 为 student_confirmed。保留版本 1、原证据、正文、创建时间和关联。禁止改动任务、评价或原始提交。后续生成请求遵循 §3.3.11 的报告锁定拒绝。
5. 同一事务经共享入口追加唯一 report.student_confirmed，绑定原 session_id，aggregate_type=report、aggregate_id=report_id、actor_id=本人、visibility=teacher，载荷仅 report_id、version=1。提交成功后按 §5.4 通知并返回 200 ReportView，report_status 为 student_confirmed。写入或事件失败全部回滚，固定 500，不通知。通知遗漏不重复确认。并发确认只允许一次成功，其余按锁后状态拒绝。
6. 用真实角色与独立数据库连接覆盖历史读取、原教师失权、退班和归档读写差异、锁等待中撤权、错误绑定、模板和任务篡改、非空体保密、双请求、事件回滚和提交可见性。分别从真实零分及缺证据生成到确认，验证原评价、报告内容与版本保持不变。

### 3.3.13 日志练习教师初评与确认（R-059）

US-008、US-013、US-026、M-07，Q-02～04、A-11、C-04。仅隔离合成日志，学生按 §3.3.12 确认报告后，现任本班教师一次 POST `/evaluations/{evaluation_id}/teacher-review` 完成初评和最终成绩确认。沿用 §3.4、§3.5 TeacherReviewRequest 与 EvaluationView。复评、报告审批或归档、画像、其他场景和部署另行验收。无新采集、依赖或数据库权限。

**输入、权限与并发拒绝顺序**

1. 本期日志分支按下述 400、401、403、409、500 处理，通用路由保留的 404 与 422 不适用于本分支。按 §3.2 鉴权，教师以外的角色（含管理员）禁止初评。请求为 JSON 对象，manual_scores、comment_text、expected_version 必填，manual_scores 恰含 innovation、teamwork、literacy。expected_version 必须是正 JSON 整数。practical_score 可空，客户端无补分时发送 null，服务端按 §3.5 将省略视同 null。拒绝额外键、重复键与类型强转。分数和模板见下文。鉴权后可先拒绝请求结构错误，不借参数校验探测资源。
2. 只按原 evaluation_id 定位会话，不信任请求中的任何归属信息。READ COMMITTED 事务沿用 §3.3.11、§3.3.12 顺序，先锁会话 FOR UPDATE，再按班级、相关账号（user_id 升序）、学生成员、作业、场景加共享行锁，再锁原评价 FOR UPDATE、同会话报告 FOR SHARE。持有至事务结束。生成任务、历史事件及追加式修订只读核验，不逆序锁 worker 任务。最后经共享入口获取事件写锁。
3. 锁后新语句重验 JWT（含到期、凭据）、当前账号状态和角色、班级现任教师、有效学生账号与 active 成员、作业与会话班级和场景、原版本日志场景、评价及报告与会话和学生绑定。账号错误按 §3.3.3。未知评价、非本班、已换任、退班、非日志或归属错绑同为 403 `FORBIDDEN`。报告不存在时不提前拒绝，按第 5 项处理。历史读取权不能用于初评。
4. 授权后允许省略 Idempotency-Key，提供时须为唯一头值且逐字节等于 `initial-review:{evaluation_id}`，否则 400。有效请求按锁后实际版本比较 expected_version，不同先返回 409 `EVALUATION_VERSION_CONFLICT`。版本相同但已确认、已锁定、班级已归档或超过评定截止返回 409 `EVALUATION_LOCKED`。重复请求不返回缓存成功。两次合法并发初评以同一会话串行，第二次提交旧版本必为版本冲突。
5. 仅处理 completed 会话的 version 1 auto_draft 或 missing_evidence。无报告或唯一报告未 student_confirmed 返回 409 `REPORT_NOT_CONFIRMED`。与学生确认竞争时以锁后已提交状态判定。先验以上权限和状态，再按下文核验证据及补分组合。损坏、重复或不支持的数据不得当作缺分或可写草稿。
6. 截止时间优先用 assignments.grading_deadline。为空且有 due_at 时，按锁后计算语句读取当前生效的 grading.deadline_days（§5.13，整数 1–365），在 UTC 下将 due_at 加相应天数，每天 24 小时。两日期均空则无截止。以同一计算语句的数据库实时时刻判定，等于截止仍允许。需要的配置缺失、非法或计算溢出按固定 500 拒绝，不回退默认值。作业关闭、到期或场景下架不另行阻断评定。

**补分与计分规则（§5.9、§5.3）**

- 三维人工分及非空补分只接受有限 JSON 数字，按原始十进制值判断 0–100 且为 0.01 的整数倍。禁止字符串、布尔值、非有限数、先经浮点舍入再校验或静默截断。必须以同样的精度验证持久化快照与修订。
- auto_draft 保留原实战分，含 0.00 和部分缺项，任何非空 practical_score 均拒绝，含相同值。comment_text 仅允许“已核实，表现良好。”或“已核实，建议加强练习。”。
- missing_evidence 必须人工补 practical_score，即使实战权重为零也不例外。明确输入的零分有效。comment_text 仅允许“证据不足，已人工补评。”。原 evidence_refs 与缺项不变，禁止伪造证据或把未补分当作零。
- 评语逐字匹配，不裁剪、不改写、不接收自由文本。结构、头值、分数、补分组合或模板非法均返回 400 `VALIDATION_ERROR`，details 为 `{}`。响应错误、日志、事件不得包含评语、字段名、请求原文、头值或异常值。仅成功视图可返回核验后的模板。禁止将输入发送给模型。
- 以 §3.3.10 的原 weights_snapshot 为唯一四维权重，十进制精确计算 `practical × w.practical + innovation × w.innovation + teamwork × w.teamwork + literacy × w.literacy`，仅最终 weighted_total 用 ROUND_HALF_EVEN 保留两位。不得读取当前权重、重算实战分或二次扣减 process_penalty。teamwork 为教师已考虑建议扣分的最终分。举例，四权重均为 0.25 时，四维分 80.02、80、80、80 得 80.00，首项换为 80.06 得 80.02。
- 由 API 事务使用无外部依赖的确定性计分函数。不得由 API 导入或调用智能体，不重新投递任务。

**确认依据、原子变更与修订**

- 写前按 §3.3.10 校验原自动评价，须无既有修订。按 §3.3.12 验证唯一已确认的报告、成功任务、正文、章节与原始评价。核对该报告唯一的 report.student_confirmed 事件，按 §3.3.12 校验聚合、会话、学生 actor、teacher 可见性以及报告 ID 和整数版本 1。仅改报告状态不能替代本人确认。按 §2.6、§3.7 由 API 在服务端核验不可变事件，不把教师可见事件或内容返回学生。
- 用原 evaluation_id 和版本条件更新且恰好一行。将 version 置 2、status 置 confirmed，写四维分、weighted_total、模板 comment_text、evaluator_teacher_id 为当前教师，confirmed_at 取锁后判定截止时的数据库时间。保留原创建时间、关联、权重来源及快照、过程扣分和全部证据。不持久化中间 teacher_reviewed 状态，不修改学生已确认的报告、会话或任务。
- 同事务向 evaluation_revisions 追加唯一一行。revision_id 为 `rev_{ULID}`，evaluation_id 与 teacher_id 取本次评价和实际教师，revision_kind=initial_review、reason=NULL、created_at 与 confirmed_at 相同。只追加，不更新或删除。由评价行锁及锁后查询保证唯一，不依赖不存在的修订唯一索引。
- old_scores_json、new_scores_json 分别保存更新前后快照。两者都恰含 version（整数）、status、scores（§3.5 ScoreSet 四键）、weighted_total、comment_text、process_penalty、weights_snapshot（§3.5 WeightSet 四键）。数值用 JSON 数字，原空分、空总分用 null 保留，不省键。不得复制报告正文、原始提交或内部证据。
- 经 §5.4 共享入口依次写 evaluation.teacher_reviewed 和 evaluation.confirmed，二者均为 student 可见、aggregate_type=evaluation、aggregate_id=原评价 ID、session_id=原会话、actor_id=评定教师。严格按 §3.8 载荷，均含 evaluation_id、version=2、weighted_total，前者另含 revision_kind=initial_review。不得写 report.teacher_reviewed 或自动归档。
- 同事务核验成功视图后提交，返回 200 EvaluationView。确认提交后逐个通知，通知遗漏不重放业务。任何失败均无部分写入，状态、修订和事件一同回滚，不通知。未另定的完整性或写入错误统一按 §3.3.10 固定 500 `INTERNAL_ERROR`。

**历史回读与阶段验收**

- §3.3.10 两个评价 GET、§3.3.12 报告 GET 保持原历史范围、同一只读一致快照和先授权后验内容的顺序。按版本分支，v1 保留原投影，v2 只接受 confirmed，并按本节核对绑定、修订和报告。换任不改历史评定教师，原教师没有额外读取权，历史读取不重验当今评定截止或成员有效性。
- v2 必须恰有一条 initial_review，校验修订关联、教师、时间、类型、reason 和两份完整快照。旧快照按 §3.3.10 还原合法 v1 评价，新快照逐项匹配当前 v2。两者原权重与过程扣分相同。重验补分条件、模板、四维值及总分，原有实战分不可变化。保留原 evidence_refs 的 v1 投影及 degraded，缺项数组不因补分清空。只在 EvaluationView 显示确认后的成绩、教师、模板及确认时间，不透传修订。
- 同时核验原报告及本人确认依据。以旧快照的实战分（可为 null）、原缺项、会话结束时间按 §3.3.12 校验并返回原 student_confirmed 版本 1 报告，禁止用补分或教师评语重写正文。v2 缺报告、缺修订、重复、内容或身份核验失败均拒绝，归属错绑先按既有授权拒绝，其余按固定 500。生成和学生重复确认仍按原报告锁定规则拒绝。
- 先用独立数据库夹具验三路 v1/v2 读取、换任、错绑、修订和原报告篡改，再独立验十进制计分、精度边界、模板、必补与禁覆盖。然后用真实 API 数据库角色验事务、锁后撤权、截止边界、并发、事件失败回滚及跨连接可见性。全部通过后才接 HTTP 写入口，联验真实报告生成、学生确认、教师初评、原报告与两路最终成绩回读。预置行不得计作端到端通过。

### 3.3.14 会话详情（US-009、R-068）

`GET /sessions/{session_id}` 只读日志练习和历史 Web 会话，适用于全部会话状态。仅本详情接口采用以下分期投影，不影响列表、创建重放或评价读取。

1. 每次先按 §3.2 鉴权。在读取详情的同一语句快照中复核当前有效账号、角色、首次改密限制和会话归属。沿用 §3.3.7 历史范围，按 `sessions.class_id` 判断任教关系。学生仅读本人，教师仅读当前任教班，含退班和归档历史。换任后原教师立即撤权，新任可读历史。
2. 学生和教师还须确认会话关联作业的班级及场景 ID 分别与会话一致。未知会话、越权、关联缺失或任一错配均返回相同的 403 `FORBIDDEN`，不得泄露存在性。管理员可读全量，已知记录仅按原会话投影，未知会话返回 404 `NOT_FOUND`。
3. 成功返回 200 `SessionDetailView`，顶层仅含 `session` 与 `sandbox`。按 §3.4、§3.5 显式投影 `SessionView`，所有角色均保留 `sandbox: null` 和 `session.score_summary: null`，即使库中有值也不读取或透传任意摘要对象。禁止选取会话的 flag_digest、client_request_digest 或整行。除鉴权与限权所需关联外，不查场景正文、任务、沙箱、票据、评价或报告，不调用运行器。
4. 验收覆盖两类场景、换任前后、退班、归档和管理员全量。负测覆盖无效令牌、账号禁用、强制改密、角色变更、未知 ID、跨用户、跨班及两种作业错配。放入非空敏感摘要和既有沙箱记录，核对查询列与关联范围、响应键集及两个显式空值。成功和拒绝均不得写入、发事件、刷新心跳、续租、领取任务或改变配额。

### 3.3.15 班级日志评价列表（US-013、M-07、R-056、R-068）

GET `/classes/{class_id}/evaluations` 首期仅隔离合成日志，200 返回 §3.4、§3.5 的 `Page<EvaluationView>`。沿用 §3.3.10、§3.3.13 历史读取权限与严格投影，不赋予初评、复评或报告操作权。

1. 每页在鉴权首次查库前建立同一 REPEATABLE READ READ ONLY 事务，按 §3.2 复核当前身份与角色。班级授权、筛选、分页及内容核验共用该页快照。现任教师可读本班含归档及退班历史，换任后原教师立即失权。学生一律拒绝，教师对未知班与非本班同为 403 FORBIDDEN。管理员可查任意已知班，未知班返回 404 NOT_FOUND。
2. 分页前在数据库限定会话所属班为路径班级、会话 completed、原场景为 log_analysis。按 §3.3.10 核对作业与会话的班级和场景、会话原场景 ID 与版本、评价与会话的 session_id 和 student_id。关联缺失或错绑均排除，不得按评定教师或评价学生单独授权。所有角色适用同一候选范围。
3. 在范围内按 §3.3.1 可选条件取交集。首期仅列 auto_draft、missing_evidence、confirmed，teacher_reviewed 与 archived 是合法筛选值，本期无对应项。student_id 仅精确过滤，不查全局学生是否存在。from、to 按 §3.3.7 带时区 ISO 8601 比较 evaluations.created_at，两端均含，缺省端不限。已授权无结果返回 items 为空数组、next_cursor 为 null。
4. 按评价 created_at、evaluation_id 双降序，严格从游标位置之后取。limit 默认 20，范围 1–100。仅有后续项才返回本页末项游标，否则为 null。沿用 §3.3.7 不透明编码，UTF-8 文本为冒号、带时区 ISO 时间、单个竖线及非空评价 ID，整体用 URL 安全 Base64 编码。游标只指定排序边界，不据此查原行或放宽权限。每页重新限权，不承诺跨页快照。
5. 鉴权后可先拒绝格式错误，不借参数探测资源。student_id 传空或全空白、含 NUL、无效状态或时间、from 晚于 to、非法 limit 或游标（含解码失败、结构错误、NUL、非法时间）均为 400 VALIDATION_ERROR。
6. 只对实际入页项按详情规则核验，探测后续页的额外行不投影。v1 仅草稿和缺证，按 §3.3.10 保留原权重、真实零分、空分和缺项。v2 仅 confirmed，按 §3.3.13 历史回读核验唯一修订、前后快照、原报告及本人确认依据。已授权页内任何版本、状态组合或内容损坏均按 §3.3.10 固定 500 INTERNAL_ERROR 整页拒绝，不跳过、不返回部分数据。禁止输出报告正文、修订、原始证据或异常值。
7. 验收含换任翻页、归档与退班、未知班、学生与跨班拒绝、错绑、非日志、时间边界、同刻分页、伪造游标、空页及损坏行在页内外的差异。读路径不得写入、触发任务、事件或通知。离线核对不代替真实数据库角色与快照验收。

### 3.3.16 已确认日志报告列表（US-014、M-08、R-058、R-068）

GET `/reports` 首期仅交付隔离合成日志中经学生本人确认的历史子集，200 返回 §3.4、§3.5 的 `Page<ReportView>`。已初评的原报告仍可列出。列表不判定待评资格，不授予任何写权限。未确认草稿仍仅按 §3.3.12 详情路径读取。后续阶段另行验收。

1. 每页按 §3.3.15 在鉴权首次查库前建立同一只读一致快照。学生一律 403 FORBIDDEN。无参时教师查当前任教的全部班级，含归档及退班历史，换任后原教师立即失权。管理员查本期全量，所传条件只作过滤。
2. 教师显式提供 class_id、session_id 时先分别核实当前任教班和 §3.3.12 日志会话历史范围，不依赖是否已有报告。未知、越权或指定会话非日志、作业与会话班级或场景及原版本关联不符统一 403 FORBIDDEN。两项各自有权后才取交集，不同授权班级无交集返回空页。student_id 仅精确过滤，不查全局学生是否存在。
3. 分页前在数据库限定授权班级、completed 会话、原版本 log_analysis 场景、student_confirmed 报告。按 §3.3.12 核对作业、班级和场景关联，评价及报告的 session_id、student_id 与会话一致，报告的 evaluation_id 指向该评价。关联缺失或错绑候选一律排除，不以请求人、评定教师或报告字段单独授权。
4. §3.3.1 条件均可选且取交集。status 接受 ReportStatus 四值，draft、teacher_reviewed、archived 本期合法但无匹配。按 reports.created_at 比较带时区 from、to，两端均含，缺省端不限。沿用 §3.3.15 双降序与游标规则，键改为报告 created_at、report_id，限 1–100 条，默认 20。无结果返回 200 空页，只有后续项才给末项游标。游标不授予访问权。三个 ID 参数传空、全空白或含 NUL、非法状态、时间、倒置区间、非法分页参数按 §3.3.15 返回 400 VALIDATION_ERROR。
5. 仅对实际入页项按会话核对全部报告版本，禁止只在过滤结果中判唯一。须恰有一行且为该报告的已确认版本 1。按 §3.3.12 复验原生成任务、模板、章节及完整投影。无论评价 v1 或 v2，均按 §3.3.13 核对唯一 report.student_confirmed 事件的原聚合、会话、本人、可见性及精确载荷，状态不能代替本人确认。
6. 评价 v1 按 §3.3.10 核验草稿或缺证，v2 按 §3.3.13 核验 confirmed 及唯一原修订与前后快照，用原始成绩和缺项核对冻结报告。已授权页内任一项核验失败按 §3.3.10 固定 500 INTERNAL_ERROR 整页拒绝，不跳过或返回部分数据。后续页探测行不投影，不输出任务、原始证据、修订、事件或异常值。
7. 验收覆盖跨班交集、换任续页、退班归档、错绑、四态筛选、同刻分页、确认事件缺失或冒认、版本重复、任务和修订损坏、页外损坏隔离。不得写入、派发、通知或重新生成。离线测试不替代真实角色与数据库快照验收。

### 3.3.17 管理员沙箱台账只读列表（US-021、Q-06、R-068、R-105）

`GET /admin/sandboxes` 仅列 0005 的 sandbox_sessions 已存记录。200 返回 §3.4、§3.5 的 `Page<SandboxView>`。行可复用，禁止据此推定当前代次、真实可用性、已回收或已退占。本节投影仅适用于本列表。

1. 每页先按 §3.2、§3.3.3 鉴权。无效或过期凭据 401，禁用或须首次改密按原码 403，非管理员 403 FORBIDDEN。按 §3.3.14 在单条列表查询的同一语句快照中复核当前用户仍为 active 管理员且无需改密，复核失败 403 FORBIDDEN，不披露记录是否存在。授权成功后才筛选、排序和分页，空页也须复核。
2. 四项均可选，省略时不限。state 精确匹配 §3.4 七态，kind 精确匹配 sandbox_kind。student_id、session_id 原样精确匹配，不探测关联对象。非法枚举、空或全空白或含 NUL 的 ID、无效分页参数均按 §3.2 返回 400 VALIDATION_ERROR。
3. 按 created_at、sandbox_id 双降序。沿用 §3.3.15 的不透明游标编码，以本页末项的带时区时间和非空沙箱 ID 为边界，严格从其后读取。游标只定位，不授权或回查原行。limit 默认 20，范围 1–100。仅有后续项才返回 next_cursor，否则为 null。无匹配返回 200 空页，不承诺跨页快照。
4. 台账只取 sandbox_id、session_id、sandbox_kind、student_id、scenario_id、state、image_ref、network_name、lease_expires_at、last_heartbeat_at、started_at、destroyed_at、created_at。四个标识按 §0.1、§3.10.2 分别校验 sbn、ses、usr、scn 前缀与标准 ULID。时间按 §0.1 和表 9 的可空性返回。range 网络名必须逐字等于 `range_internal_{sandbox_id}`，code_exec 必须为 `none`。
5. image_ref 仅展示规范摘要。原值须完整匹配 `(?:[A-Za-z0-9][A-Za-z0-9._:/-]*@)?(sha256:[0-9a-f]{64})`，仅返回捕获组，不回显仓库或标签。此限制只用于本期安全展示，不改变 §3.10.17 的批准与核验规则。
6. endpoint、container_id、error_code 均显式返回 null。events_emitted 固定为空数组，仅表示本次读取未发事件，不代表无历史。不得读取端点、容器标识、错误原值、标签、事件或整行，不拼接跨代信息。
7. 仅核验实际入页的投影，探测后续页的额外行不投影。页内任一字段损坏或读取异常按 §3.3.10 固定 500 INTERNAL_ERROR 整页拒绝，不跳行、不返回部分结果，不泄露输入、原值或异常细节。
8. 离线验收覆盖撤权、组合筛选、同刻翻页、空页、无效游标、两类沙箱、页内外污染、最小列及脱敏。成功和拒绝均无业务写入、事件、通知、任务、运行器调用、续租或配额变化。不新增采集。真实库角色、独立来源、管理员操作审计及脱敏仍须另验，未通过不得上线。

### 3.3.18 单条沙箱台账只读详情（US-019、US-020、R-068、R-106）

`GET /sandboxes/{sandbox_id}` 按路径 ID 精确读取 0005 的单条 sandbox_sessions 记录，覆盖 range、code_exec 及 §3.4 七态。200 返回既有 `SandboxView`。行可复用，不能推定当前代次、实际可达、已清理或已退占。本节不改变管理员列表、会话详情或会话级沙箱接口。

1. 先按 §3.2 鉴权。凭据无效或过期 401，禁用、须首次改密按原码 403。按 §3.3.14 在读取详情的同一语句快照中复核账号仍 active、角色与鉴权时一致且无需改密，失败一律 403 FORBIDDEN，未知 ID 也须复核。
2. 师生须按 session_id 关联会话，台账 student_id、scenario_id 与会话分别相同。按会话 assignment_id 核作业的班级及场景 ID 与会话一致。学生仅本人，教师仅 sessions.class_id 对应班级的现任教师。保留退班及归档历史，换任后原教师立即失权，新任可读历史。不得仅凭台账学生标识或作业创建人授权。
3. 师生对未知、无权、关联缺失及错绑均返回相同的 403 FORBIDDEN，不泄露存在性。管理员可读全部已存台账，未知返回 404 SANDBOX_NOT_FOUND。路径含 NUL 按无匹配处理。按 §4.6 区分内部台账错误和 HTTP 404，已有失败记录仍可读，本接口不返回 410。
4. 仅对有权记录按 §3.3.17 第 4 项的最小列、四标识、时间和枚举规则投影，师生另排除 image_ref 列。range 网络名须逐字等于 `range_internal_{sandbox_id}`，code_exec 须为 `none`。仅展示约定名，不推知网络存在。
5. 师生查询不得读取或校验镜像原值，image_ref 固定返回字符串 `[REDACTED]`，仅表示遮蔽，不能用于引用镜像。管理员按 §3.3.17 第 5 项仅返回规范摘要。所有角色的 endpoint、container_id、error_code 显式为 null，events_emitted 固定为空数组，仅表示此次读取未发事件。
6. 禁止读取端点、容器标识、错误原值、标签、事件、任务、票据、场景正文或整行。授权后所需投影损坏或读取异常按 §3.3.10 固定 500 INTERNAL_ERROR，不补值或暴露输入、原值及异常细节。
7. 离线验收覆盖三角色、权限变化、换任与跨班、退班归档、错绑、双类型七态、污染隔离及查询列。成功和拒绝均无写入、事件、通知、任务、续租、配额变化或运行器调用。不新增采集。真实库权限、管理员操作审计及脱敏须另验，不开放实际接入。

### 3.3.19 历史事件查询（v1.67，R-117，US-009、US-012、US-017、C-11）

1. `GET /events` 每页在首次鉴权查库前建立 §3.3.15 的 REPEATABLE READ READ ONLY 事务。按 §0.1、§3.2 复核凭据、账号、首次改密限制和数据库角色，授权、筛选、分页与投影共用本页快照，空页及续页同样复核。无写入、通知或业务重放。
2. 按 §3.3.7、§3.7 以 events.session_id 关联现存会话。学生仅本人，教师仅 sessions.class_id 对应班级的现任教师，含退班及归档历史，换任即撤销原教师权限，新任可查历史。管理员可查全部会话。显式 session_id 仅查该会话，三角色对未知或无权会话均返回 403 FORBIDDEN。省略时合并当前有权的会话。
3. 仅管理员省略 session_id 时另纳入 §3.8.2–6 固定信封的六类空会话审计。分页前限定 session_id IS NULL、visibility=admin、actor_id 非空及事件与聚合类型配对。class.admin_mutation 对应 class，user.admin_mutation 对应 user，weight.admin_mutation 对应 weight_config，system.config_revision 和 system.config_updated 对应 system_config，assignment.mutation 对应 assignment。其他空会话行不可见。
4. SQL 分页前按行的实际 visibility 限权。学生仅 student，教师仅 student、teacher，管理员可见范围内全部等级。不得以默认等级、消费用途或 actor_id 授权。§3.3.1 各条件可选并取交集，session_id 原样精确匹配，event_type、visibility 分别精确匹配 §3.8 EventType、§3.4 EventView 的枚举值。
5. 按 seq 升序，严格大于 after_seq（默认 0）及所传 cursor 的序号，允许空洞。after_seq 为 1–19 位 ASCII 数字，范围 0..9223372036854775807。limit 默认 20，范围 1–100。仅有后续匹配项才返回本页末项的 next_cursor，否则为 null。授权后无匹配项返回 200 空页。
6. 不透明游标为 ASCII 冒号与末项 seq 十进制数拼接后的 URL 安全 Base64，保留标准填充。序号范围 1..9223372036854775807，无前导零，重编码须逐字相同。游标只定位，不回查原行或授权。空、全空白或含 NUL 的会话标识、非法枚举、非法序号或分页参数均返回 400 VALIDATION_ERROR。
7. 200 仅返回 §3.4 的 `Page<EventView>`。仅核验入页项，不投影探测下一页的额外行。按 §3.7 忽略且不透出未知附加字段，已登记字段严格沿用 §2.5、§3.8 写入校验，含固定可见性、敏感信息限制和 §3.8.5 配置旧值白名单。核对信封与载荷中对应的会话、聚合及操作者标识。未知事件类型、错绑、投影校验失败或读取异常均按 §3.3.10 固定 500 INTERNAL_ERROR 整页拒绝，不跳行、不回显输入、原值或异常细节。
8. `sandbox.orphaned` 的 `last_error` 先按第 7 项校验，未通过则整页拒绝，通过后仅在历史查询投影中统一返回固定文本 `Sandbox cleanup failed`，不得回显原值或改写已存事件（§5.8.1）。
9. `sandbox.ready.endpoint` 先按第 7 项校验，历史投影固定返回 null。`sim.stepped.alignment` 仅返回 §3.4 Alignment 的五个学生可见字段，三项步数均为非负整数，coverage_ratio 为 0–1 的有限数，verdict 限 on_path、partial、off_path。忽略未知附加字段，缺项或非法按第 7 项整页拒绝。
10. `report.student_confirmed` 按 §3.3.12 核验固定信封及载荷，visibility 必须为 teacher，version 必须为整数 1，校验失败按第 7 项整页拒绝。以上规则仅适用于历史读取，不改写已存事件。

### 3.4 核心 TypeScript 契约（前端唯一来源，含 A-09 补齐）

```ts
export type Role = 'student' | 'teacher' | 'admin';
export type UserStatus = 'active' | 'disabled';
export type SessionStatus = 'provisioning' | 'active' | 'completing' | 'completed' | 'aborted' | 'failed';
export type SessionEndReason = 'student_end' | 'give_up' | 'heartbeat_timeout' | 'ttl_expired' | 'sandbox_failed' | 'admin_reap';
export type SandboxState = 'provisioning' | 'ready' | 'running' | 'stopping' | 'destroyed' | 'failed' | 'orphaned';
export type TaskStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
export type ArtifactStatus = 'draft' | 'checked' | 'rejected' | 'executed' | 'exec_failed';
export type EvaluationStatus = 'auto_draft' | 'missing_evidence' | 'teacher_reviewed' | 'confirmed' | 'archived';
export type ReportStatus = 'draft' | 'student_confirmed' | 'teacher_reviewed' | 'archived';
export type PolicyStage = 'pre' | 'post';
export type PolicyDecision = 'block' | 'mask' | 'allow';
export type ReplyKind = 'answer' | 'guiding_question' | 'hint' | 'refusal' | 'degraded_template';
export type RevisionKind = 'initial_review' | 'score_adjustment' | 're_review';
export interface Page<T> { items: T[]; next_cursor: string | null; }
export interface ApiErrorBody { code: string; message: string; details: Record<string, unknown>; request_id: string; }
export interface ApiError { error: ApiErrorBody; }

export interface UserView { user_id: string; username: string; student_no: string | null; display_name: string; role: Role; email: string | null; status: UserStatus; auth_provider: 'local' | 'oidc'; must_change_password: boolean; created_at: string; last_login_at: string | null; }
/** 登录用户名应为纯数字字符串 1–15 位（^[0-9]{1,15}$）；格式不符按账号不存在处理并统一 401（§5.19）。 */
export interface LoginRequest { username: string; password: string; }
export interface LoginResponse { access_token: string; token_type: 'bearer'; expires_in: number; must_change_password: boolean; user: UserView; }
export interface ChangePasswordRequest { current_password: string; new_password: string; }
export interface PasswordChangeResponse { changed: boolean; must_change_password: boolean; }

export interface ClassView { class_id: string; name: string; teacher_id: string; term: string | null; status: 'active' | 'archived'; created_at: string; updated_at: string | null; }
/** name 为 1–128 个 Unicode 码点，原样保留空格。省略 term 与显式传 null 等价，非 null 值至多 32 个 Unicode 码点。 */
export interface ClassCreateRequest { name: string; term?: string | null; }
/** 省略字段保留原值，name 的规则同建班。term 为 null 时清空，非 null 值至多 32 个 Unicode 码点。 */
export interface ClassPatchRequest { name?: string; term?: string | null; status?: 'active' | 'archived'; }
export interface ClassMemberView { class_id: string; student_id: string; student_no: string | null; display_name: string; status: 'active' | 'removed'; joined_at: string; removed_at: string | null; }
export interface MemberAddRequest { student_ids: string[]; }
export interface MemberImportRowResult { row_no: number; student_no: string; username: string | null; status: 'created' | 'added' | 'skipped' | 'failed'; code: string | null; message: string | null; initial_password: string | null; }
export interface MemberImportResponse { total_rows: number; created: number; added: number; skipped: number; failed: number; rows: MemberImportRowResult[]; }
export interface AssignmentView { assignment_id: string; class_id: string; scenario_id: string; assigned_by: string; title: string | null; start_at: string | null; due_at: string | null; grading_deadline: string | null; max_attempts: number; weight_config_id: string | null; status: 'draft' | 'active' | 'closed'; created_at: string; }
export interface AssignmentCreateRequest { scenario_id: string; title?: string | null; start_at?: string | null; due_at?: string | null; grading_deadline?: string | null; max_attempts?: number; }
export interface AssignmentPatchRequest { title?: string | null; start_at?: string | null; due_at?: string | null; grading_deadline?: string | null; max_attempts?: number; status?: 'draft' | 'active' | 'closed'; }
export interface ScenarioView { scenario_id: string; code: string; name: string; kind: 'web_attack' | 'log_analysis'; version: number; status: 'draft' | 'published' | 'retired'; public_spec: Record<string, unknown>; target_skills: string[] | null; image_ref: string | null; created_at: string; updated_at: string | null; }
export interface ScenarioCreateRequest { code: string; name: string; kind: 'web_attack' | 'log_analysis'; version: number; spec_json: Record<string, unknown>; image_ref: string | null; target_skills: string[] | null; }
export interface ScenarioStatusPatch { status: 'draft' | 'published' | 'retired'; }

export interface StartSessionRequest { assignment_id: string; client_request_id: string; }
export interface StartSessionResponse { session: SessionView; sandbox: SandboxView | null; task: AgentTaskView | null; stream_url: string; }
export interface SessionView { session_id: string; student_id: string; class_id: string; assignment_id: string; scenario_id: string; scenario_version: number; attempt_no: number; status: SessionStatus; end_reason: SessionEndReason | null; started_at: string | null; ended_at: string | null; last_heartbeat_at: string | null; score_summary: Record<string, unknown> | null; created_at: string; }
export interface SessionDetailView { session: SessionView; sandbox: SandboxView | null; }
export interface EndSessionRequest { reason: 'student_end' | 'give_up'; }
export interface FlagSubmitRequest { flag_text: string; }
export interface FlagSubmitResponse { captured: boolean; flag_id: string | null; captured_at: string | null; message: string; }
export interface SandboxEndpoint { scheme: 'ws' | 'http'; host: string; port: number; path: string; }
export interface SandboxView { sandbox_id: string; session_id: string; sandbox_kind: 'range' | 'code_exec'; student_id: string; scenario_id: string; state: SandboxState; container_id: string | null; image_ref: string; network_name: string; endpoint: SandboxEndpoint | null; lease_expires_at: string | null; last_heartbeat_at: string | null; started_at: string | null; destroyed_at: string | null; error_code: string | null; events_emitted: string[]; created_at: string; }
export interface SandboxProvisionRequest { client_request_id: string; }
export interface SandboxProvisionResponse { sandbox: SandboxView; task: AgentTaskView; }
export interface HeartbeatResponse { sandbox_id: string; state: SandboxState; lease_expires_at: string; server_time: string; }
export interface TerminalTicket { sandbox_id: string; ticket: string; expires_in: number; ws_path: string; }
export interface RangeSessionResponse { sandbox_id: string; range_path: string; expires_at: string; cookie_name: string; }
export interface RetryEvaluationRequest { client_request_id: string; }
export interface EvaluationRetryResponse { evaluation_id: string; task: AgentTaskView; }

export interface LogEntry { ts: string; source_ip: string; method: string; path: string; status: number; ua: string; bytes: number; }
export interface LogDatasetView { dataset_id: string; randomization_seed: string; variant: string; fields: string[]; entries: LogEntry[]; next_cursor: string | null; }
export interface SuspiciousSource { source_ip: string; reason: string; }
export interface TimelineEntry { occurred_at: string; source_ip: string; event_type: string; description: string; }
export interface RemediationItem { action_code: string; target: string; description: string; }
export interface LogAnalysisSubmissionRequest { client_seq: number; suspicious_sources: SuspiciousSource[]; timeline: TimelineEntry[]; remediation: RemediationItem[]; notes?: string | null; }
export interface LogAnalysisSubmissionView { submission_id: string; session_id: string; sim_run_id: string; dataset_id: string; randomization_seed: string; version: number; suspicious_sources: SuspiciousSource[]; timeline: TimelineEntry[]; remediation: RemediationItem[]; notes: string | null; submitted_at: string; }

export interface MessageView { message_id: string; session_id: string; role: 'student' | 'tutor' | 'system'; kind: 'normal' | 'hint' | 'refusal' | 'degraded'; content: string; hint_level: number | null; policy_event_id: string | null; created_at: string; }
export interface TutorMessageRequest { message_text: string; client_seq: number; }
export interface TutorHintRequest { requested_level: 1 | 2 | 3; client_seq: number; }
export interface TutorReply { message_id: string; reply_text: string; reply_kind: ReplyKind; hint_level_granted: number | null; cooldown_seconds: number; policy_event_id: string | null; llm_used: boolean; degraded: boolean; created_at: string; }

export interface SimRunCreateRequest { client_request_id: string; }
export interface SimRunView { sim_run_id: string; session_id: string; scenario_id: string; status: 'running' | 'won' | 'lost' | 'timeout' | 'submitted'; started_at: string; ended_at: string | null; }
export interface SimActionRequest { action_id: string; client_seq: number; }
export interface SimStepView { step_id: string; sim_run_id: string; step_no: number; actor: 'student' | 'npc'; action_id: string; result_json: Record<string, unknown> | null; score_delta: number | null; created_at: string; }
export interface Alignment { matched_steps: number; deviated_steps: number; detour_steps: number; coverage_ratio: number; verdict: 'on_path' | 'partial' | 'off_path'; }
export interface SimActionResponse { step: SimStepView; alignment: Alignment; counterfactual: CounterfactualResult | null; narration_text: string; visible_to_student: boolean; degraded: boolean; }
export interface CounterfactualRequest { counterfactual_action_id: string; }
export interface CounterfactualResult { if_action_id: string; outcome: 'success' | 'detected' | 'blocked'; score_delta: number; }
export interface CounterfactualResponse { counterfactual: CounterfactualResult; narration_text: string; visible_to_student: boolean; degraded: boolean; }

export interface ExecutionSpec { requested?: boolean; stdin: string | null; timeout_seconds?: number; }
export interface CodeArtifactCreateRequest { purpose: 'log_parse' | 'detection_rule' | 'hardening_config' | 'sim_helper' | 'analysis_script'; instruction: string; language: 'python' | 'bash' | 'yaml'; parent_artifact_id: string | null; execution: ExecutionSpec; }
export interface StaticFinding { rule_id: string; severity: 'low' | 'medium' | 'high'; line: number; }
export interface StaticCheck { passed: boolean; findings: StaticFinding[]; }
export interface ExecutionResult { exit_code: number | null; stdout: string; stderr: string; duration_ms: number; killed_reason: 'timeout' | 'memory_limit' | 'output_limit' | 'policy' | null; }
export interface CodeArtifactView { artifact_id: string; session_id: string; artifact_status: ArtifactStatus; code_text: string; static_check: StaticCheck; execution_result: ExecutionResult | null; error_code: string | null; degraded: boolean; created_at: string; }
export interface CodeArtifactTaskResponse { artifact_id: string; task: AgentTaskView; }

export interface ScoreSet { practical: number | null; innovation: number | null; teamwork: number | null; literacy: number | null; }
export interface WeightSet { practical: number; innovation: number; teamwork: number; literacy: number; }
export interface EvaluationView { evaluation_id: string; session_id: string; student_id: string; evaluator_teacher_id: string | null; scores: ScoreSet; process_penalty: number; weighted_total: number | null; weights_snapshot: WeightSet; comment_text: string; evidence_refs: string[]; missing_evidence: string[]; status: EvaluationStatus; version: number; created_at: string; confirmed_at: string | null; degraded: boolean; }
export interface ManualScores { innovation: number; teamwork: number; literacy: number; }
export interface TeacherReviewRequest { manual_scores: ManualScores; practical_score: number | null; comment_text: string; expected_version: number; }
export interface ReReviewRequest { manual_scores: ManualScores; practical_score: number | null; comment_text: string; reason: string; expected_version: number; }

export interface ReportSection { heading: string; source_refs: string[]; }
export interface ReportView { report_id: string; session_id: string; evaluation_id: string; student_id: string; version: number; report_status: ReportStatus; markdown_text: string; sections: ReportSection[]; student_notes: string | null; teacher_comment: string | null; missing_evidence: string[]; degraded: boolean; archived_at: string | null; created_at: string; }
export interface ReportGenerateRequest { student_notes: string | null; }
export interface ReportTaskResponse { report_id: string; task: AgentTaskView; }
export interface ReportPatchRequest { student_notes: string; }
export interface ReportReviewRequest { decision: 'approve' | 'return'; teacher_comment: string; }

export interface ProfileDigest { level: 'novice' | 'beginner' | 'intermediate' | 'advanced' | 'expert'; strong_skills: string[]; weak_skills: string[]; }
export interface MasteryUpdate { skill_id: string; elo_before: number; elo_after: number; delta: number; hint_assisted: boolean; }
export interface Recommendation { scenario_id: string; reason_code: 'stretch_zone' | 'weak_skill' | 'review'; score: number; }
export interface ProfileView { student_id: string; profile_digest: ProfileDigest; mastery_updates: MasteryUpdate[]; recommendations: Recommendation[]; summary_text: string; degraded: boolean; updated_at: string; }

export interface AgentTaskView { task_id: string; status: TaskStatus; attempts: number; result: Record<string, unknown> | null; error_code: string | null; started_at: string | null; finished_at: string | null; }
export interface WeightConfigView { weight_config_id: string; scope: 'global' | 'class'; class_id: string | null; config_json: WeightSet; version: number; is_active: boolean; effective_from: string | null; created_at: string; }
export interface WeightConfigUpsert { config_json: WeightSet; effective_from: string | null; }
export interface QuotaConfig { max_range_per_student: number; max_code_exec_per_student: number; max_host_sandboxes: number; max_active_sessions_per_student: number; cpu_cores: number; memory_mb: number; pids_limit: number; lease_ttl_seconds: number; lease_max_seconds: number; start_timeout_seconds: number; heartbeat_grace_seconds: number; }
export interface SystemConfigEntryView { config_key: string; config_json: unknown; effect_scope: 'snapshot' | 'immediate' | 'next_renew'; updated_by: string | null; updated_at: string; }
export interface SystemConfigRestoreRequest { version: number; }
export interface SystemConfigUpdateRequest { config_json: unknown; }
export interface PolicyEventView { policy_event_id: string; session_id: string | null; student_id: string; stage: PolicyStage; rule_id: string; decision: PolicyDecision; input_digest: string; detail_json: Record<string, unknown>; created_at: string; }
export interface MasteryCell { student_id: string; skill_id: string; elo: number; level: string; }
export interface MasteryHeatmapView { class_id: string; cells: MasteryCell[]; }
export interface ClassDashboardView { class_id: string; student_count: number; active_sessions: number; provisioning_sessions: number; completed_sessions: number; sandbox_ready: number; sandbox_running: number; average_score: number | null; mastery_heatmap: MasteryCell[]; policy_block_count: number; updated_at: string; }
/** 创建用户的 username 必须为纯数字字符串 1–15 位（^[0-9]{1,15}$），按字符串处理并保留前导零（§5.19）。 */
export interface UserCreateRequest { username: string; display_name: string; role: Role; student_no?: string | null; email?: string | null; initial_password?: string | null; }
export interface UserCreatedResponse { user: UserView; initial_password: string | null; }
export interface UserPatchRequest { display_name?: string; email?: string | null; role?: Role; status?: UserStatus; student_no?: string | null; }
export interface EventView { event_id: string; seq: number; event_type: string; aggregate_type: string; aggregate_id: string; session_id: string | null; actor_id: string | null; visibility: 'student' | 'teacher' | 'admin'; payload_json: Record<string, unknown>; created_at: string; }
```

### 3.5 核心 Pydantic 模型（与 TS 同名同字段；文档内定义，不生成 .py）

```python
from __future__ import annotations
from datetime import datetime
from typing import Any, Literal, TypeVar, Generic, Annotated, Union
from pydantic import BaseModel, ConfigDict, Field

class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

# 登录用户名不做请求层长度/pattern 校验：格式不符（字母/空/超 15 位）按账号不存在处理，统一 401（§5.19）。
class LoginRequest(ContractModel): username: str; password: str = Field(min_length=1, max_length=128)
class ChangePasswordRequest(ContractModel): current_password: str = Field(min_length=1, max_length=128); new_password: str = Field(min_length=8, max_length=128)
class PasswordChangeResponse(ContractModel): changed: bool; must_change_password: bool
class ClassCreateRequest(ContractModel): name: str = Field(min_length=1, max_length=128); term: str | None = Field(default=None, max_length=32)
# PATCH 仅应用 model_fields_set 中的字段。name/status 的缺省占位不进入输入或持久化值。
class ClassPatchRequest(ContractModel):
    name: str = Field(default_factory=lambda: None, min_length=1, max_length=128)
    term: str | None = Field(default=None, max_length=32)
    status: Literal["active","archived"] = Field(default_factory=lambda: None)
class MemberAddRequest(ContractModel): student_ids: list[str] = Field(min_length=1)
class MemberImportRowResult(ContractModel): row_no: int; student_no: str; username: str | None; status: Literal["created","added","skipped","failed"]; code: str | None; message: str | None; initial_password: str | None
class MemberImportResponse(ContractModel): total_rows: int; created: int; added: int; skipped: int; failed: int; rows: list[MemberImportRowResult]
class AssignmentCreateRequest(ContractModel): scenario_id: str; title: str | None = Field(default=None, max_length=128); start_at: datetime | None = None; due_at: datetime | None = None; grading_deadline: datetime | None = None; max_attempts: int = Field(default=3, ge=1, le=3)
class AssignmentPatchRequest(ContractModel):
    title: str | None = Field(default=None, max_length=128)
    start_at: datetime | None = None
    due_at: datetime | None = None
    grading_deadline: datetime | None = None
    max_attempts: int = Field(default_factory=lambda: None, ge=1, le=3)
    status: Literal["draft","active","closed"] = Field(default_factory=lambda: None)
class ScenarioCreateRequest(ContractModel): code: str; name: str; kind: Literal["web_attack","log_analysis"]; version: int = Field(ge=1); spec_json: dict[str, Any]; image_ref: str | None; target_skills: list[str] | None
class ScenarioStatusPatch(ContractModel): status: Literal["draft","published","retired"]
class StartSessionRequest(ContractModel): assignment_id: str; client_request_id: str = Field(min_length=8, max_length=64)
class EndSessionRequest(ContractModel): reason: Literal["student_end","give_up"]
class FlagSubmitRequest(ContractModel): flag_text: str = Field(min_length=1, max_length=256)
class SandboxProvisionRequest(ContractModel): client_request_id: str = Field(min_length=8, max_length=64)
class RetryEvaluationRequest(ContractModel): client_request_id: str = Field(min_length=8, max_length=64)
class TutorMessageRequest(ContractModel): message_text: str = Field(min_length=1, max_length=2000); client_seq: int = Field(ge=1)
class TutorHintRequest(ContractModel): requested_level: Literal[1,2,3]; client_seq: int = Field(ge=1)
class SimRunCreateRequest(ContractModel): client_request_id: str = Field(min_length=8, max_length=64)
class SimActionRequest(ContractModel): action_id: str; client_seq: int = Field(ge=1)
class CounterfactualRequest(ContractModel): counterfactual_action_id: str
class ExecutionSpec(ContractModel): requested: bool = False; stdin: str | None = Field(default=None, max_length=65536); timeout_seconds: int = Field(default=10, ge=1, le=30)
class CodeArtifactCreateRequest(ContractModel): purpose: Literal["log_parse","detection_rule","hardening_config","sim_helper","analysis_script"]; instruction: str = Field(min_length=1, max_length=4000); language: Literal["python","bash","yaml"]; parent_artifact_id: str | None = None; execution: ExecutionSpec
class ManualScores(ContractModel):
    innovation: float = Field(ge=0, le=100)
    teamwork: float = Field(ge=0, le=100)
    literacy: float = Field(ge=0, le=100)

class TeacherReviewRequest(ContractModel): manual_scores: ManualScores; practical_score: float | None = Field(default=None, ge=0, le=100); comment_text: str = Field(min_length=1, max_length=2000); expected_version: int = Field(ge=1)
class ReReviewRequest(TeacherReviewRequest): reason: str = Field(min_length=1, max_length=500)
class ReportGenerateRequest(ContractModel): student_notes: str | None = Field(default=None, max_length=10000)
class ReportPatchRequest(ContractModel): student_notes: str = Field(max_length=10000)
class ReportReviewRequest(ContractModel): decision: Literal["approve","return"]; teacher_comment: str = Field(min_length=1, max_length=2000)
class WeightSet(ContractModel): practical: float = Field(ge=0, le=1); innovation: float = Field(ge=0, le=1); teamwork: float = Field(ge=0, le=1); literacy: float = Field(ge=0, le=1)
class WeightConfigUpsert(ContractModel): config_json: WeightSet; effective_from: datetime | None
# 用户名规则（R-021）：纯数字 1–15 位；pattern 为前端校验唯一源（§5.19）。
class UserCreateRequest(ContractModel): username: str = Field(min_length=1, max_length=15, pattern=r"^[0-9]{1,15}$"); display_name: str = Field(min_length=1, max_length=64); role: Literal["student","teacher","admin"]; student_no: str | None = Field(default=None, min_length=1, max_length=32); email: str | None = Field(default=None, min_length=1, max_length=128); initial_password: str | None = Field(default=None, min_length=8, max_length=128)
class UserPatchRequest(ContractModel): display_name: str | None = None; email: str | None = None; role: Literal["student","teacher","admin"] | None = None; status: Literal["active","disabled"] | None = None; student_no: str | None = None
# UserPatchRequest 按 §3.3.3 校验实际提交字段，显式 null 和省略分开判断。OpenAPI 仅 email、student_no 声明可空。
class SystemConfigRestoreRequest(ContractModel): version: int = Field(strict=True, ge=1, le=9007199254740991)
class SystemConfigUpdateRequest(ContractModel): config_json: Any
class LogAnalysisSubmissionRequest(ContractModel): client_seq: int = Field(strict=True, ge=1); suspicious_sources: list[SuspiciousSource] = Field(max_length=100); timeline: list[TimelineEntry] = Field(max_length=200); remediation: list[RemediationItem] = Field(max_length=100); notes: str | None = Field(default=None, max_length=5000)
class SuspiciousSource(ContractModel): source_ip: str; reason: str = Field(min_length=1, max_length=500)
class TimelineEntry(ContractModel): occurred_at: datetime; source_ip: str; event_type: str; description: str = Field(min_length=1, max_length=500)
class RemediationItem(ContractModel): action_code: str; target: str; description: str = Field(min_length=1, max_length=500)
class EventView(ContractModel): event_id: str; seq: int; event_type: str; aggregate_type: str; aggregate_id: str; session_id: str | None; actor_id: str | None; visibility: Literal["student","teacher","admin"]; payload_json: dict[str, Any]; created_at: datetime
class ApiErrorBody(ContractModel): code: str; message: str; details: dict[str, Any]; request_id: str
class ApiError(ContractModel): error: ApiErrorBody

# ---- R-004 v1.4：§3.4 全部视图的显式响应模型（extra=forbid，与 TS 同名同字段同可空性） ----
T = TypeVar("T")

Role = Literal["student","teacher","admin"]
UserStatus = Literal["active","disabled"]
SessionStatus = Literal["provisioning","active","completing","completed","aborted","failed"]
SessionEndReason = Literal["student_end","give_up","heartbeat_timeout","ttl_expired","sandbox_failed","admin_reap"]
SandboxState = Literal["provisioning","ready","running","stopping","destroyed","failed","orphaned"]
TaskStatus = Literal["queued","running","succeeded","failed","cancelled"]
ArtifactStatus = Literal["draft","checked","rejected","executed","exec_failed"]
EvaluationStatus = Literal["auto_draft","missing_evidence","teacher_reviewed","confirmed","archived"]
ReportStatus = Literal["draft","student_confirmed","teacher_reviewed","archived"]
PolicyStage = Literal["pre","post"]
PolicyDecision = Literal["block","mask","allow"]
ReplyKind = Literal["answer","guiding_question","hint","refusal","degraded_template"]
RevisionKind = Literal["initial_review","score_adjustment","re_review"]

class Page(ContractModel, Generic[T]): items: list[T]; next_cursor: str | None
class UserView(ContractModel): user_id: str; username: str; student_no: str | None; display_name: str; role: Role; email: str | None; status: UserStatus; auth_provider: Literal["local","oidc"]; must_change_password: bool; created_at: datetime; last_login_at: datetime | None
class LoginResponse(ContractModel): access_token: str; token_type: Literal["bearer"]; expires_in: int; must_change_password: bool; user: UserView
class ClassView(ContractModel): class_id: str; name: str; teacher_id: str; term: str | None; status: Literal["active","archived"]; created_at: datetime; updated_at: datetime | None
class ClassMemberView(ContractModel): class_id: str; student_id: str; student_no: str | None; display_name: str; status: Literal["active","removed"]; joined_at: datetime; removed_at: datetime | None
class AssignmentView(ContractModel): assignment_id: str; class_id: str; scenario_id: str; assigned_by: str; title: str | None; start_at: datetime | None; due_at: datetime | None; grading_deadline: datetime | None; max_attempts: int; weight_config_id: str | None; status: Literal["draft","active","closed"]; created_at: datetime
class ScenarioView(ContractModel): scenario_id: str; code: str; name: str; kind: Literal["web_attack","log_analysis"]; version: int; status: Literal["draft","published","retired"]; public_spec: dict[str, Any]; target_skills: list[str] | None; image_ref: str | None; created_at: datetime; updated_at: datetime | None
class StartSessionResponse(ContractModel): session: SessionView; sandbox: SandboxView | None; task: AgentTaskView | None; stream_url: str
class SessionView(ContractModel): session_id: str; student_id: str; class_id: str; assignment_id: str; scenario_id: str; scenario_version: int; attempt_no: int; status: SessionStatus; end_reason: SessionEndReason | None; started_at: datetime | None; ended_at: datetime | None; last_heartbeat_at: datetime | None; score_summary: dict[str, Any] | None; created_at: datetime
class SessionDetailView(ContractModel): session: SessionView; sandbox: SandboxView | None
class FlagSubmitResponse(ContractModel): captured: bool; flag_id: str | None; captured_at: datetime | None; message: str
class SandboxEndpoint(ContractModel): scheme: Literal["ws","http"]; host: str; port: int; path: str
class SandboxView(ContractModel): sandbox_id: str; session_id: str; sandbox_kind: Literal["range","code_exec"]; student_id: str; scenario_id: str; state: SandboxState; container_id: str | None; image_ref: str; network_name: str; endpoint: SandboxEndpoint | None; lease_expires_at: datetime | None; last_heartbeat_at: datetime | None; started_at: datetime | None; destroyed_at: datetime | None; error_code: str | None; events_emitted: list[str]; created_at: datetime
class SandboxProvisionResponse(ContractModel): sandbox: SandboxView; task: AgentTaskView
class HeartbeatResponse(ContractModel): sandbox_id: str; state: SandboxState; lease_expires_at: datetime; server_time: datetime
class TerminalTicket(ContractModel): sandbox_id: str; ticket: str; expires_in: int; ws_path: str
class RangeSessionResponse(ContractModel): sandbox_id: str; range_path: str; expires_at: datetime; cookie_name: str
class EvaluationRetryResponse(ContractModel): evaluation_id: str; task: AgentTaskView
class LogEntry(ContractModel): ts: datetime; source_ip: str; method: str; path: str; status: int; ua: str; bytes: int
class LogDatasetView(ContractModel): dataset_id: str; randomization_seed: str; variant: str; fields: list[str]; entries: list[LogEntry]; next_cursor: str | None
class LogAnalysisSubmissionView(ContractModel): submission_id: str; session_id: str; sim_run_id: str; dataset_id: str; randomization_seed: str; version: int; suspicious_sources: list[SuspiciousSource]; timeline: list[TimelineEntry]; remediation: list[RemediationItem]; notes: str | None; submitted_at: datetime
class MessageView(ContractModel): message_id: str; session_id: str; role: Literal["student","tutor","system"]; kind: Literal["normal","hint","refusal","degraded"]; content: str; hint_level: int | None; policy_event_id: str | None; created_at: datetime
class TutorReply(ContractModel): message_id: str; reply_text: str; reply_kind: ReplyKind; hint_level_granted: int | None; cooldown_seconds: int; policy_event_id: str | None; llm_used: bool; degraded: bool; created_at: datetime
class SimRunView(ContractModel): sim_run_id: str; session_id: str; scenario_id: str; status: Literal["running","won","lost","timeout","submitted"]; started_at: datetime; ended_at: datetime | None
class SimStepView(ContractModel): step_id: str; sim_run_id: str; step_no: int; actor: Literal["student","npc"]; action_id: str; result_json: dict[str, Any] | None; score_delta: float | None; created_at: datetime
class Alignment(ContractModel): matched_steps: int; deviated_steps: int; detour_steps: int; coverage_ratio: float; verdict: Literal["on_path","partial","off_path"]
class SimActionResponse(ContractModel): step: SimStepView; alignment: Alignment; counterfactual: CounterfactualResult | None; narration_text: str; visible_to_student: bool; degraded: bool
class CounterfactualResult(ContractModel): if_action_id: str; outcome: Literal["success","detected","blocked"]; score_delta: float
class CounterfactualResponse(ContractModel): counterfactual: CounterfactualResult; narration_text: str; visible_to_student: bool; degraded: bool
class StaticFinding(ContractModel): rule_id: str; severity: Literal["low","medium","high"]; line: int
class StaticCheck(ContractModel): passed: bool; findings: list[StaticFinding]
class ExecutionResult(ContractModel): exit_code: int | None; stdout: str; stderr: str; duration_ms: int; killed_reason: Literal["timeout","memory_limit","output_limit","policy"] | None
class CodeArtifactView(ContractModel): artifact_id: str; session_id: str; artifact_status: ArtifactStatus; code_text: str; static_check: StaticCheck; execution_result: ExecutionResult | None; error_code: str | None; degraded: bool; created_at: datetime
class CodeArtifactTaskResponse(ContractModel): artifact_id: str; task: AgentTaskView
class ScoreSet(ContractModel): practical: float | None; innovation: float | None; teamwork: float | None; literacy: float | None
class EvaluationView(ContractModel): evaluation_id: str; session_id: str; student_id: str; evaluator_teacher_id: str | None; scores: ScoreSet; process_penalty: float; weighted_total: float | None; weights_snapshot: WeightSet; comment_text: str; evidence_refs: list[str]; missing_evidence: list[str]; status: EvaluationStatus; version: int; created_at: datetime; confirmed_at: datetime | None; degraded: bool
class ReportSection(ContractModel): heading: str; source_refs: list[str]
class ReportView(ContractModel): report_id: str; session_id: str; evaluation_id: str; student_id: str; version: int; report_status: ReportStatus; markdown_text: str; sections: list[ReportSection]; student_notes: str | None; teacher_comment: str | None; missing_evidence: list[str]; degraded: bool; archived_at: datetime | None; created_at: datetime
class ReportTaskResponse(ContractModel): report_id: str; task: AgentTaskView
class ProfileDigest(ContractModel): level: Literal["novice","beginner","intermediate","advanced","expert"]; strong_skills: list[str]; weak_skills: list[str]
class MasteryUpdate(ContractModel): skill_id: str; elo_before: float; elo_after: float; delta: float; hint_assisted: bool
class Recommendation(ContractModel): scenario_id: str; reason_code: Literal["stretch_zone","weak_skill","review"]; score: float
class ProfileView(ContractModel): student_id: str; profile_digest: ProfileDigest; mastery_updates: list[MasteryUpdate]; recommendations: list[Recommendation]; summary_text: str; degraded: bool; updated_at: datetime
class AgentTaskView(ContractModel): task_id: str; status: TaskStatus; attempts: int; result: dict[str, Any] | None; error_code: str | None; started_at: datetime | None; finished_at: datetime | None
class WeightConfigView(ContractModel): weight_config_id: str; scope: Literal["global","class"]; class_id: str | None; config_json: WeightSet; version: int; is_active: bool; effective_from: datetime | None; created_at: datetime
class QuotaConfig(ContractModel): max_range_per_student: int; max_code_exec_per_student: int; max_host_sandboxes: int; max_active_sessions_per_student: int; cpu_cores: float; memory_mb: int; pids_limit: int; lease_ttl_seconds: int; lease_max_seconds: int; start_timeout_seconds: int; heartbeat_grace_seconds: int
class SystemConfigEntryView(ContractModel): config_key: str; config_json: Any; effect_scope: Literal["snapshot","immediate","next_renew"]; updated_by: str | None; updated_at: datetime
class PolicyEventView(ContractModel): policy_event_id: str; session_id: str | None; student_id: str; stage: PolicyStage; rule_id: str; decision: PolicyDecision; input_digest: str; detail_json: dict[str, Any]; created_at: datetime
class MasteryCell(ContractModel): student_id: str; skill_id: str; elo: float; level: str
class MasteryHeatmapView(ContractModel): class_id: str; cells: list[MasteryCell]
class ClassDashboardView(ContractModel): class_id: str; student_count: int; active_sessions: int; provisioning_sessions: int; completed_sessions: int; sandbox_ready: int; sandbox_running: int; average_score: float | None; mastery_heatmap: list[MasteryCell]; policy_block_count: int; updated_at: datetime
class UserCreatedResponse(ContractModel): user: UserView; initial_password: str | None

# ---- §5.9.1 实战分输出模型（Pydantic/TS 同名同字段） ----
class PracticalFlagComponent(ContractModel): name: Literal["flag"]; score: float; weight: float; available: bool; captured_flag_ids: list[str]; captured_weight: float; total_weight: float
class PracticalAlignmentComponent(ContractModel): name: Literal["alignment"]; score: float; weight: float; available: bool; coverage_ratio: float
class PracticalEngagementComponent(ContractModel): name: Literal["engagement"]; score: float; weight: float; available: bool; artifact_score: float; dialogue_score: float; executed_count: int; checked_count: int; dialogue_count: int
class PracticalLogSuspiciousSourceComponent(ContractModel): name: Literal["suspicious_source"]; score: float; weight: float; available: bool; precision: float; recall: float; f1: float; tp: int; fp: int; fn: int
class PracticalTimelineComponent(ContractModel): name: Literal["timeline"]; score: float; weight: float; available: bool; matched: int; truth_total: int; tolerance_seconds: int
class PracticalRemediationComponent(ContractModel): name: Literal["remediation"]; score: float; weight: float; available: bool; matched: int; truth_total: int
PracticalComponent = Annotated[Union[PracticalFlagComponent, PracticalAlignmentComponent, PracticalEngagementComponent, PracticalLogSuspiciousSourceComponent, PracticalTimelineComponent, PracticalRemediationComponent], Field(discriminator="name")]
class PracticalBreakdown(ContractModel): formula_version: Literal["v1"]; kind: Literal["web_attack","log_analysis"]; components: list[PracticalComponent]; weights_used: dict[str, float]; available_weight_sum: float; practical_score: float | None; missing_items: list[str]
```

R-004（v1.4）：§3.4 全部 94 个非泛型接口与 §5.9.1 `PracticalBreakdown` 均有同名、同字段、同可空性的 Pydantic 类（C-06 比对 94 对）；实现注意：`Page` 为泛型（`Generic[T]`）；`PracticalComponent` 为判别联合**类型别名**（`Annotated[Union[...], Field(discriminator="name")]`），不设同名类；builder 落码时跨类引用按依赖顺序定义，或对后向引用调用 `model_rebuild()`。v1.5（R-012/R-013/R-014）未改动本节。

### 3.6 M-01~M-08 逐字段对齐校验

| 模块 | 契约输入落点 | 契约输出 / API 字段 | 校验结论 |
|---|---|---|---|
| M-01 | `task_id/task_kind/priority/requester_id/session_id/agent_kind/idempotency_key/timeout_seconds/payload` → `agent_tasks` 同名或 `input_json←payload` | `AgentTaskView` 同 v1.1；错误码七枚举 | 一致；`attempts 0-3` CHECK |
| M-02 | `operation/sandbox_id/session_id/student_id/scenario_id/scenario_version/image_ref/sandbox_kind/resource_limits/lease_ttl_seconds/randomization_seed/env_injection` → 内部 API 信封；flag 改用 `flag_files` 临时字段，禁落库 | `SandboxView` 字段一致；`state` 七枚举 | 一致；新增 `network_name=range_internal_{sandbox_id}`；code_exec `none` |
| M-03 | `student_id/session_id/trigger/signals/current_mastery/evaluation_summary/locale` → 服务端组装 | `ProfileView` 字段一致；`level` 五枚举 | 一致；Elo 参数入 system_config |
| M-04 | `session_id/student_id/operation/message_text/hint_request/context` → context 服务端构造 | `TutorReply` 字段一致；`reply_kind` 五枚举 | 一致；冷却 429+Retry-After 为权威，`cooldown_seconds` 仅成功展示（C-14） |
| M-05 | `session_id/sim_run_id/operation/action_id/student_trajectory/expert_path/visibility/counterfactual_action_id` | `SimActionResponse` 字段一致；`verdict` 三枚举 | 一致；仅 web_attack |
| M-06 | `session_id/student_id/purpose/instruction/language/parent_artifact_id/context/execution` | `CodeArtifactView` 字段一致；`artifact_status` 五枚举、`killed_reason` 四枚举 | 一致；仅 active 会话；code_exec network=none |
| M-07 | `session_id/scenario_id/student_id/operator/evidence/rubric/manual_scores` | `EvaluationView`：`scores.practical` 可空、`status` 五枚举、`missing_evidence[]` | 一致；缺失→missing_evidence，不算 0 |
| M-08 | `session_id/student_id/evaluation_id/report_version/evidence/student_notes` | `ReportView` 字段一致；`report_status` 四枚举 | 一致；DB `status` 映射 `report_status` |

### 3.7 SSE 契约

连接示例：

```http
GET /api/v1/events/stream?scope_type=session&scope_id=ses_01J... HTTP/1.1
Authorization: Bearer <JWT>
Accept: text/event-stream
Last-Event-ID: 1842
```

帧格式（`data` 为 `EventView` JSON）：

```text
id: 1843
event: sandbox.ready
data: {"event_id":"evt_01J...","seq":1843,"event_type":"sandbox.ready","aggregate_type":"sandbox","aggregate_id":"sbn_01J...","session_id":"ses_01J...","actor_id":null,"visibility":"student","payload_json":{"sandbox_id":"sbn_01J...","state":"ready","lease_expires_at":"2026-12-04T09:00:00Z"},"created_at":"2026-12-04T08:00:00Z"}
retry: 3000
```

语义：

- `scope_type=session` 绑定请求指定的现存会话。学生可订阅本人既有会话，退班后仍可订阅。教师限当前任教班的会话。管理员可订阅任一现存会话。事件查询限定 `events.session_id = scope_id`。
- `scope_type=class` 仅对教师和管理员开放，绑定请求指定的现存班级。教师限当前任教班。管理员可订阅任一现存班级。SQL 以 `events.session_id = sessions.session_id` 关联，并在查询中限定 `sessions.class_id = scope_id`，排除 `events.session_id IS NULL` 的事件。
- 每批读取在同一个短事务的一致快照内复核账号状态、JWT 凭据（含有效期与 §0.1 的 `pwd` 校验）、DB 角色和订阅范围，并在该快照内查询事件。事务在发送本批数据前结束。检测到账号禁用、凭据失效、DB 角色与建连时不同或订阅范围失权时结束流。已发出的事件不撤回，重连按当时的凭据与授权规则处理。
- 无 `Last-Event-ID` 时，授权后、首次发送 HTTP 200 前取已提交事件的全局 `MAX(events.seq)` 作为初始游标，空表取 `0`。历史事件可通过 `GET /events` 查询。
- `Last-Event-ID` 存在时只接受一个请求头值，值必须为 1–19 位 ASCII 数字，数值范围为 `0..9223372036854775807`，允许前导零。空值、重复请求头或非法值一律返回 400 `INVALID_LAST_EVENT_ID`。合法值作为 `events.seq` 的初始游标，超前时继续等待 `seq > cursor` 的事件。
- 按 `seq > cursor` 在授权范围内查询可见事件，按 `seq` 升序每批最多 500 条，带游标重放追平后转实时。客户端按 `seq` 去重，允许回滚产生的序号空洞。游标安全依赖 §2.5 的写入顺序和 §2.6 的切换约束。
- 每 15s `: ping`；连接最长 30 分钟；客户端携带最后 `seq` 重连。
- SQL 在取批前应用范围和可见性过滤。学生仅 `visibility=student`，教师可见 `student`、`teacher`，管理员可见范围内全部等级。
- payload 禁止 flag 明文、hidden 原文、完整 prompt、原始学生输入。
- 事件不可变、MVP 不删除；版本兼容规则：只做加字段，消费者忽略未知字段；破坏性变更必须新增 `event_type`（如 `.v2`），不得改旧 payload 语义。

**历史与 SSE 消费细则（v1.68，R-132，US-009、US-012、US-017）**

- §3.3.19 每项与 SSE 每个数据事件帧 data 的顶层 `seq` 均从 JSON 原文精确读取，须为 1..9223372036854775807 的十进制整数记号。§3.4 的 `number` 仅声明公开数值类型。比较、去重及续读不得依赖舍入结果或由其反推原值。每个数据事件帧须有本帧自身的十进制 `id`，数值与该帧 `seq` 相等，不继承前帧值。 注释心跳 `: ping` 不属于数据事件帧，无须 `id`，不消费、不推进续读位置。
- 不能无损读取、序号非法或帧对应检查失败时本地拒绝，不记录原文，不推进该项及其后进度。按序处理，仅推进至成功处理的连续前缀末项。序号空洞允许，重复项不重复生效。中断后按最后成功位置的精确十进制值携带 `Last-Event-ID` 重连。
- 仅在同一身份、授权稳定、同一指定会话且无额外筛选时，才能以历史末项成功位置衔接该会话的流。先按 §3.3.19 读完匹配页，分页令牌不得充当流序号。首次自 0 查询成功且始终为空时用 0，后续空页保留已有位置。拒绝和读取失败不视为空页。无头订阅仍遵循上述全局起点规则。
- 换身份、已知凭据失效或授权变化时清除旧视图、缓存和续读位置，按当前授权重新读取。切换范围或筛选不得沿用原范围进度。丢弃旧身份、授权或范围代次的迟到响应和帧，禁止回填或推进。服务端仍逐页、逐批复核权限。

### 3.8 事件类型与全量 payload schema（D-05）

```ts
export type EventType =
  | 'session.started' | 'session.activated' | 'session.completing' | 'session.completed' | 'session.aborted' | 'session.failed'
  | 'sandbox.provisioning' | 'sandbox.ready' | 'sandbox.running' | 'sandbox.renewed' | 'sandbox.stopping'
  | 'sandbox.destroyed' | 'sandbox.failed' | 'sandbox.orphaned' | 'sandbox.reaped'
  | 'task.queued' | 'task.running' | 'task.succeeded' | 'task.failed' | 'task.cancelled'
  | 'message.created' | 'hint.granted'
  | 'policy.blocked' | 'policy.masked'
  | 'flag.captured' | 'log.submitted'
  | 'sim.stepped' | 'sim.finished'
  | 'artifact.created' | 'artifact.checked' | 'artifact.rejected' | 'artifact.executed' | 'artifact.exec_failed'
  | 'evaluation.auto_draft' | 'evaluation.missing_evidence' | 'evaluation.retry_requested' | 'evaluation.teacher_reviewed' | 'evaluation.confirmed'
  | 'report.draft' | 'report.student_confirmed' | 'report.returned' | 'report.teacher_reviewed' | 'report.archived'
  | 'profile.updated' | 'terminal.open' | 'terminal.close' | 'blackboard.updated'
  | 'system.config_updated' | 'system.reconciled' | 'class.admin_mutation' | 'user.admin_mutation' | 'weight.admin_mutation' | 'system.config_revision' | 'assignment.mutation';
```

共享写入入口在取号或插入前校验本节已登记字段。必填字段必须出现且值符合声明类型。标为可空的字段可省略或显式传入 `null`。非空值严格按声明类型校验，禁止隐式类型转换。

| event_type | 默认 visibility | payload_json 字段（类型；可空） | 消费者 |
|---|---|---|---|
| `session.started` | student | `session_id:str, assignment_id:str, scenario_id:str, scenario_kind:str, attempt_no:int` | 学生工作台、教师看板 |
| `session.activated` | student | `session_id:str, trigger:'terminal'\|'range', sandbox_id:str\|null` | 学生/教师状态机 |
| `session.completing` | student | `session_id:str, reason:str` | 学生/教师 |
| `session.completed` | student | `session_id:str, end_reason:str, evaluation_id:str\|null` | 评估卡、看板 |
| `session.aborted` | student | `session_id:str, reason:'heartbeat'\|'ttl'\|'sandbox_lost'\|'admin'` | 学生重连提示、教师 |
| `session.failed` | student | `session_id:str, error_code:str, retryable:bool` | 学生重试入口 |
| `sandbox.provisioning` | student | `sandbox_id:str, session_id:str, sandbox_kind:str, network_name:str` | 工作台 |
| `sandbox.ready` | student | `sandbox_id:str, state:'ready', endpoint:object\|null, lease_expires_at:str\|null` | 前端终端/代理 |
| `sandbox.running` | student | `sandbox_id:str, session_id:str, trigger:'terminal'\|'range'` | 前端状态 |
| `sandbox.renewed` | student | `sandbox_id:str, lease_expires_at:str` | 前端心跳展示 |
| `sandbox.stopping` | teacher | `sandbox_id:str, reason:str` | 教师/管理员 |
| `sandbox.destroyed` | student | `sandbox_id:str, session_id:str, reason:str, network_reclaimed:bool` | 工作台、对账 |
| `sandbox.failed` | student | `sandbox_id:str, error_code:str, retryable:bool` | 学生重试 |
| `sandbox.orphaned` | admin | `sandbox_id:str, error_code:str, last_error:str` | 管理员告警 |
| `sandbox.reaped` | teacher | `sandbox_id:str, reason:'ttl'\|'heartbeat'\|'orphan'\|'admin', network_reclaimed:bool` | 管理员/教师 |
| `task.queued` | admin | `task_id:str, task_kind:str, agent_kind:str, priority:int` | 运维/教师 |
| `task.running` | admin | `task_id:str, agent_kind:str, started_at:str` | 运维 |
| `task.succeeded` | admin | `task_id:str, agent_kind:str, duration_ms:int` | 运维 |
| `task.failed` | admin | `task_id:str, agent_kind:str, error_code:str, attempts:int` | 运维/教师 |
| `task.cancelled` | admin | `task_id:str, reason:str` | 运维 |
| `message.created` | student | `message_id:str, session_id:str, role:str, kind:str, hint_level:int\|null`（不含正文） | 对话面板；正文走 API |
| `hint.granted` | student | `hint_level:int, cooldown_seconds:int, message_id:str` | 对话面板 |
| `policy.blocked` | **student（脱敏）** | `policy_event_id:str, stage:'pre', decision:'block'`；**不含 rule_id/原始输入/详情/hidden** | 学生提示；教师原始记录走班级接口 |
| `policy.masked` | teacher | `policy_event_id:str, stage:'post', rule_category:str` | 教师；学生不见 |
| `flag.captured` | student | `flag_id:str, captured_at:str, session_id:str`（无明文/摘要） | 工作台、评估证据 |
| `log.submitted` | student | `sim_run_id:str, session_id:str, version:int, submitted_at:str` | 工作台、评估 |
| `sim.stepped` | student | `sim_run_id:str, step_no:int, action_id:str, alignment:object`（学生版裁剪） | 推演板 |
| `sim.finished` | student | `sim_run_id:str, status:str, verdict:str` | 推演板 |
| `artifact.created` | student | `artifact_id:str, session_id:str, purpose:str` | 代码面板 |
| `artifact.checked` | student | `artifact_id:str, passed:bool, findings_count:int` | 代码面板 |
| `artifact.rejected` | student | `artifact_id:str, findings_count:int` | 代码面板 |
| `artifact.executed` | student | `artifact_id:str, exit_code:int\|null, duration_ms:int` | 代码面板/报告 |
| `artifact.exec_failed` | student | `artifact_id:str, killed_reason:str\|null, exit_code:int\|null` | 代码面板 |
| `evaluation.auto_draft` | student | `evaluation_id:str, practical_score:number\|null, status:str` | 评估卡 |
| `evaluation.missing_evidence` | teacher | `evaluation_id:str, session_id:str, missing_items:string[]` | 教师复核 |
| `evaluation.retry_requested` | teacher | `evaluation_id:str, task_id:str, requested_by:str` | 教师/运维 |
| `evaluation.teacher_reviewed` | student | `evaluation_id:str, version:int, revision_kind:str, weighted_total:number\|null` | 评估卡 |
| `evaluation.confirmed` | student | `evaluation_id:str, weighted_total:number, version:int` | 评估卡、报告、画像 |
| `report.draft` | student | `report_id:str, version:int, degraded:bool` | 报告页 |
| `report.student_confirmed` | teacher | `report_id:str, version:int` | 教师待评 |
| `report.returned` | student | `report_id:str, version:int, teacher_comment_digest:str` | 学生报告页 |
| `report.teacher_reviewed` | student | `report_id:str, version:int` | 报告页 |
| `report.archived` | student | `report_id:str, version:int, archived_at:str` | 报告页、导出 |
| `profile.updated` | student | `student_id:str, level:str, updated_at:str` | 画像页 |
| `terminal.open` | teacher | `sandbox_id:str, session_id:str, terminal_session_id:str` | 教师/审计 |
| `terminal.close` | teacher | `terminal_session_id:str, reason:str, duration_ms:int` | 教师/审计 |
| `blackboard.updated` | admin | `session_id:str, namespace:str, keys:string[], version:int, actor_kind:str` | 运维/教师 |
| `system.config_revision` | admin | `version:int, previous:JSON, restored_from:int或null` | API 配置历史，见 §3.8.5 |
| `system.config_updated` | admin | `config_key:str, effect_scope:str, updated_by:str` | 运维 |
| `system.reconciled` | admin | `reaped_count:int, missing_count:int, adopted_count:int, orphan_networks_reclaimed:int` | 运维 |
| `class.admin_mutation` | admin | `operation:'class_patch'\|'members_add'\|'member_remove', changed:bool, student_ids:string[]`（均必填且不得为 null） | 管理员审计，见 §3.8.2 |
| `user.admin_mutation` | admin | `operation:'create'\|'patch'\|'reset_password', changed_fields:string[]`（必填，均非 null） | 用户审计，见 §3.8.3 |
| `weight.admin_mutation` | admin | `scope:'global'\|'class', version:int`（必填，均非 null） | 权重审计，见 §3.8.4 |
| `assignment.mutation` | admin | `operation:'create'\|'patch', changed_fields:string[]`（必填，均非 null） | 作业审计，见 §3.8.6 |

#### 3.8.1 S-16 新增事件字段级定义（固化核验）

| event_type | payload 必填字段 | 可空字段 | 默认 visibility | 生产者 |
|---|---|---|---|---|
| `session.activated` | `session_id:str, trigger:'terminal'\|'range'` | `sandbox_id:str\|null`（日志场景不产生此事件） | student | API/SandboxManager |
| `log.submitted` | `sim_run_id:str, session_id:str, version:int, submitted_at:str` | — | student | API |
| `report.returned` | `report_id:str, version:int, teacher_comment_digest:str` | — | student | API/Reporter |
| `evaluation.missing_evidence` | `evaluation_id:str, session_id:str, missing_items:string[]` | — | teacher | Evaluator |
| `evaluation.retry_requested` | `evaluation_id:str, task_id:str, requested_by:str` | — | teacher | API |
| `blackboard.updated` | `session_id:str, namespace:str, keys:string[], version:int, actor_kind:str` | — | admin | 智能体/API |
| `system.config_updated` | `config_key:str, effect_scope:str, updated_by:str` | — | admin | API/ConfigService |

> 以上 7 个事件同时存在于 §3.8 `EventType` 枚举与 payload 表；字段名与 §3.8 表逐字一致，禁止只加枚举不加 payload。

#### 3.8.2 管理员班级变更审计（R-044 Classes C-09）

- 信封固定为 `event_type='class.admin_mutation'`、`aggregate_type='class'`、`aggregate_id=class_id`、`session_id=null`、`visibility='admin'`。必填的 `actor_id` 取该请求通过数据库鉴权的管理员用户 ID。
- `operation` 分别对应班级 PATCH、批添加和移除。实际变更的审计事件中 `changed` 恒为 `true`。班级 PATCH 的 `student_ids` 为 `[]`，批添加仅含首次添加或恢复的内部用户 ID，移除仅含本次由 active 转为 removed 的内部用户 ID。载荷只包含表中三个字段，排除班级名、学期、学生姓名、学号、凭据和请求原文。
- 管理员 CSV 导入按 `members_add` 审计。每批仅一条 `class.admin_mutation`，按文件顺序记录实际新增或恢复的内部 ID（含新建账号入班），零变更或教师导入不写该事件。账号、成员及审计同事务，提交确认后才通知。回滚或提交未确认不通知，通知失败保留持久记录。
- 共享入口在取号前校验信封、固定可见性和载荷，拒绝不合规的事件。沿用 §2.2 的 `ix_events_type_created`、`ix_events_aggregate` 和 `ix_events_actor_id` 定位审计记录。管理员可见性以数据库鉴权为准。由于 `session_id=null`，事件处于 §3.7 会话和班级 SSE 的订阅范围之外。

### 3.8.3 用户管理审计（US-017、R-044）

- 每个创建、实际修改（含禁用、启用、改角色）或重置请求写一条 `user.admin_mutation`。固定 `aggregate_type='user'`、`aggregate_id=目标用户内部 ID`、`actor_id=操作者内部 ID`、`session_id=null`、`visibility='admin'`。共享写入入口取号前校验。
- 载荷仅含 operation 与 changed_fields。创建、重置时数组为空；PATCH 为实际变更的字段名，限 display_name、email、role、status、student_no，按字典序升序且非空无重复。禁止记录字段值、密码及哈希、JWT、个人信息或请求原文。
- 沿用 §5.4 同事务写入，任一失败一起回滚。仅提交确认后通知，未确认不通知，通知失败保留记录。仅管理员经既有 `GET /events` 读取，不进入 session 或 class 流。

### 3.8.4 管理员权重审计（R-044 P0-4）

- 每个管理员新建版本写一条 `weight.admin_mutation`，固定 `aggregate_type='weight_config'`、`aggregate_id=weight_config_id`、`actor_id=管理员内部 ID`、`session_id=null`、`visibility='admin'`。载荷仅含新行的 scope 与正整数 version。共享入口取号前校验信封及载荷，禁止附带请求原文。
- 沿用 §3.8.3 的事务、通知与可见性边界。教师写入仍记录 created_by，不发管理员事件。拒绝、重复未建版、读取及自然到期均不发事件。

### 3.8.5 配置版本与审计（R-044）

- 每个变化键按键名升序依次追加一对事件，先 system.config_revision 再 system.config_updated。两者固定 aggregate_type='system_config'、aggregate_id=config_key、visibility='admin'、session_id=null、actor_id=本次管理员，created_at 与该键本次 updated_at 使用同一个数据库时间，updated_by 为同一操作者。只允许管理员读取，不进入两类 SSE。沿用 §2.5 共享写入口、取号前校验与 §5.4 通知，T04b 仍只消费更新事件。
- revision 仅含 version（被替换版本）、previous（该版本旧值）、restored_from（恢复来源版本，普通写为 null），三字段必传。previous 仅允许 §5.13.1 已校验的白名单值。evaluation.web_weights 的 previous 专用固定三数数组，顺序为 flag 分量权重、alignment、engagement，恢复时还原原结构，不记录敏感键名或答案。其余保持 JSON 结构。禁止凭据、个人信息、模型实际地址与请求原文。更新事件仍为原三字段。
- 仅信任 §2.4.1 保护的事件。按键以 seq 升序校验信封、载荷、版本自 1 连续递增、成对次序与每对操作者和时间一致，恢复来源须为已有更早版本。允许 seq 空洞。无历史仅在 updated_by 为空且值匹配 §2.3.2 种子时认定初版。否则最新一对须与当前行 updated_at、updated_by 一致。当前版本为最后归档版本加一。历史永久保留，禁止截断、删除或重写。缺失、损坏或来源不明拒绝覆盖，不从缓存或客户端补值。

#### 3.8.6 作业审计（R-047 D3）

- 教师创建、教师或管理员实际修改作业时由 API 写一条 `assignment.mutation`。固定 `aggregate_type='assignment'`、`aggregate_id=assignment_id`、`actor_id=当前操作者内部 ID`、`session_id=null`、`visibility='admin'`。不进入两类 SSE，不增加查询入口。
- 载荷仅含 `operation` 和 `changed_fields`。创建为 `create`，列出 `scenario_id`、`status`、`max_attempts` 和实际写入非空值的标题与时间字段名。修改为 `patch`，仅列出 §3.4 允许且值确有改变的字段名，含清空字段。字段名非空、去重、按 ASCII 升序排列。禁止原值、新值、请求内容或额外字段。
- §2.5 共享事件入口在取号前校验信封、类型和字段。审计失败整笔回滚，仅在提交确认后按 §5.4 通知，通知失败保留已提交记录。

### 3.9 WebSocket 终端契约

- 连接：`GET /ws/sandboxes/{sandbox_id}/terminal?ticket=<ticket>`；票据绑定 `sandbox_id+student_id+scope=sandbox:terminal+exp`，**60s 且一次性**；首次校验原子消费（B-03）。
- 仅 `ready/running` 可用；同一沙箱最多 1 个终端；空闲 15 分钟断开；WS 有效活动帧（`input`/`resize`/`ping`，且连接已认证）可续租沙箱租约（C-03），但服务端始终以 `lease_expires_at` 为最终回收依据。
- 关闭码：4401 票据无效/已消费、4403 非属主、4409 沙箱未就绪、4410 终端占用、4411 空闲超时。
- 访问日志对 `ticket` 查询参数脱敏（Nginx/Web/代理均配置）；不持久化完整击键。

```ts
export type TerminalClientFrame =
  | { type: 'input'; data: string }              // base64 字节
  | { type: 'resize'; cols: number; rows: number }
  | { type: 'ping'; ts: number };
export type TerminalServerFrame =
  | { type: 'output'; data: string }             // base64
  | { type: 'exit'; exit_code: number }
  | { type: 'error'; code: string; message: string }
  | { type: 'pong'; ts: number };
```

### 3.10 Sandbox Manager 内部 API（A-08/B-06）

Base：`http://sandbox_manager:8090/internal/v1`（仅 `range_ctl`/`platform` 内可达）。调用方：`api`、`worker`（dispatcher）、`range_proxy`、内部调度器。

**签名契约**：

```text
canonical = METHOD + "\n" + PATH + "\n" + CANONICAL_QUERY + "\n" + SHA256(CANONICAL_BODY) + "\n" + TIMESTAMP + "\n" + NONCE
signature = hex(HMAC-SHA256(caller_secret, canonical))
CANONICAL_BODY = JSON 键排序、无多余空白、UTF-8；空 body 用空串
CANONICAL_QUERY = 键排序后的 k=v 以 & 连接；无查询用空串
```

请求头：`X-Cyberlab-Caller`（`api|worker|range_proxy|scheduler`）、`X-Cyberlab-Timestamp`（Unix 秒，**建议窗口 ±30s**）、`X-Cyberlab-Nonce`（UUID）、`X-Cyberlab-Signature`。服务端校验：时间窗、nonce 未使用（普通路径单实例内 TTL 60s 缓存，多实例需集中存储。两种代理控制入口强制 §2.4.4 持久防重）、HMAC 常量时间比较、调用方与端点 allowlist。密钥按调用方独立（`sm_api_api_key` 等），Compose secrets 挂载 `/run/secrets/sm_api_*`，禁 env 明文。

| Method | Path | 允许调用方 | 请求 | 响应 / 幂等 |
|---|---|---|---|---|
| POST | `/provision` | api, worker | `ProvisionRequest{sandbox_id, session_id, student_id, scenario_id, scenario_version, image_ref, sandbox_kind, resource_limits, lease_ttl_seconds, randomization_seed, flag_files:[{flag_id,path,value}], ports, healthcheck}` | `ProvisionResponse{sandbox_id,state,container_id,endpoint,lease_expires_at,network_name}`；同代同创建意图幂等（见表后约束） |
| POST | `/renew` | api, worker | `RenewRequest{sandbox_id, student_id, extension_seconds?}` | `RenewResponse{state,lease_expires_at}`；同代同续租意图及原到期结果幂等（见表后约束） |
| POST | `/destroy` | api, worker | `DestroyRequest{sandbox_id, reason, force}` | `DestroyResponse{state,network_reclaimed}`；同代同销毁意图幂等（见表后约束）。**高影响操作单独校验调用方** |
| POST | `/reconcile` | scheduler, api(admin) | `ReconcileRequest{mode:'startup'|'scheduled'}` | `ReconcileResponse{reaped,missing,adopted,orphan_networks_reclaimed}` |
| POST | `/exec-bridge` | **worker only** | `ExecBridgeRequest{sandbox_id, idempotency_key, code_text, stdin?, timeout_seconds, output_limit_bytes}` | `ExecBridgeResponse{exec_id,exit_code,stdout_digest,stdout,stderr, duration_ms,killed_reason}`；按 idempotency_key 幂等；**单独校验 worker 身份** |
| POST | `/range-access` | **range_proxy only** | §3.10.1 三种控制消息 | 签名 ACK，原操作单次消费，查证只读 |
| POST | `/terminal-attach` | **range_proxy only** | `TerminalAttachRequest{ticket_id, sandbox_id, student_id}` | `TerminalAttachResponse{attach_token,ws_path,expires_in}`；票据原子消费；**单独校验 range_proxy 身份** |

- §5.7.1 的实例代次与操作意图必须同时绑定到调用、结果及幂等判定。仅 sandbox_id、sandbox_id 加到期时间或独立幂等键均不足以跨代防重。上表原有创建、续租、销毁和临时执行消息须在实施前同步升级，缺少可信绑定时拒绝执行或重放。
- 错误统一 `{error_code,message,details,request_id}`；错误码：`SM_UNAUTHORIZED`、`SM_TIMESTAMP_SKEW`、`SM_NONCE_REPLAY`、`SM_NOT_FOUND`、`SM_STATE_CONFLICT`、`SM_QUOTA_EXCEEDED`、`SM_NETWORK_FAILED`、`SM_REMOVE_FAILED`、`SM_TICKET_INVALID`、`SM_INTERNAL_ERROR`。
- 内部契约中的 `flag_files[].value` 为唯一允许短暂传输 flag 明文的通道：仅内存传递，禁止落库/事件/日志；Manager 写入容器文件后立即清零。
- `exec-bridge` 每次执行新建 code_exec 容器（`network=none`），执行完 `stop+remove`；容器 ID 回写复用行。执行中取消由 worker 发 `destroy`，残留由对账清理。
- `/range` 业务流不经过内部 API，Nginx → range_proxy → 容器。仅允许原场景 `spec.runtime.ports` 中 `proxy=true` 端口。独立控制流按 §3.10.1。

#### 3.10.1 首次访问控制通道（R-062，设计）

US-002、US-003、US-019。仅授权设计代理到 SM 的专用通道及下述受限状态转换函数。代理无数据库权限，未获准新增用户行为采集。§5.7.1 规定的身份、代次、时限与清理条件同时适用。现有表、服务与迁移不代表已具备此能力，前置未满足时入口关闭。

**信任边界与消息契约**

- 业务请求、上游响应及浏览器凭据不进入 SM。只有 range_proxy 可通过既有内部地址 POST `/internal/v1/range-access`。控制路径不向浏览器、场景或公共反代发布，不接受 URL 查询或其他内部调用方。代理仅以 §3.10 的自身专用密钥签名，不使用平台 Cookie 密钥作内部签名。必须隔离业务及控制连接，核验对端身份与传输机密性后才启用。
- 三种操作均沿用 §3.10 的规范化与请求头。强制 ±30 秒时间窗，按调用方和 nonce 原子防重，至少覆盖整个可接受时间窗（含边界）。重启或多副本不能重置有效窗口，无法核实时拒绝。每次控制发送使用新时间戳和新随机 UUID nonce。重试查询保留原操作标识。签名、时钟及重复拒绝分别沿用 SM_UNAUTHORIZED、SM_TIMESTAMP_SKEW、SM_NONCE_REPLAY。
- 消息只接受下表确切字段，拒绝额外键、重复键、类型强转和缺项。B 表示展开的公共绑定字段，C 表示服务端签发的上下文字段，均非新的外部响应模型。UUID 均为不可预测的随机标识，时间均为 UTC Unix 整数秒。安全条件为当前时间严格早于失效时刻。所有成功 ACK 还须在原时限内，代理仅为仍在等待的原操作接受一次，任何撤权或代次失效信号优先。

| 名称 | 绑定或字段 |
|---|---|
| B | access_id（代理对本次转发生成的 UUID，绝不复用）、sandbox_id、student_id（既有字符串 ID）、generation（本代 UUID）、port（原版本唯一获准代理的 TCP 端口整数）、credential_exp（已验签过期时刻）、auth_version（下文签发时的授权版本） |
| C | session_id（SM 核实的原会话 ID）、challenge（SM 一次性 UUID）、expires_at（最迟为签发后 60 秒、credential_exp、当前租约及宽限截止的最早者） |
| prepare | 请求 op="prepare" 和 B。成功返回 B、C、decision="prepared"、first（布尔值，准备时仍处于 ready） |
| commit | 请求 op="commit"、B、C、upstream_status（已核实的最终 HTTP 状态整数）。原绑定和上游判据通过且数据库提交可证才返回 B、C、upstream_status、decision="committed" |
| result | 请求 op="result"、B、C、upstream_status，须与待查原收据逐项相同。仅对已经提交且仍获准的原结果返回与 commit 相同的成功内容，禁止补做转换 |

- 成功为 HTTP 200。每个成功 ACK 的 JSON 另含 op、caller="range_proxy"、request_nonce（本次请求头 nonce）及 ack。ack 为同一调用方专用密钥对 UTF-8 前缀 `range-access-ack-v1`、LF、除 ack 外响应的 §3.10 规范 JSON 依次拼接后所作 HMAC-SHA256 小写十六进制串。代理以常量时间校验签名，并逐项核对当前连接对应的操作、绑定、时限和新 nonce，不能跨请求使用 ACK。失败复用 §3.10 错误信封，拒绝、超时、未知或未认证响应均无放行效力。
- 只保留短时协议必需状态。以调用方和 access_id 唯一绑定 B、C、first 及首次有效收据的规范摘要、消费与提交结果。prepare 不重复签发或延长挑战。commit 中 B、C 必须与原准备完全一致，消费挑战与记入结果、必要的激活同一事务。重复提交不再执行，按 SM_STATE_CONFLICT 拒绝并只允许查原结果。同 ID 异载、过期、旧代、无准备或结果未知均拒绝。
- 绑定和去重证据须在失效与所有可重放窗口结束前保持一致，或在不可恢复时关闭通道并拒绝未决操作，不能因清空缓存重新接受旧请求。窗口结束清除临时证据，不作轨迹。不得保存或上报业务 URL、正文、请求头、Cookie、票据、响应内容或其摘要，禁止把收据、签名、挑战或密钥写入业务事件和日志。

**业务放行与失败语义**

1. 签发时把 §5.16 Cookie 的 nonce 限为以点分隔的本代 UUID、auth_version 和独立随机 UUID，保持四段签名载荷。终端票据在签发时同样绑定当前代次。已签发凭据不能重新绑定新代，缺少绑定的旧凭据拒绝。代理校验签名、失效时间、路径与归属，独立执行 §5.16 的端口、方法、凭据隔离和请求限制。端口由可信路由选取，不能由客户端指定目的地。
2. 每次转发先 prepare。SM 按权威记录核对当前学生身份、账号有效性、授权、沙箱属主、会话、原场景版本、代次、代理端口、租约与可用状态。仅允许对应的 ready/provisioning 或 running/active，且无停止意图。prepare 不激活或续租。代理核验 ACK 后只向该代获准且不可改指的目标转发一次。过期、撤权、目标或绑定不确定时关闭，不能转向新实例。
3. 首访仅当该次上游实际返回完整、合法且通过 §5.16 响应安全检查的最终 2xx 才构成成功。连接建立、临时响应、重定向、错误页、截断、缓存或代理合成结果均不能作证。代理在受限内存中暂存，不能安全容纳、超时或不完整即拒绝，不落盘，不提前发出响应头、正文或 Cookie。first=false 的后续授权访问可保留合法场景非 2xx 响应，不能凭它激活。
4. 仅代理根据同一请求的真实上游结果签发 commit 收据。SM 重新核验后按下文提交。代理只在验证 committed ACK 且原请求、凭据、授权与本代仍有效后向原连接释放一次响应。清理或撤权与在途请求竞争时，已知失效即停止转发、丢弃待发内容，不撤销先前已合法提交的历史事实。
5. commit ACK 丢失只允许在原时限内使用 result 获取原结果。查证须再次验证当前身份、代次、租约、凭据时限和 running/active。断链在发送 commit 前发生即丢弃本次结果，不提交。发送后以数据库提交点为准，已提交则保持原转换，不重复放行。若还未提交、已失权、原响应丢失或无法确认，则不放行、不重发业务请求、不延长时限、不把未知记为成功。签名或绑定无效、上游异常和超时沿用 §3.3、§5.16 的既有拒绝语义。控制失败不表示已执行的场景请求可以回滚。

**最小数据库权限与原子性（§2.6、§5.4、§5.6）**

- 仅 cyberlab_range_validator 可执行专用激活转换，普通 cyberlab_sandbox_manager 禁止执行。函数固定所有者与可信解析路径，使用限定对象名、固定参数及固定语句，取消 PUBLIC 和其他业务角色的执行权。执行身份仅具该转换所需的列级读写、锁与事件追加能力，无通用 DDL、角色切换、任意 SQL 或可指定目标状态的入口。不得给 SM 增授 sessions 通用写权，API 和 worker 不得写 sandbox_sessions，代理不得获得数据库凭据。
- 输入只引用本代已核实的 HTTP 成功收据或一次性终端连接依据，不能仅靠调用者声明成功。输出只区分首次转换、同代已激活与拒绝，不返回记录。锁序为会话、当前授权依据、沙箱及本次操作依据，按 §2.5 最后取事件锁。锁后重新取数据库时间及最新授权，核对双方关联、主体、场景、代次、端口或终端范围、操作资格、有效期、租约、撤权与清理状态。任何不符拒绝，旧结果不得解锁新请求。
- WS 必须通过原 terminal-attach 调用方校验、同代一次性票据原子消费且终端实际建立成功，失败不激活，不恢复已消费票据。与 HTTP 竞争时，仅首个有效成功将 sandbox ready→running、session provisioning→active。严格按 §3.8 经共享入口依次追加 sandbox.running、session.activated，trigger 取获胜的 range 或 terminal。状态、证据消费、结果与两事件同事务，任一步失败整笔回滚。确认提交才按 §5.4 通知并确认放行。
- 相同代次已 running/active 时仅允许独立合法请求按自身绑定完成，不重写状态、触发来源、事件或租约。配对状态不一致、停止已先提交或撤权超期均不得补写。测试须覆盖双入口竞争、过期排队、旧代凭据和 ACK、错端口、越权调用、故障回滚、提交未知与结果查证，并证明代理无法直连数据库。
**短时依据和撤销（R-063，目标契约）**

1. 签发仍由原 API 在本人 JWT 有效、当前账号为有效学生且无强制改密、成员有效、会话与本代 range 绑定及授权检查通过时办理。签发、prepare、commit、result 和终端消费均按下述锁序核实当前授权。签发成功不预留未来访问权。
2. auth_version 为账号和对应成员关系两项非秘密授权版本 UUID 按顺序以单个短横线连接的固定 73 字符串。新建、重新加入均生成新版本。改密、禁用、角色变化或撤销账号访问资格同事务换账号版本，退班或撤销本班访问资格同事务换成员版本。恢复资格不得恢复旧版本。任何影响该访问权的变更都须覆盖相应版本更新。
3. §5.16 Cookie 保持四段载荷，代理只能从有效签名提取 B 的代次、版本、学生、沙箱和失效时间。终端票据由 API 随原行写入 generation 和 auth_version。旧格式、缺版本、跨代、主体或授权版本不一致均拒绝，重新申请凭据。代理不得自行替换过期绑定。业务 Cookie 或票据原文不进控制证据。
4. 撤销与签发、消费、查证共用以下授权锁。撤销提交后旧版本的准备、凭据、成功结果和已建立通道均丧失放行资格。停止或丢失按代封闭。既有连接失权即关闭，继续放行前无法证明当前有效也关闭。不得依赖通知必达或仅等缓存超时。
5. SM 在隔离且核实对端的控制连接上完成 §3.10 验签、调用方限制、时窗和防重。拒绝经浏览器或场景进入的控制请求。控制连接的身份及机密性无法核实时不得降级到仅凭内部网络地址信任。传输保护与业务流隔离须先独立验收。
6. 仅 SM 的隔离验证进程可生成短时依据，逻辑上独立于多角色台账。以不可预测的 evidence_id UUID 为主键，绑定来源、原请求、主体、会话、沙箱、本代、版本、作用域、验证时间、失效时刻、消费时间和结果。未消费时消费时间与结果为空，消费只可成功一次。禁止以调用者自填行、临时表、连接参数、事件、日志或任务成功代替。
7. HTTP 按上文 (caller, access_id) 唯一保存准备记录。仅同一准备对应的首份有效代理收据，经 SM 核对完整绑定、挑战、状态和时限后才产生可消费依据。保留 B、C、first、已核准状态与规范收据摘要，不存原收据。prepare、失败收据和 result 不得生成成功依据。
8. WS 先校验代理、同代授权与票据作用域，按 §2.5 独立提交一次性票据消费。仅 SM 验证同次 attach 实际成功且连接仍在时生成一次短时依据。按原票据内部关联和该次连接唯一，使用原票据和连接授权截止的较早者。失败或回滚不复原票据，断链不能复用原成功。
9. 认证 nonce 的唯一占用须独立提交，不因后续业务回滚解除。两类依据仅限本次验证链路，不能从普通 SQL 会话移入。登记可消费依据、消费和结果写入同一激活事务，回滚不得留下可再次使用的成功证明。结果查证只读已提交记录。失效立即拒用，按上文窗口清除，终端消费仍保留原票据语义。
10. 受信根是 SM 的隔离验证进程。普通 SM 数据库凭据不能直接读写隔离依据或生成受信登记上下文，函数不得相信仅凭角色名、客户端设置或裸 SQL 传入的验证结论。数据库不判断上游或终端物理成功，不持有协议密钥，不保证抵御 SM 整体失陷。不能证明验证路径与普通 SQL 隔离及同库事务一致性时禁止启用。除本次获准设计的隔离验证身份外，不得自行增加角色、秘密或存储权限补足。

**验证身份与三个独立提交点（R-066）**

- 下文及 §4 时序图中的 SM 表示模块。验证工作由模块内独立的验证进程承担，使用 §2.6.1 唯一隔离验证身份。其数据库凭据、连接池、内存和代理控制密钥不得与普通管理进程共享。严格区分数据库连接身份与现有内部消息 caller，不新增外部端点、调用方或签名协议。
- 验证进程不持 Docker socket。普通管理进程不得通过运行时控制权、共享卷、调试、日志、代连或池回收取得验证凭据、密钥或控制该进程。§1.2 原服务清单及只读挂载标记不能证明此隔离。验证者不能独立核实控制连接、原收据或同次终端真实建立，或无法排除普通进程代签及自报成功时，禁止启用。
- 验证连接禁止角色切换、跨身份复用或降级到普通 SM。验证者仅在原受信链路上核验实际结果，禁止对外提供代登记能力。数据库检查原生连接身份、授权、事务和记录绑定，不信任应用自设变量。该设计不保证验证身份或受信进程本身失陷后的真实性。
- 第一步，每条控制消息通过签名、时窗和调用方核验后独立提交 nonce 占用。冲突或占用结果未知均拒绝。重发查询使用新 nonce。后续任一步回滚均不得撤销本次防重占用。
- 第二步，HTTP 准备须独立提交后才签发 prepared，WS 按 §2.5 独立提交票据消费后才尝试建立终端。任一提交不明不得继续，确认前不持有跨外部调用的事务。实际失败不归还票据，准备和票据消费均不构成成功依据。
- 第三步，原验证进程在同一专用连接和同一事务登记短时成功依据并调用 activate_range。锁序、失效检查、事件、状态和消费的原子性按下文执行。失败全部回滚，不允许先提交登记再跨连接激活。已证明提交才放行，未知时 HTTP 仅按上文查证，WS 关闭连接且不复用原票据。

**受限激活事务（R-063、R-066）**

- 固定逻辑签名 `activate_range(evidence_id UUID) → first | already_active | denied`。只接受验证路径本事务已登记的唯一依据引用。不可传主体、目标、时间、成功标志、状态、事件内容或原始请求。未匹配、已消费、非本验证上下文均拒绝，错误不回显记录。仅由隔离验证身份调用，普通 SM 与代理不能执行。
- 目标为 SECURITY DEFINER，固定无登录、不可被运行角色继承或切换的专用所有者。限定可信只读模式，pg_catalog 在首、pg_temp 在末，完全限定对象及函数签名，不解析调用者提供的对象。所有者不拥有业务表，无超级权限、建库建角色、转授权或绕过行安全能力。
- 仅限查会话及沙箱归属、场景版本、授权状态与版本、代次、期限及操作依据所需列。仅能将本会话 status 和首次 started_at、本代 state 及其台账投影、受限依据消费和结果按固定转换写入。事件只允许下述共享入口两条固定追加。不得读取密码、答案、其他事件或修改结束原因、租约、任务、评价、归属。权限是待独立批准的最小实现边界，本版不创建角色或授予权限。
- READ COMMITTED。预读仅定位，先取会话互斥锁，再按 §3.3.6 顺序取适用的授权依据锁，再依次锁台账、本代、原操作和短时依据。读依赖共享，状态和消费排他。只读角色不得为行锁增授 UPDATE。对只读依赖采用按资源类型与主键确定的事务级共享 advisory lock，所有相关写方在同行锁前取同键排他锁。缺任一写方配合则不启用。
- 所有会话结束、激活、丢失、重建与接入路径统一先取同一会话键事务锁再取对应行锁。锁按会话、班级、账号、成员、作业、场景、沙箱、代次、操作、依据相对顺序，跳过无关项，同类按键升序。会话创建的学生锁始终在上述锁之前。只读方无权访问的资源不得借锁读取，授权版本在原授权写方同步变更。
- 先完成绑定与状态复核。需要首次事件时在最后取得 §2.5 同一事件事务锁，不预取号。每次等待后使用新语句，尤其在取得事件锁后再取 clock_timestamp()，重验身份、版本、凭据、证据新鲜性、租约、宽限、停止或丢失事实及两表状态。仅锁前有效一律拒绝。禁止跨上游操作持锁。
- 首次转换由函数执行固定条件更新并在同一事务经 §2.5 append_event 共享写入契约追加两事件，载荷从已锁定记录和依据来源导出。共享入口须提供同事务的受限调用能力，沿用校验、取锁、取号及通知语义，不单独直接写 events。不能保证两事件随状态一起提交时不得开放函数。重复合法独立入口仅消费自身依据、记结果，禁止二次追加。
- 未命中预期行数、任一校验、事件或结果写入失败均回滚整笔激活。拒绝无消费成功记录。提交结果未知按上文查证，不以函数返回值作提交证明。由隔离验证事务调用方在确认提交后按 §5.4 通知，通知缺失不触发重放。

**切换与回退顺序（R-063，仅实施前判据）**

1. 先关闭受影响的新建、接入与写入口，排空旧操作，按 §5.7.1 收权和核验外部终结。记录原约束、权限和可复核的一致基线。未知在途继续隔离并计额，不能靠重启完成切换。
2. 经另批后才可扩展可空逻辑字段和隔离存储，先禁止旧写方再回填。只有可独立证明原绑定、期限、快照及进度的存量才能转入受管代，映射唯一且可重复核对。缺证据保留旧记录并隔离，确认无残留后仅作历史，不伪造新代或来源。无证据的旧请求不重放。
3. 为现有有效授权建立新的版本，废止存量未消费票据和 Cookie。旧协议拒绝，等待所有旧重放窗口结束。验明归属、无分叉、旧退占与当前占位、历史计次和双向引用后，方可启用新写入约束。新旧路径不得并行处理同一资源。
4. 函数创建、所有者约束、撤销 PUBLIC 及其他调用权、核对最小权限与限定隔离验证身份执行须同一授权事务完成。先验隔离依据、共享事件和所有撤权写方，再验进程恢复和代理。逐项通过且另获实施及运行批准后才可开放。
5. 回退先关闭流量和新领取，撤销执行入口，排空与对账，失效旧凭据并保留防重证据至窗口结束。保留已提交事实、事件、历史和占位，不回删已用列或改写成功。不能证明旧版安全理解新数据时保持关闭，只允许兼容修复。
6. 离线分别模拟普通 SQL 假登记、换引用、伪造终端成功、重入、撤权再授权、事件锁等待过期、第二事件失败、部分迁移、旧写方复归及回退。将来用独立连接和实际业务角色证明越权不能发生、回滚无半状态、未知结果不放行。离线样本不等同于数据库权限或运行时验证。

#### 3.10.2 RangeRuntime 只读观察（R-068，US-009、US-021、M-02）

首批只核对 §5.7.1 中一个已有完整容器标识的实例。SM 内部使用 Python 标准库，不注册路由，不接通对账、访问或业务入口。仅允许进程内无副作用的合成读取，不接库、网络、文件、引擎、云服务或凭据。创建、续租、回收和恢复另行固化。

**协议与不可变值**

- `RangeRuntime` 为 Protocol。唯一方法 `async def observe(self, expected: RuntimeBinding, container_id: str, deadline_ns: int) -> Observation`。返回普通 Enum 成员，限定 MATCH、ABSENT、CONFLICT、PENDING，值分别为小写同名字符串。
- `ReadOnlyRangeRuntime(trusted_read: Callable[[ObservationQuery], Awaitable[ObservationSample | None]] | None)` 实现该协议。受控装配方仅绑定一个已核准的独立证据源。无可信来源传 None。不可由请求传入、动态选源或依据样本自称可信。该边界不防御被替换的进程内代码，禁止将未核验的原始响应直接包装为证据。
- 下表三种值使用 `@dataclass(frozen=True, slots=True, repr=False)`，字段按表顺序全部显式提供，无扩展载荷。只认声明的确切类型，拒绝子类、隐式转换及用 bool 代替整数。

| 类型 | 字段与含义 |
|---|---|
| RuntimeBinding | session_id: str、sandbox_id: str、sandbox_kind: str、student_id: str、scenario_id: str、scenario_version: int、generation: UUID。按 §5.7.1 比对完整归属。 |
| ObservationQuery | request_id: UUID、container_id: str。只给读取方这两项，不发送期望归属供其回显。 |
| ObservationSample | request_id: UUID、container_id: str、observed_ns: int、finding: str、binding: RuntimeBinding 或 None。时间取自本次实际观察。 |

- 四个业务 ID 按 §0.1，依次为 ses、sbn、usr、scn 加下划线与标准大写 ULID（首位 0–7，余 25 位限 Crockford Base32）。类型限 range、code_exec，版本限 1 至 2147483647，代次为非零 UUID。容器标识必须是单一非空不含空白或控制字符的可打印字符串，逐字核对，禁止截短、归一化或按名称猜测。
- 调用方仅可提供同一受控快照的完整绑定和精确资源标识。时间均为本进程 time.monotonic_ns() 时钟域的非负整数。deadline_ns 为本次观察的绝对截止点，不接受外部时钟，不代表租约或业务期限。

**按序判断，先拒绝无效证据**

1. 无可信来源、输入不合法或已到截止点直接返回 PENDING，不发起读取。每次有效调用生成新的 uuid4 请求号，记录开始时刻，以剩余预算限时等待一次读取。禁止重试、共享在途结果或使用缓存。读取须支持协作取消。
2. 返回后复核样本类型、请求号和目标均准确匹配，且 开始时刻 ≤ observed_ns ≤ 复核时刻 < deadline_ns。缺失、过期、未来、时钟倒退或错请求、错目标均为 PENDING。超时及普通异常统一为 PENDING，不回显或记录异常。调用方取消须传播 CancelledError，禁止把取消转成正常结果。
3. 只有来源在受控范围内完成精确、完整且无歧义的查询才可给出下表前两种 finding。权限不足、范围不明、多结果、仅有标签、缓存未命中或普通未找到响应均须返回 None 或 unknown。不得由外部输入指定分类。

| finding 与证据 | 唯一结论 |
|---|---|
| present 且有独立核实的完整合法 binding | 全部七项相同为 MATCH，任一合法字段不同为 CONFLICT。缺失、非法或不完整为 PENDING。 |
| absent 且 binding 为 None | ABSENT，仅证明本次观察时该精确资源不存在。 |
| unknown、其他值、证据矛盾或无样本 | PENDING，保持待核。 |

只输出上述枚举，不传递原始数据、标识、异常或秘密，不写日志、事件、指标或持久状态。任何结果均不能认定健康、隔离或已丢失，也不能触发准入、激活、收养、续租、清理、退占或重建，不改变尝试或配额。容器观察不证明端点和网络消失，也不证明旧执行者失去操作能力。

**离线验收**。两种类型均验有效匹配和确证不存在。逐项替换归属，区分合法冲突与畸形证据。覆盖无来源、无效输入零读取、跨请求重放、并发串答、过期及恰好到期、将来时刻、读取失败、取消、矛盾结果、仿冒类型和含敏感内容的异常。核对不可变值、每次独立请求、无额外读取或副作用。合成结果不替代 §5.8.1 实测。

#### 3.10.3 历次领取的离线证据核验（R-068，US-019、US-021）

依据 §2.4.3 的 sandbox_steps、sandbox_claims 和 §5.7.1「意图、执行与恢复」第 4、6–9 项。SM 内部标准库纯函数，限定一代已发生领取的合成快照。只核对原执行者收权和执行侧终结两项证据。与 §3.10.2 独立，观察结果不能补证。

`verify_claims(binding: RuntimeBinding, expected: tuple[ClaimRecord, ...], evidence: tuple[ClaimEvidence, ...], as_of: int) -> ClaimCheck`。ClaimCheck 为普通 Enum，仅 COMPLETE（值 complete，所列领取证据齐备）或 PENDING（值 pending，待核）。两种结果都不证明实际环境、资源释放或提交可见，不得据此执行、重领、收养、退占或换代。无 I/O、日志、时钟读取、运行器调用、状态变更或对外入口。

**受控输入**。调用方从同一合成快照独立给出预期全量领取清单和逐领取核验材料。须先确认清单完整、步骤适用、轮次与原意图对应、核验来源可信且结论绑定原领取。不得从待核材料反推清单、采信自报身份或以最新 epoch 替代历史。不能保证前置时传空清单。函数无法发现两侧共同遗漏或伪造的来源。下列核验人和执行者均为离线样本中的不透明主体标记，不定义真实身份、权限、持久列或服务商协议。

| 值类型 | 按顺序显式提供的字段 |
|---|---|
| ClaimRecord | binding: RuntimeBinding、intent_id: UUID、step: str、attempt_no: int、epoch: int、claimed_at: int、revoked_at: int 或 None、executor: UUID |
| ClaimEvidence | record: ClaimRecord、revocation_basis: str 或 None、revocation_verified_at: int 或 None、revocation_verifier: UUID 或 None、external_result: str 或 None、external_verified_at: int 或 None、external_verifier: UUID 或 None |

- 沿用 §3.10.2 不可变值、完整绑定和确切类型规则，含元组及嵌套值。所有 UUID 非零。step 为受控样本的非空可打印类别标记，不含空白，逐字核对。收权依据仅在合成样本内精确接受 stopped（已独立核实旧执行者停止）或 fenced（已独立核实旧执行者可靠失去继续发出操作的能力）。其他值一律 PENDING。此处不规定真实来源的类别或核验机制。外部结论仅在样本内以 not_executed、ended 表示已核实未执行、已终结。未知或无证据用 None。
- 时间为同一合成时间轴的非负整数微秒，as_of 为核验截止时刻。attempt_no 为 0–3，同一 intent_id 只对应一个轮号，非清理轮步骤由清单提供方限定为 0。epoch 为 1 至 9223372036854775807，未领取步骤无领取记录。

**判据**。全部满足才返回 COMPLETE。其他情况含类型错误、普通异常一律返回 PENDING，不透出输入、异常或中间结果。

1. 两份元组非空。以 (intent_id, step, attempt_no, epoch) 为键，两侧分别唯一，键集相等，逐键完整 ClaimRecord 相等且归属与入参七项全同。不能先去重或以部分字段相等替代。输入顺序无关。
2. 每条均已收回，收权依据和执行侧结论各有独立核验人及时间。两名核验标记均须不同于该领取的 executor，彼此可相同。要求 claimed_at ≤ revoked_at ≤ revocation_verified_at ≤ external_verified_at ≤ as_of。等时只表示时间精度相同，核验顺序仍由受控来源保证。
3. 同一 (intent_id, step, attempt_no) 内按 epoch 递增检查，允许不连续。存在后一领取时，前一条必须确证未执行，且 external_verified_at 不晚于后一条 claimed_at。已终结的该步该轮不得再次领取。不同组间不得按 epoch 推断先后。

**离线验收**。覆盖两种类型、跨步骤和轮次、乱序和跳号、等时边界。逐项拒绝旧领取遗漏、重复或多余、错代错绑、冲突、未收回、自证、未知、时间倒置或未来、违规重领与畸形值。单独以超时、数据库撤销领取、进程重启或锁释放作收权依据均须返回 PENDING。核对不修改输入且输出无业务内容。

#### 3.10.4 清理轮次与退避时点的离线核验（R-068、R-063，US-019、US-021）

仅核对 §2.4.3、§5.7.1 中同代、同一清理根、各轮均有已受理操作且失败已独立确认的合成历史。其他情形本项待核，不改变实际失败定义。SM 内部标准库纯函数，无 I/O、时钟读取、日志、状态变更、运行器或网络调用，不接 API、调度或恢复入口。

`check_cleanup_timing(binding: RuntimeBinding, parent_intent_id: UUID, expected: tuple[ExpectedRound, ...], evidence: tuple[RoundEvidence, ...], as_of: int) -> CleanupTiming`。

| 不可变值 | 按顺序显式提供的字段 |
|---|---|
| CleanupRound | binding: RuntimeBinding、parent_intent_id: UUID、intent_id: UUID、attempt_no: int、registered_at: int、failure_confirmed_at: int 或 None |
| ExpectedRound | record: CleanupRound、claims: tuple[ClaimRecord, ...] |
| RoundEvidence | record: CleanupRound、claims: tuple[ClaimEvidence, ...]、next_attempt_at: int 或 None |
| CleanupTiming | status: TimingStatus、remaining_us: int 或 None |

- 沿用 §3.10.2–3 完整绑定、不可变值、确切类型、非零 UUID 和同一合成时间轴的非负整数微秒。registered_at 对应子意图登记时刻，as_of 对应锁后重读快照时刻。TimingStatus 为普通 Enum，成员 PENDING、WAITING、DUE、EXHAUSTED，值为小写同名字符串。
- 受控调用方独立给出完整归属、清理根和截至 as_of 全量已登记子意图及各自全部领取，包含末轮未决登记。另给逐轮核验材料。不得从材料倒推预期、截去末轮或分步骤另算。沿用 §3.10.3 来源前置，清单或提交可见性无法确认时传空预期。两侧共同遗漏或来源伪造不能靠本函数检出。
- 预期的 failure_confirmed_at 只取原操作实际失败已独立复核并确认的数据库时刻，材料侧取对应记录。结果未知、仅登记、未确认失败或提交待核均用 None。禁止从收权、ended、COMPLETE、超时、观察、重启或通知遗漏推定失败。

**全量核验后才判时点**

1. 两侧按轮号一一匹配，输入顺序无关。各侧分别非空，轮号从 0 连续到最大登记轮号且不超过 3，不容重复、漏项或额外行。各轮子意图互异且不同于根。两侧逐轮完整 CleanupRound 一致，均与入参七项归属和根一致。逐侧先验类型再比值，不隐式转换。
2. 每轮要求 registered_at ≤ failure_confirmed_at ≤ as_of。以该轮失败确认时刻为截止点，用本代绑定和该轮两份 claims 调用 §3.10.3 的 verify_claims，必须为 COMPLETE。每条领取必须是该轮子意图和轮号，claimed_at 不早于该轮登记。各轮至少一项已独立核实为 ended。不得接收裸核验结果替代明细。等时沿用 §3.10.3 顺序前置。
3. 第 0、1、2 轮的 next_attempt_at 必须分别等于该轮 failure_confirmed_at 加 1、3、9 秒，第 3 轮必须为 None。每个后继登记时刻不早于前一轮 next_attempt_at。所有步骤、正常重试与重启对账共用这份历史，已用重试数为最大登记轮号。
4. 任一项不符、缺证（含最后一轮）、冲突或普通异常均为 PENDING。全量核验通过且末轮为 3 才为 EXHAUSTED。否则只比较末轮 next_attempt_at，as_of 更早为 WAITING，remaining_us 为两者正差。相等或更晚为 DUE，remaining_us 为 0。PENDING、EXHAUSTED 的 remaining_us 均为 None。
5. 只返回上述两字段，不带原始输入、标识、异常或动作。重复核验不重置时间，长时间中断不累计补跑。到时不授权执行或重领。耗尽不证明残留、告警、清理成功或可释放，不重开预算。§5.6–7 台账、实物、提交可见性和退占条件仍须另验。

**离线验收**。覆盖两种类型、多步骤、乱序、重启前后同一截止点及前后各一微秒、长时间中断和耗尽。拒绝清单截尾、错代错根、轮次分叉、重复子意图、反序或提前登记、末轮未知、领取错轮、仅未执行、收权或外部核验缺失或晚到、退避篡改、畸形类型与额外轮次。核验无泄漏和副作用。

#### 3.10.5 中断后逐资源证据核验（R-068、R-063、R-066，US-019、US-021）

仅核对 §2.4.3、§5.7.1、§5.8.1 中同代同一清理根、相关外部步骤均已有领取的合成快照。SM 内部标准库纯函数，复用 §3.10.3，不依赖 §3.10.4 的时间判定。无时钟读取、I/O、日志、状态变更、运行器调用或对外入口。

`verify_cleanup_evidence(binding: RuntimeBinding, parent_intent_id: UUID, expected: tuple[ResourceTarget, ...], evidence: tuple[ResourceEvidence, ...], claims: tuple[ClaimRecord, ...], claim_evidence: tuple[ClaimEvidence, ...], as_of: int) -> ResourceCheck`。

| 不可变值 | 按顺序显式提供的字段 |
|---|---|
| ResourceTarget | binding: RuntimeBinding、parent_intent_id: UUID、kind: str、applicable: bool、resource_id: str 或 None |
| ResourceEvidence | target: ResourceTarget、result: str 或 None、verified_at: int 或 None、verifier: UUID 或 None |

- 沿用 §3.10.2–3 的不可变值、确切类型、非零 UUID、完整绑定、合成主体标记和非负整数微秒。as_of 为该快照截止时刻。ResourceCheck 为普通 Enum，仅 COMPLETE（值 complete，合成证据齐备）和 PENDING（值 pending，待核）。
- 受控调用方独立确定本代绑定、清理根、三类资源的适用性与精确目标、截至 as_of 全部相关意图和步骤的历次领取。预期清单 expected 和 claims 不能从待核材料反推。按原意图关联领取，清理子意图须属本根，不能漏查可能产生迟到资源的其他操作。领取记录中没有根键，意图归属和完整性须由来源独立核对。
- 仅允许事先独立核实的合成来源。身份、归属、清单完整性或适用性不明，有未领取步骤、未决操作或无法排除其他在途副作用时，调用方须传空预期，结果待核。函数不能发现两侧共同遗漏、伪造身份或未经核实的来源。不新增身份、信任机制或物理列。

**核验顺序**。全部满足才为 COMPLETE。其他情况含缺项、冲突、类型错误及普通异常一律 PENDING。先验类型再比较，禁止隐式转换。

1. 以 binding、claims、claim_evidence、as_of 调用 verify_claims，须为 ClaimCheck.COMPLETE。不能传入裸结论、观察结果或重试状态代替逐领取证据。已终结和确证未执行均不能单独证明资源释放。
2. 两份资源元组各须恰含 container（容器）、endpoint（代理端点）、network（专属网络）各一次，无遗漏、额外或重复，顺序无关。逐类完整目标相同，各自均匹配入参七项归属和清理根。标识仅用合成不透明字符串，按 §3.10.2 容器标识规则逐字核对，不传真实端点、凭据或正文。
3. 适用项必须有精确标识和独立核实的 released。已核实不适用项必须显式给出 applicable 为 False、标识为 None 且结果为 not_applicable。空标识不证明不存在。code_exec 的专属网络只能按已核实不适用处理，不得报已回收。其余适用性不从名称或空值推断。
4. 每项均须有独立核验人和核验时刻，含不适用项。核验人不得是所列任一次领取的执行者。全部执行侧核验时刻的最大值 ≤ 每项 verified_at ≤ as_of。等时仍须由受控来源保证先核清在途操作、后复核资源。
5. 只返回枚举，不附标识、明细、异常或动作。不判定真实状态、隔离、终态提交或可用性，不得据此登记成功、重领、清理、退占、换代或重建。终态、事件、占位的一致提交和独立可见性仍须另验。

**离线验收**。覆盖两种类型、多意图、旧领取、乱序和等时边界。逐项拒绝缺失、重复、错代错根、目标替换、适用性冲突、虚报网络释放、执行者自证、在途未决、早于最后一次执行侧核验或晚于快照、仿冒类型和含敏感标记的异常。核对无泄漏、无副作用。

#### 3.10.6 终态与退占提交的离线核验（R-068、R-063，US-019–021）

限定 §4.1 的 range 心跳超时、已登记停止、三类资源均适用且正常销毁的合成历史。只核对 §5.7.1、§5.8.1 中本代退占提交的证据。其他分支本项待核。SM 内部标准库纯函数，无 I/O、日志、时钟读取、状态变更、运行器或外部调用。

`verify_release_evidence(expected: ReleaseRecord, commits: tuple[ReleaseCommit, ...], visible: ReleaseView | None, targets: tuple[ResourceTarget, ...], resources: tuple[ResourceEvidence, ...], claims: tuple[ClaimRecord, ...], claim_evidence: tuple[ClaimEvidence, ...], as_of: int) -> ReleaseCheck`。

| 不可变值 | 按顺序显式提供的字段 |
|---|---|
| DestroyedEvent | event_id: str、seq: int、event_type: str、aggregate_type: str、aggregate_id: str、session_id: str、actor_id: str 或 None、visibility: str、created_at: int、sandbox_id: str、payload_session_id: str、reason: str、network_reclaimed: bool |
| ReleaseRecord | binding: RuntimeBinding、parent_intent_id: UUID、stop_intent_id: UUID、stop_reason: str、reserved_at: int、state: str、destroyed_at: int、released_at: int、event: DestroyedEvent |
| ReleaseCommit | record: ReleaseRecord、previous_released_at: int 或 None、state_tx: UUID、slot_tx: UUID、event_tx: UUID、writer: UUID、committed_at: int |
| ReleaseView | record: ReleaseRecord、tx: UUID、reader: UUID、observed_at: int |

- 沿用 §3.10.2–3 的不可变值、确切类型、完整归属、非零 UUID 和非负整数微秒。ReleaseCheck 为普通 Enum，仅 COMPLETE（值 complete，合成证据齐备）或 PENDING（值 pending，待核）。主体和事务标记只用于合成关联，不定义真实身份、物理列或新权限。
- 受控来源独立确定 expected、原占位及首次合法停止事实，确认本代心跳超时与停止意图先于清理且无竞争原因。commits 为截至 as_of 本代全部退占提交的逐次记录，visible 为独立读者从已提交视图实际取得的同一结果。不得用任一侧反推另一侧。每条记录须能独立归属本代、原停止意图和清理根，终态、占位变更及本次应写销毁事件各唯一。
- 沿用 §3.10.5 全量性与来源前置，覆盖截至快照时刻仍可能影响该代的操作。来源不明、记录不全、事件重复、不能独立核实同一提交或存在未决副作用时须传空 commits 或 None 视图。函数不能证明真实来源、事务锁或两侧共同遗漏。

**核验顺序**。逐侧先核确切类型再比值。全部满足才为 COMPLETE，其他情况含缺项、矛盾、普通异常均为 PENDING。

1. commits 必须恰一条，previous_released_at 必须为 None。visible 必须存在。三份 ReleaseRecord 逐字段完全一致。绑定为 range，清理根与停止意图不同，stop_reason 为 heartbeat，state 为 destroyed。原占位时刻不晚于 destroyed_at 和 released_at，两者均不晚于 committed_at。
2. 以 expected 的绑定和清理根、四份原始明细及 destroyed_at 与 released_at 中较早者为截止时刻调用 §3.10.5 verify_cleanup_evidence，必须为 ResourceCheck.COMPLETE 且三个目标全部适用。不能以裸结论、通知或已受理响应替代。
3. 按 §3.8 核对原事件完整信封。event_id 按 §0.1 的 evt 前缀，seq 为正 BIGINT，事件为 sandbox.destroyed，聚合为 sandbox 与本代 sandbox_id，session_id 为本会话，visibility 为 student。actor_id 保留独立预期的原值，不推定操作人。created_at 不晚于 committed_at。末四项为原载荷的精确投影，两个 ID 分别匹配绑定，reason 为 heartbeat，network_reclaimed 必须为布尔 True。不得以 sandbox.reaped 或 sandbox.stopping 替代。
4. 终态、退占、事件三个事务标记必须与独立视图 tx 全同。reader 不得是 writer 或任一次领取的执行者。要求 committed_at ≤ observed_at ≤ as_of，等时沿用 §3.10.3 顺序前置。通知遗漏不影响已提交结果，重复读取不能另计一次退占。
5. 仅返回枚举，不附标识、输入、异常或动作。结果不证明真实提交、隔离或容量，不授权登记成功、退占、复用、重建或发事件。会话中止与评估、失败和孤儿分支另验。

**离线验收**。覆盖独立补读、时间等值、漏项、重放、跨代错根、错误原因、已退占、重复或分拆提交、事件篡改、伪造布尔、提前退占、读者自证、未提交或未来视图。核对无泄漏及无副作用。

#### 3.10.7 重启后租约与心跳的离线判定（R-068、R-063，US-009、US-020–021、M-02）

依 brief §3.2、§2.4.3、§5.7.1 和 §5.13。仅核验一个当前 range 实例的合成期限。SM 内部 Python 标准库纯函数，无时钟、日志、I/O、服务调用、状态变更或对外入口。

`check_lease(expected: LeaseOrigin, snapshot: LeaseSnapshot | None, as_of: int, mode: str, current: LeaseLimits | None) -> LeaseCheck`。LeaseCheck 为普通 Enum，成员 PENDING、WITHIN_LIMITS、TTL、HEARTBEAT，值为对应小写字符串。仅返回枚举，不含时间、标识、输入、异常或动作。

**受控输入**。按 §3.10.2 的冻结、有槽、关闭自动 repr 的数据类约定。字段按表顺序全部显式提供。每层先核实确切类型，再核值及相等性。禁止子类、隐式转换或 bool 代替整数。

| 值类型 | 字段 |
|---|---|
| LeaseLimits | lease_ttl_seconds: int、lease_max_seconds: int、heartbeat_grace_seconds: int |
| LeaseOrigin | binding: RuntimeBinding、ready_at: int、created: LeaseLimits |
| LeaseSnapshot | binding: RuntimeBinding、state: str、ready_at: int、last_heartbeat_at: int 或 None、lease_expires_at: int、effective: LeaseLimits |

- expected 由独立的本代原始记录给出，含创建配置和首次 ready 提交的 T0。snapshot 取同代最近一次已提交且与台账一致的期限及状态。重连、激活、收养和重启均不得刷新 T0。调用方先核当前代、来源和提交可见性，不能确认、出现冲突或仅有标签时传空快照 None。不得从待验快照反推 expected。
- 仅接收已认证、已提交的合法心跳或有效 WS 续租信号。此批限定每次成功续租的判定时刻与该次记入的活动时刻一致。无信号明确用 None，表示仍为初始租期。活动未知、无法与续租记录对齐或无法排除中间遗漏时传空快照。本次拟续租信号不得提前计入。
- created、effective、current 分别取创建时、最近一次生效时和本次拟续租时各自同一份完整有效配置的三键投影。来源不明或跨版本拼接时，该次材料按缺失处理。每份独立按 §5.13.1 校验秒数，TTL、上限均为 60–14400，宽限为 31–3600，宽限 ≤ TTL ≤ 上限。effective 和 current 的 TTL 只供组内校验，原 TTL 始终用 created 的值，不跨配置套用三键关联。
- 时刻均为同一合成数据库时间轴上的非负整数微秒。T 为 as_of，模拟锁后实时时刻，秒数乘 1000000 后精确比较。禁止向下取整或混入观察截止点、进程时钟和客户端时间。

**按序判定**。当前步骤所需材料缺失、畸形、矛盾或遇普通异常均返回 PENDING。

1. mode 仅限 reconcile 或 renew。两侧绑定均满足 §3.10.2，七项完全相同且类型为 range。状态限 ready、running。两侧 ready_at 相同。H 为 last_heartbeat_at，无则取 T0，要求 T0 ≤ H ≤ T。无信号时 effective 必须等于 created。
2. 验明已提交期限 E 即 lease_expires_at 等于 min(H 加原 TTL，T0 加 effective 上限)。当 H 与上限截止点相等时允许 E = H，禁止 E < H。
3. 第一阶段仅用已提交材料。若 T > E 或 T > T0 加 effective 上限，立即返回 TTL。否则若 T > H 加 effective 宽限，立即返回 HEARTBEAT。以上均不得读取 current。
4. 第一阶段未超时，reconcile 直接返回 WITHIN_LIMITS，忽略 current。仅 renew 此时要求 current 合法。沿用同一 T、T0、H，若 T > T0 加 current 上限，返回 TTL。否则若 T > H 加 current 宽限，返回 HEARTBEAT。其余返回 WITHIN_LIMITS。

**离线验收**。覆盖无信号、重启与反复核验、相等边界前后一微秒、同阶段双超、旧阶段心跳超时与新阶段上限冲突、放宽不可挽救旧超时、配置缺项及跨期变化、伪造起点或期限、未来信号、错代、类型畸形、无泄漏和无副作用。不能证明实际身份、锁、时钟、配置来源或持久化。任何结果均不授权访问、收养、激活、续租、回收或退占，不计算新到期时刻，不改变 §3.10.1 的独立失效判断。

#### 3.10.8 启动期限与重启后的原结果核验（R-068、R-063，US-002、US-009、US-019–021、M-02）

依据 brief §3.2 和本文 §2.4.3、§5.7.1、§5.13。仅在 SM 内以标准库纯函数核验当前一代 range 的合成创建意图。无时钟、文件、日志、数据库、网络、运行器或其他服务调用，不接路由、调度、事件或写入。

`check_start(expected: StartOrigin, snapshot: StartSnapshot | None, as_of: int) -> StartCheck`。StartCheck 为普通 Enum，成员 PENDING、WAITING、TIMED_OUT、READY_RECORDED、TIMEOUT_RECORDED，值为对应小写字符串。只返回枚举，不携带标识、时间、正文、异常或动作。

**值类型**。沿用 §3.10.2 不可变数据类约定，冻结、有槽且关闭自动 repr。字段按表顺序全部显式提供。对每份材料的每一层先核确切类型，再按值比对，拒绝子类、隐式转换及 bool 代替整数。

| 类型 | 字段 |
|---|---|
| StartOrigin | binding: RuntimeBinding、intent_id: UUID、operation: str、caller: UUID、request_ref: UUID、registered_at: int、start_timeout_seconds: int |
| StartRecord | origin: StartOrigin、status: str、state: str、result: str 或 None、decided_at: int 或 None、committed_at: int、tx: UUID |
| StartSnapshot | record: StartRecord、visible: StartRecord、writer: UUID、reader: UUID、observed_at: int、stop_intent_id: UUID 或 None |

- 全部 UUID 非零。caller、request_ref、writer、reader、tx 仅作合成调用方、原去重键、写方、读方、提交事务的不透明标记，不改变实际列型。operation 固定 provision。所有时刻为同一合成数据库时间轴的非负整数微秒。start_timeout_seconds 限整数 1–600，取原创建快照，不读新配置。
- expected 从独立的本代原始登记和创建快照取得。registered_at 必须与本代 provisioned_intent_at 相同。record 取原意图最近已确认的提交记录，visible 由独立读者在已提交视图取得同一记录。state 为该次提交对应的实例状态，不以其后进展覆盖原结果。不得由一侧生成另一侧。tx 和 committed_at 标记该次提交，未完成分支也必须有可核实的登记或领取提交。
- 调用方先独立核实当前代、有效调用权限、原请求与核准参数逐项等价、意图唯一、顺序及领取有效性、状态与应写事件同事务、台账投影与原结果一致。不得为此复制原请求、凭据或另采摘要。reader 须独立于执行方。仅接收无竞争停止、清理、失效或后继代次的样本，stop_intent_id 给出当前停止意图或明确无停止的 None。
- 必须能独立确认截至 as_of 的提交点。未完成分支须有锁后当前视图证明仍在启动、尚未满足就绪条件、未提交完成结果且没有提交不明的转换。已完成分支须独立核对原结果码及状态。就绪还须确认原判定时同代资源、健康、隔离和代理条件均成立，超时须确认当时仍未就绪且原因为启动超时。任一适用前置无法证实或有矛盾，传 snapshot=None。查询无结果、单个回调、通知、观察或自报状态均不足以补证。

**按序判定**。材料缺失、畸形、冲突、其他分支或普通异常均返回 PENDING，不以当前时刻改判未知或已提交的原结果。

1. 三份 origin 的完整绑定均按 §3.10.2 校验并限定 range，三份 origin 逐字段相同。两份 StartRecord 含 tx 在内逐字段相同，writer 与 reader 不同，stop_intent_id 必须为空。要求 registered_at ≤ committed_at ≤ observed_at ≤ as_of。时刻相等须已确认先后次序。D = registered_at + start_timeout_seconds × 1000000。排队、重启、重放、部分完成和切换进程均不重置 D。
2. status 为 completed 时，必须满足 registered_at ≤ decided_at ≤ committed_at。decided_at 为原锁后数据库判定时刻，不用到达、提交、可见或本次读取时间替代。仅接受下表两种精确组合。结果一经提交，只核验原记录，跨过 D 才提交或读到不改变原判定。
3. status 为 registered 或 claimed 时，仅接受 state 为 provisioning、result 与 decided_at 均为 None、observed_at 等于 as_of 的已确认未完成快照。as_of < D 返回 WAITING，as_of ≥ D 返回 TIMED_OUT。两者均不表示完成结果已提交。结果待核或已失效不进入本分支。

| 已完成记录的 state | result（仅本核验的原结果投影） | 原判定 | 返回 |
|---|---|---|---|
| ready | ready | decided_at < D | READY_RECORDED |
| failed | SANDBOX_START_TIMEOUT | decided_at ≥ D | TIMEOUT_RECORDED |

**离线验收**。覆盖等值和前后一微秒、锁等待跨界、提交或独立可见跨界、重复重启、起点或配置漂移、错意图与错代、停止冲突、迟到、未知提交、混合记录、自证、畸形输入、无泄漏和无副作用。核验不能证明实际权限、锁、持久化或来源真实，不授权执行、重领、激活、收养、回收、退占或换代。旧执行者收权、逐步确证未执行及实物对账仍按 §5.7.1 另验。

#### 3.10.9 中断后原创建步骤的离线核验（R-068、R-063，US-009、US-019–021、M-02）

依据 §5.7.1，仅限当前 range 原 provision 的单一容器创建步骤，已有独立确认、精确且不可复用的容器标识。SM 内部标准库，仅使用进程内合成读取，不持锁等待，不接路由、调度、引擎、文件、实库、网络、云服务、事件或写入。

`ProvisionRecovery(runtime: ReadOnlyRangeRuntime, reread: Callable[[UUID], Awaitable[ProvisionView | None]] | None)`。唯一核验方法 `async def check(self, expected: StartOrigin, container_id: str, before: ProvisionView | None, deadline_ns: int) -> ProvisionCheck`。ProvisionCheck 为普通 Enum，仅 PENDING、NOT_EXECUTED_ABSENT、ENDED_MATCH，值为小写同名字符串。

**受控来源与数据**

- ProvisionView 沿用 §3.10.2 冻结、有槽、关闭自动 repr 的数据类，按序显式提供 read_id: UUID、container_id: str、start: StartSnapshot、claims: tuple[ClaimRecord, ...]、evidence: tuple[ClaimEvidence, ...]、as_of: int。read_id 为本次读取的非零请求号。其余类型复用 §3.10.2–3、§3.10.8。各层先核确切类型再比值，不接受子类、隐式转换或 bool 代替整数。
- 装配方固定绑定 §3.10.2 的独立观察源及本操作的独立当前视图读取方，二者均不得由请求指定、由失联执行者提供或靠材料自证。expected、目标标识及 before 分别从可信原登记、独立资源绑定及本次锁后当前视图取得。标识未分配、可能复用或另有未核目标时传 before=None，禁止凭名称、标签或单次空清单补证。
- 每次视图均须满足 §3.10.8 全部来源前置。另须独立核实该步和目标唯一对应、全量领取无遗漏、原步骤无未决外部动作、期限和原操作权限仍可核。清单不能从待核明细生成。观察后读取方须重新检查上述条件及等待期间无停止、换代、失权、重领、目标漂移或其他冲突。无法确认时返回 None。单靠两端值相同不能证明中间未变。
- 数据库时刻沿用非负整数微秒。as_of 取各次合成锁后核查时刻，等时须由受控来源证明先后。deadline_ns 为本次观察和回读共用的本进程绝对单调纳秒截止点，沿用 §3.10.2。两个时间域只按调用次序衔接，禁止互换、比较或以单调时间推算启动期限。

**每份视图均按下列顺序核验**

1. read_id 合法，container_id 符合 §3.10.2 且与独立目标逐字一致。调用 `check_start(expected, start, as_of)` 必须为 WAITING，且 start.record.status 为 claimed。仅已登记、已完成、已超时或提交不明均不进入后续步骤。
2. 调用 `verify_claims(expected.binding, claims, evidence, as_of)` 必须为 COMPLETE。每条均对应 expected.intent_id，step 固定为合成标记 container，attempt_no 为 0，claimed_at 不早于原 registered_at。start.reader 不得是任一领取的 executor。
3. 仅限 start.record 为本步骤末次领取的原提交，按最大 epoch 确定末次，要求该次 claimed_at ≤ start.record.committed_at ≤ 该次 revoked_at。沿用 §3.10.3 的逐次收权、独立终结和再次领取顺序，不要求 epoch 连续，不以输入顺序或最后一条代替全量历史。

**调用顺序与结论**

1. runtime 必须是确切的 ReadOnlyRangeRuntime，reread 必须可调用，deadline_ns 为非负整数。先验 before，前置不符不观察也不回读。通过后仅调用一次 `runtime.observe(expected.binding, container_id, deadline_ns)`，由其按 §3.10.2 生成新请求、核原始样本。不得接收外传观察结论、重试、缓存或共享在途读取。
2. 仅下表候选组合进入回读。观察返回后才新生成一次非零 uuid4，须与 before.read_id 不同。只把这个新请求号交给 reread，按剩余预算限时等待一次，不传原视图、预期或观察结果供回显。回读前后取 time.monotonic_ns()，要求 0 ≤ 回读前 ≤ 回读后 < deadline_ns，预算不足不读取。来源须支持协作取消。
3. 回读须在收到新请求后重新读取独立已提交视图。返回的 read_id 必须精确匹配新请求号。拒绝复用 before 及其中的 start、record、visible 对象。两次视图各自的 record 与 visible 也不得为同一对象。禁止预传、复制旧视图改时间或换请求号充当新读。请求关联与对象检查不能识别受控来源本身造假。
4. 对回读视图重做上述全部检查。as_of 不得倒退。除 read_id、as_of 及 start.observed_at 外，全部事实必须一致，包括原事务、读写方与标识。两份清单和两份明细分别按 epoch 逐项完整比对，顺序无关。所有条件均满足才按下表返回。

| 全量领取的 external_result | 本次精确观察 | 两次视图核实后的结论 |
|---|---|---|
| 每次均 not_executed | ABSENT | NOT_EXECUTED_ABSENT |
| 末次 ended，此前全部 not_executed | MATCH | ENDED_MATCH |

其他情况含 ended 与 ABSENT、全部未执行却匹配、归属冲突、未知、矛盾、缺证、超时或普通异常一律 PENDING。传播调用方取消。仅返回枚举，不泄漏或记录标识、正文、凭据、摘要或异常。结果只描述所列原步骤及一次目标观察，不证明端点、网络、真实执行或隔离，不授权重领、重试、创建、收养、激活、续租、清理、退占或换代。

**离线验收**。覆盖两种候选、空清单、漏早期领取、跨意图和代次、自证、乱序、等时、时钟域混用、前置失败零读取、观察及回读次数、旧请求与旧对象、回读跨启动期限、等待期间事实变化、取消及无泄漏。

#### 3.10.10 重启后原状态与停止竞争的离线核验（R-068、R-062、R-063，US-009、US-019–021、M-02）

依据 §3.10.1、§5.6、§5.7.1。仅核验达到过 ready 的一代 range 实例，区分重启前的最后状态与锁后所见事实。SM 内部标准库纯函数，不读时钟、文件、服务、存储或运行器，不接路由、调度、事件、日志或写入。

`check_restart(expected: RestartOrigin, snapshot: RestartSnapshot | None, as_of: int) -> RestartCheck`。RestartCheck 为普通 Enum，成员 PENDING、STOP_RECORDED、SAME_READY、SAME_RUNNING、TTL、HEARTBEAT，值为小写同名字符串。仅返回枚举，不携带输入、标识、原因原文、异常或动作。

**不可变输入**。沿用 §3.10.2 和 §3.10.7 的冻结、有槽、关闭自动 repr 的数据类约定。各字段按表顺序显式提供。逐层先核确切类型再比值，不接受子类、隐式转换或 bool 代替整数。

| 类型 | 字段 |
|---|---|
| RestartOrigin | lease: LeaseOrigin、state: str、session_status: str、committed_at: int |
| RestartRecord | original: RestartOrigin、lease: LeaseSnapshot 或 None、session_status: str 或 None、stop_intent_id: UUID 或 None、stop_reason: str 或 None、tx: UUID、committed_at: int |
| RestartSnapshot | record: RestartRecord、visible: RestartRecord、writer: UUID、reader: UUID、observed_at: int |

- 时刻均为同一合成数据库时间轴的非负整数微秒。UUID 均非零，tx、writer、reader 为合成事务、写方和独立读方标记。复用 §3.10.7 的 LeaseOrigin、LeaseSnapshot、配置范围和来源约束。限制与宽限仍按整秒给出。
- expected 独立取自本代不可变归属、首次 ready 的 T0、创建时原配置及重启前最后已提交的沙箱和会话状态对，committed_at 是该状态对的提交时刻。running 须有 §3.10.1 成对激活的原提交依据。不得以启动成功记录、心跳、资源存在或旧扫描反推状态对。
- record 从等待结束、取得所需锁后以新语句核实的当前事实取得。visible 为独立读者对同一事实的已提交视图。original 分别核对同代历史，不能由 expected 或另一侧复制。tx 与外层 committed_at 标记本分支核验的原提交，禁止用进程重启时刻、通知或读取时间替代。
- 受控来源须独立核实本代唯一、历史完整、台账与本代及会话一致、相应事件同事务、身份与查询权限有效。停止分支须能确证首个合法提交的停止意图及其固定原因至今未变。无停止分支须另证现行授权、占位、实物唯一归属、健康、代理及隔离均有效，无结束、停止、清理、已确认丢失、未决副作用或竞争提交。
- 来源须保证独立视图覆盖截至本次锁后判定的全部相关提交，不能以两份相同材料、自报成功、未查到记录或单次观察代替。适用前置缺证、提交不明、来源过期或存在矛盾时传 snapshot=None。禁止以旧扫描时间、旧期限或旧超时结论作为判定输入。

**按序核验**。缺项、错型、矛盾、其他组合或普通异常均为 PENDING。

1. 三份 RestartOrigin 逐字段全同。绑定符合 §3.10.2 且为 range，创建配置符合 §3.10.7。原状态对仅接受 ready/provisioning 或 running/active。record 与 visible 须为不同对象且含 tx 在内逐字段全同，reader 与 writer 不同。要求 T0 ≤ expected.committed_at ≤ record.committed_at ≤ observed_at = as_of。等时须有独立先后依据。
2. 停止优先。已停止分支只投影本代首个合法停止提交，stop_intent_id 和 stop_reason 均有值，原因是原样非空、可打印且不含空白的受控类别标记。此时外层 lease 和 session_status 均为 None，表示不投影当前租约和会话状态，不要求实例仍处于 ready 或 running。返回 STOP_RECORDED，不重算超时，不以迟到结果覆盖首因。部分停止字段或混入活动投影均待核。
3. 仅当两个停止字段均为 None，要求外层 lease 与 session_status 均有值。lease.state 和 session_status 必须分别等于原状态对，不能把跨状态变化当作恢复。外层提交标记对应最近确定当前状态对及生效期限的提交。若有合法活动时刻，须不晚于该提交。
4. 调用 `check_lease(expected.lease, record.lease, as_of, "reconcile", None)`。先提交的续租必须体现在当前投影，即使旧扫描已判超时也按新视图重算。WITHIN_LIMITS 按原状态分别返回 SAME_READY 或 SAME_RUNNING。TTL、HEARTBEAT 各返回同名枚举，均不代表已提交停止。其余返回 PENDING。

**离线验收**。覆盖两种状态对、交叉错配、错代和起点漂移、旧扫描与新续租、停止竞争、晚到双超、微秒边界、重复重启、错事务、自证、缺项、畸形值、无泄漏和无副作用。结果不证明真实锁、提交、资源状态或访问资格，不授权收养、恢复、激活、续租、清理、退占或重放。不得刷新 T0、租期、活动时间或尝试次数。历史续租结果的重放核验见 §3.10.11。

#### 3.10.11 同一续租意图的历史结果核验（R-068、R-062、R-063，US-009、US-019–021、M-02）

依据 §2.4.3、§3.8、§5.7.1、§5.13。仅核验同代 range 一次已成功提交且本次仍获准回读的原续租结果。SM 内部标准库纯函数，无时钟、I/O、日志、服务调用或写入，不注册到路由、任务或事件入口。

`verify_renewal_replay(expected: RenewalRecord, commits: tuple[RenewalCommit, ...], visible: RenewalView | None, as_of: int) -> RenewalCheck`。RenewalCheck 为普通 Enum，仅 RECORDED、PENDING，值为小写同名字符串。只返回枚举，不携带结果内容、标识、时间、异常或动作。

**合成证据**。复用 §3.10.2 的冻结、有槽、关闭自动 repr 的数据类约定和 §3.10.7 的租约值类型。字段按表顺序显式提供。各侧逐层先核确切类型再比值，含元组及嵌套值，拒绝子类、隐式转换和 bool 代替整数。

| 类型 | 字段 |
|---|---|
| RenewedEvent | event_id: str、seq: int、event_type: str、aggregate_type: str、aggregate_id: str、session_id: str、actor_id: str 或 None、visibility: str、created_at: int、sandbox_id: str、lease_expires_at: int |
| RenewalRecord | origin: LeaseOrigin、intent_id: UUID、operation: str、caller: UUID、request_ref: UUID、registered_at: int、before: LeaseSnapshot、decided_at: int、limits: LeaseLimits、effective_student_limit: int、effective_host_limit: int、after: LeaseSnapshot、events: tuple[RenewedEvent, ...] |
| RenewalCommit | record: RenewalRecord、intent_tx: UUID、lease_tx: UUID、event_tx: UUID、writer: UUID、committed_at: int |
| RenewalView | record: RenewalRecord、tx: UUID、reader: UUID、observed_at: int |

- 所有 UUID 非零。caller、request_ref、事务和读写方仅为合成关联标记。时间沿用 §3.10.7 的同一合成数据库时间轴，均为非负整数微秒。续租事件最后两项精确投影 §3.8 原载荷，原到期字符串由受控来源按 UTC 无损映射到该时间轴，不改变原事件类型或格式。
- 调用方先复核本次回读权限、已认证调用者、原请求去重标识、操作、完整归属与原意图唯一对应，核准参数逐项等价。不得保存原请求、凭据、正文或另采摘要。原判定须具备原权限、无竞争停止且符合当时配额。仅接受确证已完成且成功的原结果，原结果状态与到期须分别等于同次台账投影 after 的 state 与 lease_expires_at。
- expected 取自独立核准的原意图、原锁后判定前材料、当次配置及应有结果和事件。commits 按次列出截至 as_of 该意图的全部提交。visible 由独立读者从已提交历史取得，不能以当前台账、通知或重放响应替代。三侧不得相互反推。来源须覆盖所有适用记录，能将每个事务标记及唯一事件独立归属于原意图和代次。
- before 是原判定前最后已提交租期，limits 与两项配额取原判定当次同一有效配置，after 是该次提交的活动与租期投影。前后均满足 §3.10.7 来源前置，限已核活动时刻等于原续租判定时刻的样本。更晚的合法续租或状态进展不得替代原记录。失权、错序、迟到写回、提交未知、来源矛盾、缺证或不能排除遗漏时传空 commits 或 visible=None。

**按序核验**。全部满足才返回 RECORDED。其他情形含普通异常均为 PENDING。

1. commits 恰一项，visible 必须存在。三份 RenewalRecord 为不同对象，字段值全部一致。operation 固定 renew。intent_tx、lease_tx、event_tx 分别来自原意图成功结果、活动与期限更新、续租事件，三者与 visible.tx 全同。writer 与 reader 不同。
2. 要求 origin.ready_at ≤ registered_at ≤ decided_at ≤ committed_at ≤ observed_at ≤ as_of，等时须独立证明先后。T 为原锁后数据库判定时刻 decided_at。effective_student_limit 为 1–100，effective_host_limit 为 1–1000，前者不超过后者。
3. 调用 `check_lease(origin, before, T, "renew", limits)` 必须为 WITHIN_LIMITS。保留原两阶段次序、同阶段双超优先级与等值规则。禁止用本次核查时刻、后来配置或新活动挽救原超时。
4. after.state 等于 before.state，after.last_heartbeat_at 等于 T，after.effective 等于 limits。调用 `check_lease(origin, after, T, "reconcile", None)` 必须为 WITHIN_LIMITS，核对同代原 T0 及到期等于 min(T 加创建 TTL，T0 加 limits 上限)。不得累加剩余时间或以 extension_seconds 改写。
5. events 恰一项。event_id 按 §0.1 的 evt 前缀，seq 为正 BIGINT，event_type 为 sandbox.renewed，aggregate_type 为 sandbox，visibility 为 student。aggregate_id、载荷 sandbox_id 和 session_id 分别匹配原绑定，actor_id 保留独立预期的原值，非空时按 §0.1 的 usr 前缀。created_at 不晚于 committed_at，不得替代 T。载荷到期与 after.lease_expires_at 完全一致。

**离线验收**。覆盖 ready 与 running、微秒边界、旧阶段超时、新上限和宽限生效、配额错配、原期限后回读、后续进展、异载错代、缺失和重复、错事务、事件漂移、独立读者、畸形值及无泄漏。回读不刷新任何时间，不重发事件。结果不证明真实提交、现时可用或有权执行，不授予访问、重放、续租或收养资格。

#### 3.10.12 续租历史与锁后最新租期联验（R-068、R-062、R-063，US-009、US-019–021、M-02）

依据 §2.5、§3.8 和 §5.7.1。仅核验同一 range 代次、同一原状态对下，重启核查等待期间已有一笔或多笔成功续租的合成历史。SM 内部标准库纯函数，无时钟、I/O、日志、外部调用或写入，不接路由、调度或事件入口。

`check_renewal_chain(expected: RestartOrigin, snapshot: RestartSnapshot | None, history: RenewalHistory | None, as_of: int) -> RestartCheck`。复用 §3.10.10 的枚举和输入。旧扫描只定位，不传入旧超时结论，不按等待前的时间判定现态。

**不可变输入**。沿用 §3.10.2、§3.10.7、§3.10.10–11 的值类型约束。新增数据类冻结、有槽、关闭自动 repr。按顺序显式提供字段。含元组及嵌套值逐层先核确切类型后比值，不接受子类、隐式转换或 bool 代替整数。

| 类型 | 字段 |
|---|---|
| RenewalBase | lease: LeaseSnapshot、tx: UUID、committed_at: int |
| RenewalEvidence | commits: tuple[RenewalCommit, ...]、visible: RenewalView 或 None |
| RenewalHistory | base: RenewalBase、planned: tuple[RenewalRecord, ...]、entries: tuple[RenewalEvidence, ...] |

- base 独立取自本次等待前最后确定原状态对与生效租期的提交，tx 是该提交的非零事务标记。须从首次 ready 固定的 T0、创建快照和本代历史核准起点，确认此前代次、归属、状态转换及历次续租完整有效。不得从首笔 before、旧扫描或末笔倒推起点，不得为绕过缺项而后移起点。
- planned 是从独立核准的意图、判定前材料、配置及事件依据确定的有序预期全集。entries 是逐笔实际提交与独立已提交视图。两侧均按本代锁内串行提交顺序覆盖 base 之后至 as_of 的全部成功续租，不含 base 本身。不得由一侧生成另一侧，不把单次重放、重复读取或通知计成新提交。
- 来源须独立满足 §3.10.10 的锁后当前视图前置及 §3.10.11 的逐笔来源、回读权限和原参数等价前置，核实区间边界、无跨界复用、无状态对变化、遗漏、未决提交或其他改变当前投影的操作。共同遗漏无法靠两边相同、租期连续或序号连续排除。无法证明历史前置时传 history=None，无法证明锁后状态时传 snapshot=None。
- 所有时刻为同一合成数据库时间轴的非负整数微秒。等时仅表示精度相同，必须另有独立的串行先后依据。不得用请求登记、观察或事件时间替代锁后判定或提交顺序。

**按序核验**

1. 先调用 `check_restart(expected, snapshot, as_of)`。若为 STOP_RECORDED 或 PENDING，立即原样返回，不读取 history。已合法提交的首个停止事实不被旧扫描、历史缺项或较晚超时覆盖。其余结果留待联验，不能仅凭当前两份视图相同认可期限。
2. history 必须存在。planned 与 entries 均非空、等长。逐位置以 `verify_renewal_replay(planned[i], entries[i].commits, entries[i].visible, as_of)` 核验，全部必须为 RECORDED。不得先排序、去重、截尾、拼接或只查末笔。
3. 每笔 origin 完全等于 expected.lease，before 和 after 的 state 均为 expected.state。要求 expected.lease.ready_at ≤ expected.committed_at ≤ base.committed_at ≤ 首笔 decided_at，起点已有活动时刻不得晚于 base.committed_at。用 `check_lease(expected.lease, base.lease, planned[0].decided_at, "reconcile", None)` 核准起点为 WITHIN_LIMITS。base.lease 必须与首笔 before 逐字段相同。
4. 每笔 after 与下一笔 before 完整相同，前一 committed_at ≤ 下一 decided_at。各笔 intent_id、(caller, operation, request_ref)、事务标记、事件 event_id 各自唯一，事务不得复用 base.tx。逐笔唯一的 sandbox.renewed 事件 seq 严格递增，允许跳号。不得因时刻相等而接受分叉或倒序。
5. 末笔 after 必须与 snapshot.record.lease 完全相同。末笔提交的 lease_tx、writer、committed_at 分别等于 snapshot.record.tx、snapshot.writer、snapshot.record.committed_at。所有关联成立才返回第 1 步的原判定，包括 TTL 和 HEARTBEAT。此前续租成功不能证明当前未超时。

除第 1 步明确的早停外，缺项、畸形、错配、未知或普通异常均返回 PENDING。只返回枚举，不附输入、标识、异常或动作。不得更新状态、刷新期限、发事件或据此收养、访问、续租、重试、回收或退占。

**离线验收**。覆盖单笔及多笔、合法停止、旧超时新有效、当前仍超时、微秒等值、起点漂移、错代、漏项、分叉、倒序、重复键、事件跳号与复用、旧投影和错事务、畸形值、无泄漏和无副作用。

#### 3.10.13 多种停止原因竞争与首笔核验（R-068、R-062、R-063，US-009、US-019–021、M-02）

依据 §2.4.3、§5.7.1–2。仅核验曾达到 ready 的同一 range 代次，确认首次合法停止提交的原因至今未变。SM 内部标准库纯函数，仅使用合成证据，无时钟、I/O、日志、外部调用或写入，不接路由、调度或事件入口。

`check_stop_evidence(expected: RestartOrigin, snapshot: RestartSnapshot | None, history: StopHistory | None, as_of: int) -> RestartCheck`。复用 §3.10.10，仅返回 STOP_RECORDED 或 PENDING。

**不可变输入**。沿用 §3.10.10。StopHistory 为冻结、有槽、关闭自动 repr 的数据类。按表序显式提供字段。元组及嵌套值逐层先核确切类型再比值，不接受子类、隐式转换或 bool 代替整数。

| 类型 | 字段 |
|---|---|
| StopHistory | commits: tuple[RestartSnapshot, ...]、rereads: tuple[RestartSnapshot, ...] |

- expected 取本代独立核准的重启前原状态对及归属。commits 按锁内串行提交顺序逐笔列出截至 as_of 的本代停止提交全集，每笔取原提交及其独立可见证据。不得由后续投影反推原笔，不得按原因、请求到达或回调时间重排。原笔重放回读和已确证未提交的迟到请求均不计作新提交。
- rereads 为原笔首次独立可见之后、本次锁后核查之前的零或多次中间回读，按实际观察顺序列全。snapshot 是本次锁后新语句取得的当前事实及独立可见视图。各份均投影原停止事务及其写方，各次读方可以相同，但须独立于原写方。不得从另一份复制或仅凭对象不同认定来源独立。
- 受控来源须逐份满足 §3.10.10，独立核实首笔操作合法、原绑定完整、台账与会话及应写事件一致、回读获准，排除先行结束、丢失、未决交接及遗漏。共同遗漏不能由本项发现。所有时刻为同一合成数据库时间轴的非负整数微秒，等时须另证串行顺序。提交不明、历史不全或顺序无据时传 history=None，当前来源不可信时传 snapshot=None。

**按序核验**

1. history 和 snapshot 均须存在，commits 恰一笔。即使同因、同刻或内容相同，第二笔提交也须待核，不合并、不去重。
2. 依次核对原笔、各次中间回读及当前份。全部 record 与 visible 在份内和跨份均须为互不复用的 RestartRecord 对象。每条记录的 lease 和 session_status 均须先确认为 None，发现活动投影立即待核，不进入租期计算。
3. 每份以 `check_restart(expected, item, item.observed_at)` 核验，均须为 STOP_RECORDED。各份 observed_at 非递减，当前份 observed_at 等于 as_of。各份 writer 与原笔相同，record 与原笔逐字段全同，含完整原状态、stop_intent_id、stop_reason、tx 及 committed_at。不得用回读时刻替代原提交时刻。
4. 全部成立才返回 STOP_RECORDED。缺项、错型、矛盾、未知或普通异常均为 PENDING。不得重算超时、变更首因或回退到活动分支。结果不附输入、标识、原文或异常，不授予访问、激活、续租、收养、清理、重试或退占权限。

**离线验收**。覆盖两种原状态对、零次与多次回读、同刻与倒序、迟到双超、重复提交、错代、错事务、中途或当前双侧漂移、活动回退、跨份自证、畸形输入、无泄漏和无副作用。

#### 3.10.14 首笔停止与退占联验（R-073、R-068、R-063，US-009、US-019–021、M-02）

仅供 Sandbox Manager 进程内离线核验同代 range、无竞争的心跳超时停止。纯函数，无 I/O、日志或接线。

`verify_stopped_release(origin: RestartOrigin, snapshot: RestartSnapshot | None, history: StopHistory | None, expected: ReleaseRecord, commits: tuple[ReleaseCommit, ...], visible: ReleaseView | None, targets: tuple[ResourceTarget, ...], resources: tuple[ResourceEvidence, ...], claims: tuple[ClaimRecord, ...], claim_evidence: tuple[ClaimEvidence, ...], as_of: int) -> ReleaseCheck`。

**来源前置**。沿用 §3.10.5–6、10、13 的不可变输入和独立来源要求。受控调用方须独立确定原占位、首笔停止、停止意图与清理根的归属关系，确认无竞争且停止提交先于清理起点。不得从待核结果反推预期。归属、顺序（含等时先后）、全量性或在途副作用未核清时传 None 视图。允许创建领取早于停止，不以全部领取的最早时刻推定清理起点。

**核验顺序**。同一合成数据库时间轴，先核确切类型再比值。

1. 依次调用 `check_stop_evidence(origin, snapshot, history, as_of)` 和 `verify_release_evidence(expected, commits, visible, targets, resources, claims, claim_evidence, as_of)`，分别须为 RestartCheck.STOP_RECORDED 和 ReleaseCheck.COMPLETE。任一不满足即返回 PENDING。
2. 取首笔投影 `s = snapshot.record`。origin.lease.binding 与 expected.binding 七项逐字段相同，s.stop_intent_id 与 expected.stop_intent_id 相同，双方 stop_reason 均为 heartbeat。s.tx 必须不同于 commits[0].state_tx。
3. 要求 expected.reserved_at ≤ origin.lease.ready_at ≤ origin.committed_at ≤ s.committed_at。对 resources 中每一项，s.committed_at ≤ verified_at ≤ min(expected.destroyed_at, expected.released_at)。另须 s.committed_at ≤ expected.event.created_at。回读时刻不能代替首笔提交时刻。
4. 全部满足才返回 ReleaseCheck.COMPLETE。缺项、矛盾、未知或普通异常均返回 ReleaseCheck.PENDING。仅返回枚举，不证明真实来源、清理或提交，不授予清理、退占、重建或发事件权限。

**离线验收**。用两侧单独通过的样本核对跨代、错意图、错首因、事务复用和时序倒置，保留早期创建领取与迟到回读的合法恢复。

#### 3.10.15 原版本代理端口与目标离线核验（v1.57，R-100，M-02、US-019、US-021）

仅限 Sandbox Manager 内部模块 `proxy_port_evidence`。标准库同步纯函数 `check_proxy_port(origin: ProxyOrigin | None, candidate: ProxyTarget | None) -> ProxyCheck`。仅消费进程内合成值，无 I/O、日志、状态变更或代理接线。§2.7.1 只核声明结构，本节不更改场景注册、发布或 §3.10.1 的授权规则。

各值沿用 §3.10.2 的冻结数据类约束，按表序显式提供全部字段。复用 RuntimeBinding。

| 类型 | 字段 |
|---|---|
| DeclaredPort | name: str、container_port: int、protocol: str、proxy: bool |
| ProxyOrigin | binding: RuntimeBinding、container_id: str、kind: str、declared_count: int、ports: tuple[DeclaredPort, ...] |
| ProxyTarget | binding: RuntimeBinding、container_id: str、port: int |

**来源**。受控装配方按原登记的场景 ID、原版本锁定同一份已核结构的合成快照。kind 取 scenario.kind，declared_count 取投影前 runtime.ports 原始条数，ports 按原序逐项完整投影，含 proxy=false 项。不得筛选、去重、从投影反算条数、换版本或由候选指定原登记。候选来自独立合成目标，不可回显预期。来源、绑定、完整性或目标唯一性不明时相应输入传 None。条数相等本身不能证明完整性。

1. 逐层先核确切类型再比值，拒绝子类、强转和布尔代整数。双方七项绑定与完整容器标识按 §3.10.2 校验后逐项相同，禁止截短、改写或按名称推断。仅核 web_attack 且 sandbox_kind 为 range。
2. 原始条数为正且等于元组长度。逐项按 §2.7 核对四字段，协议限 tcp，声明和候选端口均为 1–65535。任何重名、重复端口号或冲突均拒绝。必须恰有一项 proxy=true，且其 container_port 等于候选端口。不得从健康检查或其他版本补选。
3. ProxyCheck 为普通 Enum，仅 REJECTED 和 PENDING，值为小写同名字符串。缺项、歧义、不符或普通异常均只返回 REJECTED，全部一致仅返回 PENDING。两者均不证明身份、可达性、隔离或真实来源，不允许转发、激活、续租、回收或退占。

#### 3.10.16 文件保护声明离线核验（v1.59，R-103 A1、R-102，M-02、US-018–019）

仅 Sandbox Manager 内部模块 `file_protection` 的标准库同步纯函数 `check_file_protection(origin: FilePlan | None, candidate: FilePlan | None) -> FileCheck`。只核进程内无害合成声明，不接收秘密、种子值、注入值或文件内容。无文件访问、路径解析、执行、接线、日志或状态变更。

沿用 §3.10.2 的冻结数据类和 RuntimeBinding。按表序显式提供全部字段，无扩展载荷。

| 类型 | 字段 |
|---|---|
| DeclaredFile | flag_id: str、path: str、owner: str、group: str、mode: str |
| FilePlan | binding: RuntimeBinding、kind: str、entrypoint_user: str、runtime_user: str、player_user: str、declared_count: int、files: tuple[DeclaredFile, ...] |

**来源**。受控装配方按原登记场景 ID 与原版本固定已核结构的同一合成快照，取场景种类、三项身份及 runtime.flag_files 未筛选的原始条数和全量原序投影。独立取得本代候选的对应声明，不从候选反推原登记或由原登记代填候选。不得去重、从投影反算条数或从 public.flags、hidden 推定文件。来源、归属、完整性或引导分支未核清时对应输入传 None。

1. 两侧逐层先核确切类型再比较，拒绝子类、强转与布尔代整数。仅 web_attack、range。按 §3.10.2 核七项绑定含代次。两侧绑定、种类、三项身份、条数与逐项五字段均须一致。各自条数为非负整数且等于元组长度。
2. 仅核 §5.17.1 的两种声明。应用与学生分别为 app、player。需入口写入文件时 entrypoint_user 为 root，仅限引导。无文件且无需 root 引导时为 app。双方已确认的空清单可核后一分支；缺清单不得按空处理。不要求与公开 flags 一一对应。
3. 每个 flag_id 必须是单个非空可打印文件名段，不含空白、正反斜线或 `flag{`，不得为 `.` 或 `..`。path 逐字等于 `/run/cyberlab/flags/` 拼接原 flag_id，不解码、不归一化。owner、group、mode 固定为 root、root、0400 三个字符串。重复标识或路径、增删、替换及改指均拒绝。
4. FileCheck 为普通 Enum，仅 REJECTED、PENDING，值为小写同名字符串。任一缺证、不符或普通异常只返回 REJECTED。全部一致仅返回 PENDING。不回传输入或异常，不证明实际目录、文件权限、降权或隔离，不赋予布设或放行资格。

**旧例与随机化**。按 R-102，§2.8 旧版镜像路径与固定最终位置冲突的声明在布设前拒绝，不静默改写已登记版本。保留 brief §3.3 学生实例随机化要求。§2.8 的 flag_path_suffix 不得改写最终位置，无法确定两者相容时传 None。本项不设计随机化映射，不修改 §2.7.1 或注册、发布规则。

#### 3.10.17 原版本镜像与创建限额离线核验（v1.60，R-103 A2、R-102，M-02、US-018–019）

仅 Sandbox Manager 内部模块 `provision_limits`。标准库同步纯函数 `check_provision_limits(registration: ImageRegistration | None, snapshot: ProvisionLimits | None, candidate: ProvisionLimits | None) -> ProvisionLimitsCheck`。仅核进程内合成声明，无 I/O、日志、取件、执行、接线或状态变更。

沿用 §3.10.2 冻结数据类和 RuntimeBinding，按表序显式提供全部字段。Decimal 指标准库 decimal.Decimal。投影不增加物理列、配置键或外部协议。

| 类型 | 字段 |
|---|---|
| ImageRegistration | binding: RuntimeBinding、kind: str、image_ref: str |
| ProvisionLimits | binding: RuntimeBinding、image_ref: str、cpu_cores: int 或 Decimal、memory_mb: int、pids_limit: int |

**来源前置**。受控装配方分别提供三项。registration 按独立原登记的七项归属定位原场景 ID 与原版本，取该版本种类和依 brief Q-10 独立核准的固定镜像摘要。snapshot 仅投影 §2.4.3、§5.7.1 本代创建意图唯一锁定的原镜像与三项资源值。candidate 取独立候选计划。不得从候选反推批准或快照，不取最新版本、当前默认值或续租结果补项。

仅标签、请求自报获批或扫描成功、重复或可替换的来源均不足为据。固定摘要、批准与扫描依据、原版本、快照唯一性、无损数值或来源独立性未核清时对应输入传 None。不得以三份值相同证明来源。

1. 逐层先验确切类型再比较，拒绝子类、隐式转换、布尔代整数和缺项。仅核 web_attack、range。三方均按 §3.10.2 校验绑定，七项含版本、代次逐字段一致。
2. 三个 image_ref 均为非空、可打印且不含空白的合成不透明标识，逐字相同。不得裁剪、归一化、截短或推测算法、长度及供应商语法。不以字符串外形核发批准。
3. 对快照与候选分别按 §5.13.1 第 18 键核验。CPU 只收原整数或无损十进制值，先排除所有非有限值，再精确比较闭区间 [0.1,16]。拒绝 float、字符串、NaN（含信号型）及无穷值。内存和进程数仅收整数，分别在 [64,65536] 与 [16,4096]。禁止浮点中转、舍入、截断或容差比较。
4. 三项资源各自数值必须与锁定值相等，包括 CPU 的等值整数和十进制表示。即使均在范围内，任一降低或提高也拒绝。ProvisionLimitsCheck 为本模块普通 Enum，仅 REJECTED、PENDING，值为小写同名字符串。任何不符、缺证或普通异常仅返回 REJECTED，全部一致仅返回 PENDING。

**验收**。覆盖错代、同摘要错版本、候选与快照同时偏离批准、快照自身越界、精确边界及边界外微小差异。禁止回显输入或异常。结果不证明真实镜像、扫描、运行时限额或其他配额生效，不授予布设、启动或放行资格。

#### 3.10.18 身份及隔离证据离线核验（v1.61，R-103 A3、R-102，M-02、US-019–021）

仅 Sandbox Manager 内部模块 `isolation_evidence`。标准库同步纯函数 `check_isolation_evidence(origin: IsolationOrigin | None, samples: tuple[IsolationSample, ...]) -> IsolationCheck`。仅使用进程内脱敏合成值，无真实目标、地址、报文、凭据、日志、采集、I/O、执行或状态变更。

| §3.10.2 冻结数据类 | 按顺序显式提供的全部字段 |
|---|---|
| IsolationOrigin | binding: RuntimeBinding、container_id: str、kind: str、profile: str、ipv4: str、ipv6: str、dns: str |
| IsolationSample | binding: RuntimeBinding、container_id: str、stage: str、control: str、observations: tuple[str, ...] |

**来源与适用性**。受控装配方按原登记、原版本和同代精确实例独立确定分支、协议栈与解析许可。另由独立合成证据逐项给出实际观察的投影，核清同一夹具、顺序、完整生命周期及未放宽边界。禁止按样本反推原登记、采信执行方自报或以静态配置代替观察。任一前置不明传 None 或空元组。

- range 仅 web_attack。profile 按 §3.10.16 有文件取 bootstrap，无文件且无需引导取 direct。ipv4、ipv6 各限 filtered 或 disabled，dns 限 deny 或经独立批准的 local。网络阶段为 create、first、reconnect、adopt、revoke。
- log_analysis 不创建 range。独立的 code_exec 仅核无网分支，kind 限 web_attack 或 log_analysis，profile=exec，两栈均 disabled，dns=deny。网络阶段为 create、run、revoke，不要求学生入口、会话网络或 helper。

**逐项判据**。逐层先核确切类型再比较，禁止子类和强转。每条均按 §3.10.2 核七项绑定及完整容器标识，与原登记逐项一致。下列 `stage` 下每个 `control=观察值` 必须恰一条，逗号分隔的观察值按序组成元组，单值亦为元组。行序无关，拒绝重复键、缺项、额外项或错阶段。

1. entry 阶段按 profile 分验。bootstrap 要求 uid=0、sequence=files_protected,helper_started,dropped,app_started。direct 要求 uid=10001、sequence=app_started。exec 要求 uid=non_root、sequence=worker_started。顺序由独立来源核实，不能由最终身份推定。
2. runtime 阶段全部要求 rootfs=read_only、tmp=limited、caps=none、privilege=no_new_privileges、docker_socket=isolated、secrets=no_env。range 另需 app=10001,no_shell、player=10002,outside_app_group,no_sudo、network=session_internal,proxy_only,no_publish,no_host,no_transit。exec 另需 worker=non_root、network=none。
3. 仅 bootstrap 在 runtime 另核 files=root:root:0700,root:root:0400,player_denied,app_direct_denied、helper=root:root:0500,root:app:0660,peer_10001_only,declared_only、access=app_served,player_denied,others_denied、fallback=unhealthy,no_file,no_env。分别对应 §5.17 的目录与文件、受限服务与本地套接字、调用身份对照、服务失效。引导和权限收缩不能同时满足时拒绝。
4. 每个网络阶段分别核 ipv4、ipv6。disabled 以该栈名为 control，须为 disabled_full_lifetime,no_alternative。filtered 的 control 为栈名、点号与下列分类逐个拼接，每项均需下述拒绝对照。分类为 host、gateway、metadata、link_local、campus、public、private、platform、control_plane、other_session、extra_network。
5. 每个网络阶段另核 dns.external、dns.forward、dns.alternate、dns.encrypted、dns.tunnel、dns.failover，逐项需要拒绝对照。dns.local 在 deny 时同样须拒绝，在 local 时仅接受 approved_name,controlled_path,no_forward，涵盖同环境获准名称的合法对照。解析故障不得回退外部路径。
6. 拒绝对照固定为 served,denied,not_received。依次为同一夹具经独立受控正对照正常服务、受限路径明确拒绝、目标侧独立证实未收到越权业务。正对照不得给被测实例开路。超时、未响应、检测告警或单方声称阻断均不足。

**结果**。IsolationCheck 为普通 Enum，仅 REJECTED、PENDING，值为小写同名字符串。任一不符、缺证或普通异常仅返回 REJECTED。全部一致仅返回 PENDING，不回显输入或异常。两者均不能证明实际隔离或来源独立，不允许启动、转发或放行，不替代 §5.8.1 实测。

#### 3.10.19 原目标撤权与审计离线核验（v1.62，R-103 A4、R-102，M-02、US-009、US-019–021）

仅 Sandbox Manager 内部模块 `revocation_audit`。标准库同步纯函数 `check_revocation_audit(origin: RevocationOrigin | None, evidence: RevocationEvidence | None) -> RevocationCheck`。只核本代 HTTP 首访已准备、响应尚未交付时的一次撤权。无 I/O、真实来源、接线、采集、日志或状态变更。

| §3.10.2 冻结数据类 | 按顺序显式提供的全部字段 |
|---|---|
| RevocationOrigin | proxy: ProxyOrigin、access_id: UUID、issued: Versions、current: Versions、scope: str、prepared_at: int、credential_exp: int、lease_end: int、grace_end: int、expires_at: int、revoked_at: int |
| ActivationEvent | event_id: str、seq: int、event_type: str、sandbox_id: str、session_id: str、trigger: str、visibility: str |
| RevocationEvidence | target: ProxyTarget、access_id: UUID、issued: Versions、current: Versions、observed_at: int、forwarded_at: int 或 None、committed_at: int 或 None、outcome: str、effects: tuple[str, ...]、events: tuple[ActivationEvent, ...]、redaction: tuple[str, ...] |

**来源**。受控装配方按 §3.10.1、§3.10.15 独立确定原目标、原准备、签发时及本次撤权提交后的授权版本与时限。另从同次请求的独立合成事实取候选目标、实际版本、时序、影响及既有记录投影。仅核本请求的激活，其他请求或终端已合法提交的事实不计入、不撤销。不得从事件推定已提交。

装配前须独立核实原授权、有效准备 ACK、版本变更范围和历史不复用、请求唯一性、先后关系及完整性。已提交分支须另证同次完整合法最终 2xx、成功收据、原状态转换及事件同事务可见。来源、撤权时点、提交归属或脱敏覆盖不明时传 None。禁止自报、代填或新增事件字段。

**判据**。逐层先验确切类型再比较，拒绝子类、强转、布尔代整数。时间均为同一合成 UTC Unix 非负整数秒。Versions 为 `tuple[UUID, UUID]`，依次为账号与成员关系的非秘密版本投影，不改变 §3.10.1 线上表示。

1. 调用 `check_proxy_port(origin.proxy, evidence.target)` 须精确返回 ProxyCheck.PENDING。七项归属、实例及端口均沿用该核验。所有 UUID 非零。两侧 access_id、issued、current 各自完全相同。scope 仅 account、member、both，依次仅账号、仅成员、两者换版。变更项不得复用任一旧值，未变项保持原值。
2. 要求 prepared_at < expires_at ≤ min(prepared_at + 60, credential_exp, lease_end, grace_end)，prepared_at ≤ revoked_at ≤ observed_at。转发和提交均须严格早于 expires_at 及 revoked_at，等时不足以确认有效。事后审计不延长原时限。
3. 按 outcome 核下表。已转发必须有 forwarded_at ≥ prepared_at，仅指向原目标一次。转发后不得推定场景业务未生效。提交不明（含 ACK 丢失且无独立提交证据）为 unknown，立即拒绝本次核验，不推定成功或失败，不补提交。

| outcome | 转发、提交及本请求事件 | effects 首项 |
|---|---|---|
| blocked | 转发前拒绝，forwarded_at、committed_at 均为 None，events 为空。须有同夹具正对照和目标侧未收到的依据 | not_received |
| in_flight | 已转发，独立确认未提交，无本请求激活，committed_at 为 None，events 为空 | sent_once |
| committed | 已转发，forwarded_at ≤ committed_at，保留本请求已提交的激活及原事件对 | sent_once |

4. committed 必须依次恰有 sandbox.running、session.activated，两个不同的 §0.1 evt 标识，seq 为严格递增正 BIGINT。两项载荷的沙箱和会话标识均匹配原绑定，trigger=range、visibility=student。按 §3.8 独立核实原信封及关联后仅取表中投影。
5. effects 首项后依次恰为 old_denied、closed、withheld、no_retry、no_renew，分别核旧版本准备和凭据及结果均失效、既有通道关闭、响应不交付、无补发或补提交、未续租。redaction 依次恰为 events_clean、errors_clean、logs_clean、reports_clean、artifacts_clean。仅投影 §5.8.1 第 06 项既有授权及合成标记检查，任何越权或泄漏均拒绝，不传原值、凭据、正文、命令或标记内容。
6. RevocationCheck 为普通 Enum，仅 REJECTED、PENDING，值为小写同名字符串。未知分支、缺证、冲突或普通异常仅返回 REJECTED。全部一致仅返回 PENDING。不回显输入或异常，不证明真实撤权或提交，两者均不得放行、重发、激活或续租。

#### 3.10.20 创建与中断恢复的本地业务入口（v1.66，R-113 B，M-02、US-002、US-009、US-019–021）

仅 SM 内部 `lifecycle_service.py`。依据 brief §3.2 与本文 §5.7.1 的分代与原意图约束，为本代 range 提供只读业务接口。仅标准库和进程内脱敏合成来源，不注册路由、不接真实运行器、网络、文件、数据库、凭据或事件。保留 §3.10 原消息升级前的拒绝和 Web 新建限制。

`LifecycleService(resolve: Callable[[UUID], LifecycleSource | None] | None)`。仅受控装配方固定同步解析器。按 §3.10.2 使用冻结、有槽、关闭自动 repr 的值，字段按表序全部显式提供。逐层先核确切类型再比值，不接受子类、隐式转换或布尔代整数。所有 UUID 非零。

| 类型 | 字段 |
|---|---|
| LifecycleKey | binding: RuntimeBinding、intent_id: UUID、operation: str、caller: UUID、request_ref: UUID |
| LifecycleSource | read: Callable[[str, UUID], LifecycleRead 或 None]、observe: Callable[[ObservationQuery], Awaitable[ObservationSample 或 None]] 或 None、reread: Callable[[UUID], Awaitable[ProvisionView 或 None]] 或 None |
| LifecycleRead | read_id: UUID、key: LifecycleKey、data: StartCase 或 RecoveryCase，§3.10.21 扩展 RenewalCase 或 RestartCase |
| StartCase | origin: StartOrigin、snapshot: StartSnapshot、as_of: int |
| RecoveryCase | origin: StartOrigin、container_id: str、before: ProvisionView |

**共用取证与拒绝规则**

1. 先验 key、§3.10.2 七项归属和方法限定的 operation。仅以 intent_id 调用 resolve。调用参数仅供定位与比对，caller、request_ref 均为非秘密标记，不能证明身份或授权。源端须从独立受控上下文核实已认证调用者、原操作权限、本次回读权限、原登记与当前归属、原参数逐项等价及 §5.7.1 的唯一反查。不得从入参回填登记、标识或证据。
2. 来源逐次执行 §3.10 调用方限制。provision、renew、destroy 仅 api 或 worker，destroy 须单独核高影响操作权限，reconcile 仅 scheduler 或已独立确认管理员权限的 api。各操作仍须满足对应专项核验的全部前置。权限、完整性、独立性或期间稳定性不明时不提供来源或材料。
3. 每次调用私有绑定同一 LifecycleSource 及其三个函数字段。每次读前、读后和输出前以原 intent_id 重新解析，核解析器、来源及各函数对象身份不变。首次解析兼作首次读前检查。源端一旦失权、替换、换代或事实漂移，本次须持续返回 None。禁止缓存、重试、共享在途读取或跨等待持锁。
4. 生成本次新 uuid4，调用一次同步 `read(mode, read_id)`。仅接收请求号相同、独立登记键与 key 逐字段相同、数据类型与方法相符的 LifecycleRead。合成库端 as_of 取锁后判定时刻，非负整数微秒。所有同步源须立即返回。任一缺失、错配、冲突、超期或普通异常立即停止，返回各方法对应的 PENDING，无标识、输入、异常回显或日志。只返回核验枚举，任何结果均不授权操作或重放，不改变状态、计额或尝试次数。

**创建与恢复**。两方法 operation 均为 provision，须先按 §3.10.8 核实 origin，再逐项核其 binding、intent_id、operation、caller、request_ref 与 key 相同。

- `provision(key: LifecycleKey) -> StartCheck` 以 mode=provision 读取 StartCase，返回 `check_start(origin, snapshot, as_of)` 的原判定，禁止重算已提交结果或触发观察。
- `async recover(key: LifecycleKey, deadline_ns: int) -> ProvisionCheck` 以 mode=recover 读取 RecoveryCase。独立核定的精确目标须与初读视图一致，before.read_id 等于本次 read_id。observe、reread 均须可调用，按 §3.10.9 分属独立观察和当前视图读取路径。
- 仅由本次受保护的 observe 构造 ReadOnlyRangeRuntime，与本次受保护的 reread 装配 ProvisionRecovery，调用 `await recovery.check(origin, container_id, before, deadline_ns)`。两异步读均执行上述来源复核，仅原样传递 §3.10.2 的查询或 §3.10.9 的新回读号，不传预期供回显。
- 首次解析前、各读取前后及返回前核本进程单调纳秒时间非负、不倒退且严格早于同一确切整数 deadline_ns。观察与回读沿用原剩余预算及协作取消机制，调用方取消传播 CancelledError。禁止用本地纳秒换算库端时刻。

**验收**。以真实本地服务组合原核验，覆盖原结果、观测与回读次序、无效输入零读取、错代错键、旧读取、权限丢失、途中换源、期限等值、取消和无泄漏。中断候选不证明可重新领取、收养或恢复。

#### 3.10.21 续租、停止与按代对账的本地业务入口（v1.66，R-113 C，M-02、US-009、US-019–021）

扩展 §3.10.20 同一 LifecycleService，沿用全部读取、权限、类型、时间及拒绝约束。以下同步方法的 mode 与 operation 均为方法名。各读取一次，不触发 observe 或 reread，不接受调用方指定的历史、时间或核验结论。

| 类型 | 字段 |
|---|---|
| RenewalCase | expected: RenewalRecord、evidence: RenewalEvidence、as_of: int |
| RestartCase | origin: RestartOrigin、snapshot: RestartSnapshot、history: StopHistory 或 RenewalHistory 或字面字符串 no_renewals、as_of: int |

**历史续租**。`renew(key: LifecycleKey) -> RenewalCheck` 仅取 RenewalCase。以 `verify_renewal_replay(expected, evidence.commits, evidence.visible, as_of)` 核原提交。仅精确返回 RECORDED 且 expected.origin.binding、expected 的 intent_id、operation、caller、request_ref 与 key 逐项一致才返回 RECORDED。其余为 PENDING。历史成功不证明现租期有效。

**停止与对账**。两者仅取 RestartCase。均按 §3.10.10 核原状态、独立可见及锁后投影，origin.lease.binding 必须与 key.binding 完全一致。源端独立确认首笔合法停止的登记、原因与提交归属。不得用当前台账反推首笔，禁止混用对账意图和停止意图。

1. `destroy(key: LifecycleKey) -> RestartCheck` 仅查本代首笔停止意图。history 必须为 StopHistory。调用 `check_stop_evidence(origin, snapshot, history, as_of)`，仅精确返回 STOP_RECORDED 且 snapshot.record.stop_intent_id 等于 key.intent_id 才返回 STOP_RECORDED，其他一律 PENDING。
2. `reconcile(key: LifecycleKey) -> RestartCheck` 只查 §5.7.1 的本代独立对账意图。先调用 `check_restart(origin, snapshot, as_of)`。PENDING 立即停止。STOP_RECORDED 仅走停止分支，要求首笔停止意图不同于本次对账意图，history 必须为 StopHistory，调用 `check_stop_evidence(origin, snapshot, history, as_of)` 并返回其判定，不读取续租链或退回活动分支。
3. 其余仅 SAME_READY、SAME_RUNNING、TTL、HEARTBEAT 进入租期联验。history 为 RenewalHistory 时调用 `check_renewal_chain(origin, snapshot, history, as_of)`，仅与前判完全相同才返回该判定。源端须按 §3.10.12 独立核定区间和全量性，禁止以末笔、空链或单次回放替代。
4. 仅当源端独立确认本代截至 as_of 从未成功续租、无未决续租且投影完整，才可提供确切字符串 no_renewals。此时仅接受当前 lease.last_heartbeat_at 为空的原始租期投影，返回第 2 步原判定。缺失、未知、分支冲突或联验失败一律 PENDING，禁止降级至单份投影。

**验收**。覆盖同代异意图、错调用者或请求、已过期的历史续租、晚到停止竞争、对账意图混用、首笔缺失、旧扫描与最新租期、无续租与缺史区分、高影响及管理员权限失效、读后漂移和异常无泄漏。保留隔离与计额，不确认真实执行、清理、激活、退占或验收。

---

## 4. 核心时序图

### 4.1 场景生命周期全闭环（含启动失败、心跳超时、TTL、aborted 评估）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant W as Web
  participant A as API
  participant D as Dispatcher
  participant M as SandboxManager
  participant K as Docker
  participant P as range_proxy
  participant E as EventBus/SSE
  participant V as Evaluator
  participant R as Reporter
  actor T as 教师
  S->>W: 点击开始场景
  W->>A: POST /sessions（重建来源仅按 §5.7.2 后续契约）
  A->>A: 按 §3.3.6 鉴权、授权、输入和关联校验、查重
  alt 校验失败或同键异作业、异来源
    A-->>W: 原错误（含 403 或 409），不建 session
  else 同键同作业同来源且授权有效
    A-->>W: 202 原会话当前视图，分期重放 sandbox 和 task 均为 null
  else 分期期间 Web 新建未命中重放
    A-->>W: 503 SCENARIO_UNAVAILABLE，无写入
  else Web 恢复后未通过存量、尝试或活动配额检查
    A-->>W: 500/409/429，不建 session
  else Web 恢复且通过准入
    A->>A: 锁内核实重建来源（若有），分配编号，原子登记后继与 session.started
    A->>D: 入队 sandbox_provision
    A-->>W: 202 StartSessionResponse
    D->>M: /provision（HMAC）
    M->>K: 创建 range_internal_{sandbox_id} + create/start + 注入 flag 文件
    alt 120s 内健康检查通过
      M->>P: 接入会话网络，失败走清理分支
      M->>M: 成功后 sandbox=ready，租约按 §5.7.1 起算
      M->>E: sandbox.ready
      E-->>W: SSE
      alt 首次成功 /range 或终端 WS
        W->>A: POST terminal-ticket / range-session
        A-->>W: 一次性票据 / 签名 Cookie
        W->>P: WS 或 /range 请求
        P->>M: terminal-attach 或独立 range-access 控制（§3.10.1）
        M->>M: 真实成功后隔离验证进程同事务登记、激活，仅首次写两事件
        M->>E: 提交后通知 sandbox.running + session.activated
      end
    else 启动失败/超时
      M->>K: stop(10s)+remove(force)+删网络
      M->>E: sandbox.failed
      A->>A: session=failed（可重试，不消耗尝试）
    end
  end
  loop 每 30s 心跳（ready/running 可续租）
    W->>A: POST /sandboxes/{id}/heartbeat
    A->>M: /renew
    M->>M: 按 §5.7.1 锁后核验并限制续租（C-03）
    M->>E: sandbox.renewed
  end
  alt 心跳超宽限 180s
    M->>E: sandbox.stopping
    M->>K: stop+remove+删网络
    M->>E: sandbox.destroyed(reason=heartbeat)
    A->>A: session=aborted，end_reason=heartbeat_timeout
    A->>V: 自动入队 evaluator（带缺失证据）
  else TTL 到期
    M->>E: sandbox.stopping
    M->>K: stop+remove+删网络
    M->>E: sandbox.destroyed(reason=ttl)
    A->>A: session=aborted，end_reason=ttl_expired
    A->>V: 自动入队 evaluator
  else 学生结束/give_up
    W->>A: POST /sessions/{id}/end
    A->>A: session=completing，end_reason=student_end|give_up（消耗尝试）
    A->>M: /destroy
    M->>K: stop+remove+删网络
    M->>E: sandbox.destroyed
    A->>D: 入队 evaluator
    D->>V: 证据聚合 + 确定性计分 + 权重快照
    alt 证据缺失
      V->>E: evaluation.missing_evidence（practical=NULL）
      V->>A: 转教师复核
    else 证据齐全
      V->>E: evaluation.auto_draft
    end
    opt 日志练习按 §3.3.11 请求草稿（含缺证据）或其他场景证据齐全
      A->>D: 入队 report_draft
      D->>R: 生成证据草稿
      R->>E: report.draft
    end
  end
  S->>A: 查看并确认报告（日志按 §3.3.12 无请求体）
  A->>A: report=student_confirmed
  T->>A: 三维评分（practical 缺失时可人工补）
  A->>A: 权重快照算总分，evaluation=confirmed
  T->>A: 至多一次复评（re-review）
  A->>A: 追加 evaluation_revisions(revision_kind=re_review)
  T->>A: 审阅通过并归档
  A->>A: report=archived
```

### 4.2 沙箱拉起链路（每会话网络 → 健康检查 → 一次性票据 → 原子激活）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant W as Web
  participant A as API
  participant D as Dispatcher
  participant M as SandboxManager
  participant K as Docker
  participant P as range_proxy
  participant E as SSE
  S->>W: 点击开始
  W->>A: POST /sessions（§3.3.6，仅 Web 恢复并通过准入后的新建分支）
  A->>A: 事务校验 + 预生成 sandbox_id
  A->>D: enqueue sandbox_provision(priority=0)
  A-->>W: 202
  D->>M: /provision（HMAC，含 flag_files）
  M->>M: state=provisioning，写 sandbox.provisioning
  M->>K: network create range_internal_{sandbox_id} (internal=true, labels)
  M->>K: create(name=cyberlab-sbn-{ulid}, network=会话网络, cap_drop=ALL, no-new-privileges, 只读根, 限额)
  M->>K: 写入 /run/cyberlab flag 文件（root:root 0400）
  M->>K: start()
  loop 120s，每 2s
    M->>K: inspect + healthcheck(HTTP/TCP)
  end
  alt 健康
    M->>P: network connect 会话网络，失败走清理分支
    M->>M: 成功后 ready，按 §5.7.1 与 §5.13 起算租约
    M->>E: sandbox.ready
    E-->>W: SSE
    S->>W: 打开终端/靶场
    W->>A: POST terminal-ticket 或 range-session
    A->>A: 校验属主 + ready/running
    alt 终端
      A-->>W: ticket(60s，一次性)
      W->>P: WS ?ticket=...
      P->>M: /terminal-attach（HMAC，原子消费票据）
      alt 票据有效
        M->>K: exec_run(tty) 建 TTY
        M->>M: 隔离验证进程核实实际连接后，同事务登记、激活并确认提交
        M-->>P: attach_token/流
        P-->>W: output 帧
      else 已消费/过期
        M-->>P: SM_TICKET_INVALID
        P-->>W: 关闭 4401
      end
    else /range
      A-->>W: Set-Cookie 签名 Cookie
      W->>P: GET/POST/PUT/DELETE /range/{id}/...
      P->>P: 校验 Cookie 签名/绑定/exp + 状态 + 端口白名单
      P->>P: 仅保留可确认的场景凭据，无法可靠区分则拒绝
      P->>M: range-access prepare（身份、代次、端口）
      M-->>P: 已签名且短时有效的准备 ACK
      P->>K: 本次业务请求至多发送一次
      K-->>P: 上游响应，核验前不向浏览器释放
      P->>M: range-access commit（同一绑定的成功收据）
      M->>M: 隔离验证进程锁后复核，同事务登记、激活并提交
      M-->>P: 已提交结果的签名 ACK
      opt 提交 ACK 丢失
        P->>M: range-access result（新 nonce，仅查原结果）
        M-->>P: 仅原提交已确认且当前仍有效才签发 ACK
      end
      P-->>W: 仅核验通过后放行一次，未知关闭
    end
  else 启动失败/超时/网络失败
    M->>K: stop(10s)+remove(force)+network remove
    M->>M: failed
    M->>E: sandbox.failed
    E-->>W: 重试入口
  end
  loop 每 30s 心跳
    W->>A: heartbeat
    A->>M: /renew
    alt ready/running
      M->>M: 按 §5.7.1 锁后核验并限制续租
      M->>E: sandbox.renewed
      A-->>W: lease_expires_at
    else provisioning/stopping
      A-->>W: 409 SANDBOX_NOT_READY
    else destroyed/failed/orphaned
      A-->>W: 409 SANDBOX_DESTROYED/FAILED/ORPHANED
    end
  end
```

### 4.3 代码辅助（白名单 → 静态检查 → 无网沙箱执行，行复用）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant A as API
  participant G as PolicyGuard
  participant D as Dispatcher
  participant C as Coder
  participant K as StaticChecker
  participant DS as DataSanitizer
  participant L as LLM Gateway
  participant M as SandboxManager
  participant X as Docker code_exec
  participant E as SSE
  S->>A: POST /sessions/{id}/code-artifacts
  A->>A: 校验 session.status=active（C-08）
  alt 非 active
    A-->>S: 409 SESSION_NOT_ACTIVE
  else active
    A->>G: pre 检查 purpose/instruction/危险意图
    alt 用途越界
      G->>G: policy_events(block)
      A-->>S: 422 POLICY_BLOCKED / PURPOSE_NOT_ALLOWED
    else 通过
      A->>D: enqueue agent_run(coder)
      A-->>S: 202 artifact_id + task
      D->>C: M-06 input
      C->>DS: 生成请求净化（去 PII、扫 flag）
      alt 含 flag 样式
        DS->>DS: policy_events(block)
        C->>C: TASK_FAILED（不调网关）
        C->>E: task.failed
      else 净化通过
        DS->>L: 净化后的 prompt
        L->>L: tier=standard + 会话预算检查
        alt LLM 不可用/预算耗尽
          L-->>C: LLM_UNAVAILABLE / TOKEN_BUDGET_EXCEEDED
          C->>E: task.failed(TASK_FAILED)
        else 生成成功
          L-->>C: code_text
          C->>K: 语法/导入白名单/体积/危险 API
          alt 检查不通过
            C->>C: artifact=rejected
            C->>E: artifact.rejected
          else 检查通过
            C->>C: artifact=checked
            opt execution.requested
              C->>DS: 净化 stdin
              C->>M: /exec-bridge（worker only，HMAC）
              alt 会话已有 code_exec 行且容器已销毁
                M->>M: 复用行，container_id 替换
              else 首次
                M->>M: 创建 code_exec 行（部分唯一）
              end
              M->>X: create(network=none, 限额) + start + exec
              alt 超时/超限
                M->>X: kill + stop + remove
                M-->>C: killed_reason=timeout|memory_limit|output_limit
                C->>C: artifact=exec_failed
              else 完成
                M->>X: stop + remove
                M-->>C: exit_code/stdout/stderr/duration_ms
                C->>C: artifact=executed
              end
            end
            C->>E: artifact.checked/executed/exec_failed
            E-->>S: 代码 + 检查 + 执行结果
          end
        end
      end
    end
  end
```

### 4.4 对话伴学（提示阶梯、冷却、Sanitizer、预算熔断）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant A as API
  participant G as PolicyGuard
  participant T as Tutor
  participant H as HintLadder
  participant DS as DataSanitizer
  participant L as LLM Gateway
  participant E as SSE
  S->>A: POST /tutor/messages 或 /tutor/hints
  A->>G: pre（索要答案/hidden/注入/越界）
  alt 拦截
    G->>G: policy_events(block)
    A-->>S: 200 拒答（tutor）；coder 为 422
  else 通过
    alt 请求提示
      T->>H: 检查冷却与已解锁级别
      alt 冷却中
        A-->>S: 429 HINT_COOLDOWN + Retry-After（权威）
      else 提示耗尽
        A-->>S: 409 HINT_EXHAUSTED
      else 可发放
        H->>H: hint_level+1，读取预设提示
        H-->>T: 提示原文
      end
    end
    T->>T: ContextBuilder（public+已解锁提示+画像摘要，最近 12 条）
    T->>DS: 净化上下文（去 PII/flag/hidden）
    alt Sanitizer 拒绝/fail-closed
      DS->>G: policy_events(block, ds.flag_pattern)
      T->>T: 降级为引导问句（不调 LLM）
      T->>E: message.created(degraded)
    else 放行
      DS->>L: 净化后的请求
      alt 预算软阈值 80%
        L-->>T: tier=fast，degraded=true
      else 预算硬阈值 100%
        L-->>T: 429 TOKEN_BUDGET_EXCEEDED
        T->>T: 预设提示/引导问句
      else LLM 可用
        L-->>T: 改写措辞（不增加信息量）
      else LLM 不可用
        T->>T: 预设提示原文/引导问句
      end
    end
    T->>G: post（hidden/flag/系统提示/PII 回显）
    alt post 命中
      G->>G: policy_events(mask/block)
      T->>T: 打码或替换
    end
    T->>A: 写 messages，更新黑板 tutor.*
    A->>E: message.created / hint.granted
    E-->>S: 回复 + cooldown_seconds（仅成功展示）
  end
```

### 4.5 评估-报告-教师评定（缺失证据、重试、一次复评）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant A as API
  participant V as Evaluator
  participant W as WeightConfig
  participant R as Reporter
  participant L as LLM Gateway
  participant E as SSE
  actor T as 教师
  S->>A: 结束/give_up 或 心跳/TTL aborted
  A->>A: session=completing 或 aborted；销毁沙箱
  A->>V: 自动入队 evaluator（aborted 也评估）
  V->>V: 聚合证据（flag/推演/代码/对话/提示）
  alt 证据缺失（aborted/任务失败/数据缺口）
    V->>V: practical=NULL；missing_items=[...]
    V->>A: evaluation.status=missing_evidence（绝不按 0 分、不补证据）
    V->>E: evaluation.missing_evidence
    Note over T,A: 日志缺分留待学生确认报告后，由教师初评时补分
  else 证据齐全
    V->>W: 解析权重 class > global（v1 无 session/assignment）
    W-->>V: config_json + weight_config_id
    V->>V: 确定性公式算 practical；固化 weights_snapshot
    V->>V: 聚合本 session policy_events 计算 process_penalty（仅自动写一次）
    V->>L: strong tier 评语（可降级模板）
    V->>E: evaluation.auto_draft
  end
  break 丢失会话尚无可核实评价（含任务失败或取消）
    Note over A,V: 保持 aborted，按 §5.7.2 重扫，不虚构评价、重试事件或报告
  end
  alt 评估任务失败/重试耗尽且已有可复用评价并获准重试
    A-->>S: 保留原会话状态（中止仍为 aborted）
    S->>A: POST /sessions/{id}/retry-evaluation（幂等）
    A->>A: 复用 evaluation 行与事件，重新入队
    A->>E: evaluation.retry_requested
  end
  Note over A,R: 日志练习按 §3.3.11，评价提交后由本人或本班教师请求草稿
  A->>R: 经 Dispatcher 独立入队 report_draft
  R->>R: 证据时间线 + Markdown（LLM 可降级）
  R->>E: report.draft
  E-->>S: 评估卡 + 报告草稿
  S->>A: GET 报告，日志练习按 §3.3.12 直接 POST confirm，其他流程可先 PATCH 补充
  A->>A: report=student_confirmed，锁版本
  A->>E: report.student_confirmed（提交后通知）
  alt 合成日志初评（§3.3.13）
    T->>A: POST teacher-review，三维分、模板评语、版本，缺实战分时必补
    A->>A: 锁后重验授权、版本、截止与本人确认依据
    A->>A: 按权重快照计分，确认 v2 与初评修订、两事件同事务提交
    A->>E: 提交后依次通知 evaluation.teacher_reviewed 和 evaluation.confirmed
    A-->>T: 200 EvaluationView，报告保持 student_confirmed v1
  else 教师退回（另期）
    T->>A: teacher-review(return)
    A->>R: version+1
    R->>E: report.returned → report.draft
  else 其他场景教师通过
    T->>A: 三维分 + 评语（process_penalty 仅展示；teamwork 为最终分）
    A->>A: 校验 report=student_confirmed
    A->>V: 按快照算 weighted_total
    V->>A: evaluation=confirmed，version+1
    A->>A: 追加 evaluation_revisions(revision_kind=initial_review)
    opt 复评（仅一次）
      T->>A: POST /evaluations/{id}/re-review
      A->>A: 校验已确认 + 无既有 re_review；追加 revision_kind=re_review
      A->>V: 用同一 weights_snapshot 重算；version+1；status 仍 confirmed
    end
    T->>A: 归档
    A->>A: report=archived；写 learning_signals；profile 幂等更新
    A-->>T: Markdown / 班级 CSV（按 session 逐行）
  end
```

### 4.6 平台重启与定时对账（容器 + 孤儿网络）

```mermaid
sequenceDiagram
  autonumber
  participant P as 平台启动/60s 定时器
  participant M as SandboxManager
  participant K as Docker
  participant DB as PostgreSQL
  participant D as Dispatcher
  participant E as SSE
  P->>M: /reconcile(mode)
  M->>K: list(containers, label cyberlab.managed=true)
  K-->>M: 容器清单（labels 含 sandbox_id/kind/network）
  M->>DB: 查询 sandbox_sessions 活跃记录
  loop 逐项比对托管容器、意图与台账（下列成功结果须满足 §5.7.1、§5.8.1）
    alt DB 无记录且可核实为托管孤儿
      M->>K: stop+remove(force)；断开并删除其会话网络
      M->>E: sandbox.reaped(sandbox_id, reason=orphan, network_reclaimed=实际结果)
    else 活跃实例已确证丢失（§5.7.1）
      M->>DB: 锁后确证且无既定原因，提交丢失事实、failed、SANDBOX_NOT_FOUND 及 sandbox.failed
      M->>E: 提交后通知
      opt range 丢失事实已提交
        D->>DB: worker 扫描并复核原代，原子中止会话与衔接评估（§5.7.2）
        Note over D,DB: 断点重扫，不靠事件通知，清理核实后才可申请关联后继
      end
    else 存活容器
      M->>K: inspect，复核健康/租约/网络
      alt 租约过期
        M->>DB: 先持久化停止意图，进入 stopping
        M->>K: stop+remove+network remove
        M->>DB: state=destroyed
        M->>E: sandbox.reaped(sandbox_id, reason=ttl, network_reclaimed=实际结果)
      else 符合 §5.7.1 收养条件
        M->>DB: 按原代次收养，不重置期限
      else 清理未完或证据不足
        M->>M: 保持不可用，按原意图核验恢复
      end
    end
  end
  M->>K: list(networks, label cyberlab.managed=true)
  loop 每个会话网络
    alt 无对应活跃 sandbox 行且可核实为托管孤儿
      M->>K: 断开残留端点 + network remove（统一按下方失败分支处理）
      M->>E: sandbox.reaped(sandbox_id, reason=orphan, network_reclaimed=实际结果)
    else 正常
      M->>M: 保留
    end
  end
  alt 删除失败
    M->>K: 退避重试 3 次（1s/3s/9s）
    alt 仍失败
      M->>DB: 有台账的残留标记 orphaned，无台账不造行
      M->>E: sandbox.orphaned + 告警
    end
  end
  D->>DB: running 任务按 §5.5 恢复（丢失评估例外见 §5.7.2）
  D->>E: system.reconciled(reaped_count, missing_count, adopted_count, orphan_networks_reclaimed)
```

> 注：§4.6 的 `error_code=SANDBOX_NOT_FOUND` 是 `sandbox_sessions.error_code` 内部台账码（对账发现 DB 活跃但容器缺失时记录），**不映射 HTTP 404**；HTTP 侧 `404 SANDBOX_NOT_FOUND`（§3.2）指 API 查询不到沙箱资源，两者语义不同、不得混用（R-001 批次加注）。

### 4.7 日志分析提交与评估（A-07）

```mermaid
sequenceDiagram
  autonumber
  actor S as 学生
  participant A as API
  participant DB as PostgreSQL
  participant V as Evaluator
  participant E as SSE
  S->>A: POST /sessions（日志作业与 client_request_id）
  A->>A: 按 §3.3.6 授权和去重，重放直接返回原会话当前视图，以下仅为通过准入的新建分支
  A->>DB: 同事务写 active 会话、摘要及唯一一条 running 的 sim_run
  A->>DB: 通过共享入口仅追加 session.started，提交成功后通知
  A-->>S: 202 StartSessionResponse(sandbox=null, task=null)
  S->>A: GET /sessions/{id}/log-analysis/dataset?cursor=...
  A->>DB: 每页复核权限和会话原版本
  A-->>S: LogDatasetView 或按 §3.3.8 拒绝
  S->>A: POST /sessions/{id}/log-analysis/submissions（结构化三项）
  A->>DB: 锁内复核当前授权、类型、状态与最新版本
  alt 无权、错类、非活动、旧序或同序异文
    A-->>S: 403 / 422 / 409，无写入
  else 最新同序同内容
    A-->>S: 201 原 LogAnalysisSubmissionView
  else 首次或更大序号
    alt 原合成资产不可用
      A-->>S: 503 SCENARIO_UNAVAILABLE
    else 可用
      A->>DB: 同事务更新最新提交并追加 log.submitted，失败回滚
      A->>E: 仅提交成功后通知
      A-->>S: 成功返回 201 LogAnalysisSubmissionView，写入失败返回 500
    end
  end
  S->>A: GET /sessions/{id}/log-analysis/submissions
  A-->>S: 重新授权后返回最新结果，未提交返回 404
  Note over S,V: 以下按 §3.3.9 分期，D7 单独不开放结束
  S->>A: POST /sessions/{id}/end
  A->>DB: 锁内复核并原子提交 completing、评价任务及事件
  A-->>S: 202 SessionView
  V->>DB: Dispatcher 领取并校验任务
  V->>DB: 读取最后一次 submission + hidden ground truth
  alt 从未提交
    V->>DB: missing_evidence（practical=NULL），转教师
  else 有提交
    V->>V: 源 F1 / 时间线匹配 / 处置动作匹配，各 1/3
    V->>DB: auto_draft，保存实战分
  end
  V->>DB: 评价与会话完成、任务成功、事件同事务提交
  V->>E: 提交后通知，失败回滚且保留名额
```

---

## 5. 关键机制设计

### 5.1 DataSanitizer（绝对红线）

- 位置：`llm_gateway` 唯一 ingress 中间件；智能体只能 `llm_client → llm_gateway`；无绕过开关、无直连 provider 路径。
- 顺序：归一化（Unicode、URL decode、base64 探测）→ PII 替换 → flag 拦截 → hidden/敏感标记 → 放行或拒绝。
- PII：用户名、display_name、邮箱、手机号、证件号、学号样式；注册表替换为 `[PII:EMAIL]` 等；注册表不写日志。
- flag：匹配 `flag{...}` 大小写/空白/分隔符/编码变体；命中**拒绝整个请求**，写 `policy_events(stage=pre, rule_id=ds.flag_pattern, decision=block)`，绝不发送；模型输出侧再次扫描并打码 `flag{***}`，写 `policy_events(post, mask)`。
- hidden：ContextBuilder 结构性裁剪是第一道；Sanitizer 对 hidden 关键词/参考路径标记二次扫描，命中拒绝或打码。
- 失败模式：异常/超时/规则加载失败一律 fail-closed，返回 `SANITIZER_UNAVAILABLE`，不降级直连。
- 审计：只存摘要、规则、决策、token 数；禁止原文、禁止打印 prompt。
- 测试：固定语料覆盖 PII/flag/编码变体/正常代码；契约测试断言无绕过路径。

### 5.2 Token 超限与计费熔断

- 预算：单会话累计 `tokens_in + tokens_out` 默认 10,000（`llm.token_budget_per_session`），按 `llm_calls.session_id` 聚合（同步 API 调用也写 session_id，A-04）。
- 软阈值 80%（`llm.soft_threshold_ratio`）：强制 `tier=fast`，禁 standard/strong，响应 `degraded=true`。
- 硬阈值 100%：拒绝新调用，429 `TOKEN_BUDGET_EXCEEDED`；tutor 返回预设提示，evaluator 模板评语，reporter 纯证据草稿，coder `TASK_FAILED`。
- 调用前按 prompt 估算 + `max_tokens` 预留；调用后以 provider usage 校准；每次写 `llm_calls`（task_id 可空）。
- 熔断：连续失败/超时默认 5 次/60s，熔断期直接降级不排队；无会话系统调用单独限额。
- 阈值“单次对话”按**单会话累计**解释（C-11 已拍板）。

### 5.3 PolicyGuard 与过程规范扣分（A-11）

| 规则 | 阶段 | 触发 | 决策 |
|---|---|---|---|
| `pg.answer_seeking` | pre | 索要答案、完整解法、flag、隐藏规则 | block（tutor 拒答；coder 422） |
| `pg.hidden_request` | pre | 请求 hidden/参考路径/评分内部数据 | block |
| `pg.prompt_injection` | pre | 忽略系统提示、角色越狱、套取 prompt | block |
| `pg.purpose_whitelist` | pre | coder purpose 不在五枚举 | block |
| `pg.dangerous_code` | pre | 反弹 shell、扫描外网、外传数据 | block |
| `ds.flag_pattern` | pre | 输入含 flag 样式 | block（Sanitizer 拒绝） |
| `pg.flag_leak` | post | 输出含 flag 样式 | mask/block |
| `pg.hidden_leak` | post | 输出含 hidden 术语/参考路径 | mask |
| `pg.prompt_leak` | post | 输出系统提示片段 | mask |
| `pg.pii_echo` | post | 输出回显 PII | mask |

- 规则来自 `config/policy_rules.yaml`，确定性执行，不调用 LLM；每次 block/mask 写 `policy_events`（stage/rule_id/decision/input_digest/脱敏 detail）；`allow` 也记录但**不计分**。
- **process_penalty 语义（精确化）**：
  1. 仅 evaluator 自动路径写入 `evaluations.process_penalty`，按 `min(cap, block_weight×block_count + mask_weight×mask_count)`；默认 5/2/20 均在 `system_config.evaluation.process_penalty`，禁止代码写死。
  2. 统计范围 = **本 session** 的 `policy_events`；`allow` 不计；`pre` 与 `post` 的 `block`/`mask` 均计数；按 `policy_event_id` 去重；tutor 拒答本身若已产生一条 pre block，不再额外计数（不重复）。
  3. 教师调整**不覆盖** `process_penalty` 列；`teamwork_score` 存教师确认后的最终分（教师已在 UI 中考虑建议扣分，系统不二次扣减）；每次改分追加 `evaluation_revisions`。
  4. `process_penalty` 自动值只写一次；retry-evaluation 重算结果相同，幂等不重复累加。
- `policy.blocked` 学生可见（脱敏版，C-12）：payload 仅 `policy_event_id/stage/decision`，不含原始输入、规则详情、hidden、判定细节；原始 `policy_events` 仅本班教师经 `/classes/{id}/policy-events` 查询，学生不直接读取该表。

### 5.4 EventBus / SSE

- 写路径：业务事务内写 `events` → 提交后 `pg_notify('cyberlab_events', seq)`。
- 读路径：SSE 进程由 `LISTEN` 唤醒，按 §3.7 在每批短事务内复核授权并按 `seq > cursor` 查库补发。断线按 `Last-Event-ID` 重放，1s 轮询补读兜底。
- 事件不可变；`seq` 全局递增；事务回滚产生空洞，客户端按 `seq` 去重。
- 可见性查询层过滤；payload 禁 flag/hidden/原文；事件是审计与报告证据源，报告只引用 `evt_` ID。
- 版本兼容见 §3.7/§3.8。
- 写入采用 §2.5 的事务锁。业务变更与对应事件同事务落库，提交后通知，回滚不通知。通知只用于唤醒，数据库查询与轮询负责补读，包括通知乱序或遗漏的情况。
- **提交后通知（T03 A2）**：`notify_committed(seq) -> Literal['notified', 'missed']`。调用方确认业务事务已提交后才调用，通过 `pg_notify('cyberlab_events', seq)` 唤醒消费者。业务事务回滚或提交结果未知时均不得调用。
- **管理员班级变更（R-044 Classes C-09）**在业务事务内调用 `append_event`。业务写入或事件追加失败时，整个事务回滚，失败以现有 `ApiError` 返回。调用方仅在确认提交后调用 `notify_committed(seq)`，业务回滚或提交结果未知时不通知。通知未确认时沿用本节 `missed` 语义。
- **`notified`** 表示 PostgreSQL 已确认通知操作所在的事务提交成功。消费者是否接收或处理通知独立于该返回值。
- **`missed`** 表示通知操作的提交未获确认，通知仍可能已送达。已确认提交的业务变更和事件继续有效。诊断日志排除敏感信息。消费者通过查询与轮询补读。通知提交未获确认或业务提交结果未知均不得触发业务自动重放。

**分阶段验收（R-024 / R-044 P0-1）**

| 阶段 | 验收范围 |
|---|---|
| T04b | 临时数据库夹具验证 §5.13 消费者。覆盖两类重载失败均保留原游标和有效快照、恢复后推进、候选水位前后并发提交及通知遗漏后轮询补读。验证整数 `1` 通过、`1.0`、`1.5` 和 `bool` 被拒绝。 |
| T03 A1 | 保留原 50 个事件的验收。R-047 将 §3.8 枚举及载荷从 53 项增至 54 项，核对两份清单与运行时注册集逐项一致，验证敏感字段排除。 |
| W3 作业 | 使用实际 API 角色核对跨班、未知、撤权、归档、时间边界、未发布、学生裁剪、游标换页与筛选。验证教师创建和激活、管理员修改、超限与 null 拒绝、审计字段白名单、无变化不写、失败回滚及无假通知。 |
| W3 准入 | 按 §2.5 用独立连接验证首次竞争、同键并发与重启重放、异作业冲突、退班及下架竞争、尝试暂占与释放。同键重放负测覆盖退班、账号撤权及原会话关联不一致，验证不返回会话视图、不新增业务行或事件。管理员收紧后跨作业争最后一席，核对 202 与 429、存量不变、额度恢复、日志会话仅一条推演和启动事件。 |
| W3 分期重放 | 用真实 HTTP 验证日志新建与两类场景同键回读。独立确认当前会话状态、原订阅地址、两个显式 null、不返回历史任务与容器信息。退班、撤权、关联不一致、无效输入及同键异作业仍按原规则拒绝，不得被 503 覆盖。 |
| W3 分期拒绝 | 授权有效且未命中重放的 Web 新建，即使尝试或活动名额已满仍为固定 503。核对错误信封、无自动重试和无外部调用。独立连接对照请求前后的作业、场景、会话、摘要、任务、推演、沙箱、事件与配额占用，确认无写入或通知。保留日志场景 409/429 与真实沙箱后续专项验收。 |
| T03 A2-1 · 事务锁与权限 | 用独立临时库连接按 API、worker、sandbox manager 的实际权限验证 §2.5–§2.6。保持低 `seq` 事务未结束，确认后续写入者在锁释放前无法取号或提交，释放后顺序可读。覆盖业务与事件同事务提交或回滚、回滚空洞，以及 worker、sandbox manager 对 `events` 的 INSERT-only 授权。验证共享写入入口拒绝缺失必填字段、必填字段为 `null`、类型不符、违反既有安全限制及 `policy.masked` 以 `student` 写入，且均不取号、不插入。验证可空字段省略、显式 `null` 及合法非空值均可写入。记录各写入角色覆盖情况及锁等待对吞吐和尾延迟的影响。 |
| T03 A2-2 · 提交后通知与故障 | 验证仅在确认业务提交后才发送通知，回滚无通知。PostgreSQL 确认通知操作提交后返回 `notified`。通知提交未获确认时返回 `missed`，由授权连接查证业务变更和事件均已提交，验证业务未自动重放。 |
| T03 B | 通过实际 SSE API 和真实 PostgreSQL 验收 §3.7，使用 `cyberlab_api` 权限读取，以独立连接写事件或变更授权。覆盖学生、教师、管理员的授权与拒绝，至少两个班级及 `session_id IS NULL` 的事件，学生退班后访问本人既有会话，以及 SQL 在取批前过滤范围和可见性。流内分别触发 JWT 过期、改密、账号禁用、DB 角色变化和范围失权，验证结束流与重连时重新鉴权和授权。覆盖无头初始水位前后并发提交与空表、批量重放与序号空洞，以及合法游标 `0`、前导零、上界、超前和非法游标空值、重复、非 ASCII 数字、负号、空白、位数或数值超界。验证实际通知唤醒、通知遗漏和乱序后的 1s 轮询补读，以及断线携旧游标续读的顺序与完整性。 |
| Classes 读取 | 用迁移后的 PostgreSQL、实际 API 数据库角色和真实鉴权，验证两班、三角色的列表和详情范围，受限角色外班与未知班同一 403，授权范围内的 404，`role_view` 缺省、匹配、错配、非法和管理员显式传值，字段筛选与分页，退班后的班级列表、详情和本人既有会话读取。 |
| Classes 教师写入 | 验证成员批处理原子性、现有 active 行不变、复加保留首次加入时间、重复移除保留时间、归档阻写及并发成员变更。验证四路由携任何幂等头均无写且不回显（含空值、重复），POST 省略 `term` 和显式传 `term: null` 均成功，查库为 SQL `NULL`，响应包含 `"term": null`。验证 PATCH 省略 `term` 保留原值、显式传 `term: null` 清空，以及 POST/PATCH 非空 `term` 的 32／33 码点边界（含非 BMP 字符）。从运行时 FastAPI OpenAPI 核对 `ClassCreateRequest.required` 不含 `term`，该属性允许 `null`，字符串分支 `maxLength` 为 32。 |
| Classes B01–B04 | 用迁移后的真实 PostgreSQL、实际 API 数据库角色和真实鉴权验收。对本班教师和管理员分别移除归档班的 `active`、`removed` 和未知成员，均返回 409 `CONFLICT`，活跃班未知成员返回 404 `NOT_FOUND`。验证授权先于幂等头检查，授权成功时带幂等头先返回 400 `VALIDATION_ERROR`，并查库确认各错误分支无班级、成员或事件写入。通过 POST/PATCH 验证 `name` 的 1／128 码点成功边界（含非 BMP 字符），空字符串、129 码点和 `null` 均返回 400 `VALIDATION_ERROR` 且无写入，PATCH 省略 `name` 保留原值，空格在响应和数据库中原样保留。验证建班返回 201 `ClassView`，其 `class_id` 符合 `cls_{ULID}` 且与数据库一致。验证首次添加、复加、整批均已 `active` 的请求均返回 200 `ClassMemberView[]`。 |
| Classes 管理员写入与审计 | 逐一验证三条管理员写路径的实际变更与一条事件同事务、失败回滚且无通知、确认提交才通知、通知未确认仍保留已提交记录。验证无变化和教师写入均无管理员事件，以及事件类型、信封、载荷和 admin 可见性校验。 |
| 四维权重 | 迁移后 PostgreSQL、实际 API 角色与真实鉴权覆盖两班三角色、归档、幂等头、撤权、精度与和、时间必填可空、将来与过去、同刻决胜、班级回退、同值重试、并发首写及全局写。独立连接核对提交可见性、唯一标记与版本、历史保留、管理员事件及载荷、审计失败共同回滚、提交确认后通知与教师无管理员事件。 |
| 配置与恢复 | 验证 41 键种子、边界、关联约束、三入口交叉失效、并发冲突、权限撤销、旧值归档、可见性、重启后恢复、损坏拒绝、整批回滚及通知丢失补读。CSV 须覆盖动态最小密码长度 128。 |
| 通用配置阶段 | 验证实际管理员 PUT 写库、事件提交和 `ConfigService` 热加载的完整链路。 |

### 5.5 Dispatcher 任务调度（D-06：默认实现方案）

- 队列：`agent_tasks`；`SELECT ... WHERE status='queued' ORDER BY priority ASC, created_at ASC FOR UPDATE SKIP LOCKED LIMIT n`。
- 串行：同 `(session_id, agent_kind)` 用 PostgreSQL advisory lock；不同智能体并行。
- 重试：默认 2 次，退避 1s/3s；超过 `max_attempts` 置 failed；错误码落 `error_code`。
- 超时：`timeout_seconds` 到期 watchdog 取消并置 failed/`AGENT_TIMEOUT`。
- 幂等：`(requester_id, idempotency_key)` 唯一；重复返回既有任务；规范化 payload 不一致 409。
- 重启：`running` 默认重置 `queued`（丢失评估固定任务须先按 §5.7.2 核实结果和剩余次数）；`started_at` 超时且无心跳的 running 由 watchdog 回收。
- 取消：API 置 `cancelled`；worker 检查点退出；已产生事件保留；任务状态变化写 `task.*`。
- **以上为当前采用的默认实现方案，非 brief 已确认基线（D-06）。**

### 5.6 Sandbox Manager 生命周期状态机（C-01/C-02/C-13）

```mermaid
stateDiagram-v2
  [*] --> provisioning: 先提交本代创建意图和占位，再创建适用资源
  provisioning --> ready: 容器启动、健康检查及代理接入成功（range）
  provisioning --> failed: 启动失败/120s 超时/网络失败
  provisioning --> stopping: 取消或配额回收
  ready --> running: 首次成功 /range 或终端 WS（原子幂等）
  ready --> ready: 合法续租不激活会话
  ready --> failed: 本代 range 确证丢失，未进入停止且无既定结束原因
  running --> failed: 本代 range 确证丢失，未进入停止且无既定结束原因
  ready --> stopping: 心跳超宽限或 TTL 到期
  running --> running: 心跳/WS 活动帧续租
  running --> stopping: 学生结束/心跳失败/TTL/管理员回收
  stopping --> destroyed: stop 10s + remove force + network remove 成功
  stopping --> stopping: 清理失败，退避重试最多 3 次
  stopping --> orphaned: 重试耗尽
  failed --> failed: 残留清理中，删除失败按 §5.7 退避重试
  failed --> orphaned: 清理重试耗尽仍有残留
  failed --> destroyed: 已登记残留经后续清理核实全部释放
  orphaned --> destroyed: 对账任务后续清理
  destroyed --> [*]
```

- **C-01 心跳状态范围**：`ready`/`running` 均可续租；`SANDBOX_NOT_READY` 仅指 `provisioning`/`stopping`；`destroyed`/`failed`/`orphaned` 返回明确终态错误（`SANDBOX_DESTROYED`/`SANDBOX_FAILED`/`SANDBOX_ORPHANED`），不混为未就绪。
- **C-02/C-13 会话激活**：沙箱 ready 但未建立终端/HTTP 时，session 仍为 `provisioning`；首次**成功**的 `/range` 请求或终端 WS 连接触发 `sandbox ready→running` 与 `session provisioning→active`，服务端在同一事务原子执行且幂等；鉴权失败/端口白名单失败/代理连接失败不触发。日志场景创建即 `active`。
- Dashboard 分别展示 `session.status` 与 `sandbox.state`；不得用一个字段推断另一个。
- 会话与沙箱联动：

| 事件 | session.status | sandbox.state |
|---|---|---|
| 创建 web_attack 会话 | `provisioning` | 行创建，`provisioning` |
| 沙箱健康但未连接 | `provisioning` | `ready` |
| 首次成功终端//range | `active` | `running` |
| 沙箱启动失败 | `failed`（不消耗尝试） | 初始 `failed`，有残留按下文清理 |
| 学生结束/give_up | `completing` | `stopping`→`destroyed` |
| 评估完成 | `completed` | `destroyed` |
| 心跳/TTL 回收 | `aborted` | `stopping`→`destroyed` |
| 日志场景 | `active`（创建即） | 无 sandbox 行 |
| range 确证丢失 | §5.7.2 交接期间冻结，随后保留原会话为 `aborted` | 原行 `failed`，残留按下文清理 |
| 清理核实后重新准入（§5.7.2） | 关联的新会话 `provisioning` | 新 range 行和新实例代次 |

- **失败与清理的先后（R-060）**：§4.1、§4.2、§5.7 的启动失败、超时、网络或代理失败先记原始失败。会话保持 failed，不消耗尝试。容器丢失仍按上表保留 aborted 会话。清理结果只改变沙箱台账，保留原 sandbox.failed 事件及失败原因。
- 初次失败处置已核实无残留时，沙箱终态保持 failed。已登记残留需后续清理时，清理期间保持 failed，释放核实后转 destroyed。删除重试耗尽仍有残留时，清理失败优先，台账必须从 failed 转 orphaned，按 §5.7 留痕告警。其后仅对账确认全部释放才转 destroyed。
- 清理中、orphaned 或结果未知均保留对应沙箱占位，禁止重用或重建。图表中的重试、重建入口须以实际无残留且相应终态提交可见为前提，按 §5.8.1 仅退还一次占位。

### 5.7 异常兜底矩阵（含网络与终态）

| 异常 | 检测 | 动作 | 结果 |
|---|---|---|---|
| 启动超时 | provisioning watchdog 120s | stop+remove force+删网络 | `sandbox.failed`，SSE 重试，不消耗尝试 |
| 启动失败 | create/start 异常 | 清理残留容器与网络 | `sandbox.failed`，`SANDBOX_START_FAILED` |
| 网络创建失败 | network create 异常 | 中止 provision，清理已建资源 | `sandbox.failed`，`SM_NETWORK_FAILED` |
| 代理接入失败 | network connect 异常 | 视为启动失败，清理 | `sandbox.failed`，可重试 |
| 心跳失败 | 超宽限 180s（可配） | 回收容器+网络 | `session.aborted`，`sandbox.destroyed` |
| WS 活动帧 | 已认证终端有效帧 | 续租 `lease_expires_at` | 仍以租约为最终依据（C-03） |
| TTL 到期 | `lease_expires_at` 严格早于锁后数据库实时时刻（§5.7.1） | 强制回收 | `session.aborted`，reason=ttl |
| 容器缺失 | 活跃实例确证丢失 | 标 failed、写事件、清理残留 | range 按 §5.7.2 保留旧会话，清理核实后重新准入 |
| 删除失败 | remove/network remove 异常 | 重试 3 次（1s/3s/9s） | 仍失败 `orphaned`+告警 |
| 孤儿网络 | 对账发现无活跃 sandbox 行 | 断开端点+删除网络 | `network_reclaimed=true`，事件留痕 |
| 平台重启 | 启动对账 | 无记录删容器+网络；缺失标 failed；存活收养 | 无僵尸；running 任务按 §5.5、§5.7.2 恢复 |
| 配额满（沙箱） | 创建前计数 | 429，不创建 | `QUOTA_EXCEEDED` |
| 活动会话满（默认 2） | 创建事务计数 | 429，不建 session | `QUOTA_EXCEEDED`，details.scope=`active_sessions` |
| 票据过期/已消费 | WS 握手校验 | 关闭 4401 | 前端重新申请 |
| 终态心跳 | 状态机检查 | 409 明确终态码 | 前端停止心跳 |

#### 5.7.1 生命周期并发、租约与异常恢复（R-062）

US-002、US-009、US-019～021，M-01、M-02。本节为逻辑约束，适用于 §4.1、§4.2、§4.6 与 §5.6–5.8。图中时间常量为默认值，按 §5.13 读取。仅设计及 R-061 范围的离线合成验收，不开放 Web 新建，不接入真实运行时。日志会话不产生沙箱，code_exec 仍按 §3.10 使用临时实例，不套用 range 租约。

**实例身份与并发边界**

1. 一次实际创建对应一个不可复用的实例代次。原意图重放使用原代次，重启不换代。每次获准的新实例即使复用同一台账行，也必须区分于此前所有代次。会话、沙箱、类型、属主、场景版本及代次是完整归属依据。容器、端点、网络只与经核验的当前实例关联，不能凭名称、行主键、单个标签或最近一次回调认领。
2. 创建前先在同一事务内判定幂等、学生与主机配额、登记本代创建意图及占位、保留创建时限和配置快照，按 §5.4 写相应事件。事务提交可证后才能触发外部副作用。并发争抢最后名额只允许一个占位，同一意图不重复计数。沿用 §2.5 的准入串行和 §5.8.1 的独立配额口径。
3. 同一代次的创建结果、续租、停止、超时、回收与对账按锁后状态串行判定。预读仅定位，等待后用新语句复核当前授权、关联、代次、状态、操作资格及期限。数据库判定使用获锁后的数据库实时时刻，禁止以请求到达时间、事务开始时间或客户端时钟替代。涉及多资源时保持一致锁序，事件取号最后执行。
4. 外部操作分为提交意图、执行、核验后提交结果三个阶段。不得以跨外部调用持有数据库锁代替恢复协议。提交结果时重新验证同一代次和意图仍有效。重复或过时的成功、失败、定时器、连接及凭据不得变更新一代、覆盖终止原因、延租、再写事件或退还占位。
5. 停止意图一经提交立即禁止接入、激活、续租或重新收养。与启动竞争时，迟到资源按原代次进入清理核验，不得重新置为 ready。与续租竞争时，若续租已先提交，过期扫描必须重读后再判定。多种停止原因竞争时保留首个合法提交的原因。

**分代持久化契约（R-063，§2.2 第 9 表的逻辑明细）**

沿用 SM 对沙箱台账的生命周期写入职责。以下为目标逻辑记录和完整性条件，不假定现有列、索引或授权已支持。时间为 TIMESTAMPTZ，秒数为整数，标识沿用原类型，新代次和意图为不可复用 UUID。除明确尚未发生或不适用的值外均必填。

| 记录 | 逻辑列和约束 |
|---|---|
| 台账当前指向 | 保留 sandbox_sessions 的主键及每会话每类型唯一性。current_generation 与 sandbox_id 组合外键指向下行，禁止单独按 generation 换绑。台账现态、资源和期限只投影当前代，同事务维护。 |
| 实例代次 | generation 主键，(sandbox_id, generation) 唯一，sandbox_id 外键回台账。session_id、sandbox_kind、student_id、scenario_id 与台账一致，scenario_version 与原会话一致。归属一经提交不可改，首次登记与台账指向在同一提交点双向校验。 |
| 创建快照 | 每代恰一份，随创建意图写入 provisioned_intent_at、原 image_ref、cpu_cores、memory_mb、pids_limit 和适用的 start_timeout_seconds、lease_ttl_seconds、lease_max_seconds、heartbeat_grace_seconds 及学生分类和主机配额值。按 §5.13 验值，后续不覆盖。 |
| 生效期限 | range 首次 ready 固定 ready_at=T0。保留 last_heartbeat_at（无则空）、lease_expires_at、effective_max_seconds、effective_grace_seconds 和适用配额。初值来自创建快照。每次成功续租在对应意图保留本次判定时间、生效配置值和到期结果，同事务更新当前值。 |
| 实例进度 | state 按 §5.6。stop_intent_id、stop_reason 在首次合法停止时固定，原失败码与失败时刻独立保留。container_id、端点归属、network_name 按本代实际资源分别绑定，未取得的标识为空，不以空值证明不存在。 |
| 占位 | 每代登记一次 reserved_at，released_at 初始为空，每个 sandbox_id 至多一代未退占。占位按未退占代计数，与可用状态无关。退占后只允许查询历史，不复用代次。 |

**意图、执行与恢复**

1. 操作意图以 intent_id 为主键，外键 (sandbox_id, generation) 指向本代。固定 operation、已认证 caller、原请求去重标识、登记时间和经核准的非敏感参数。按 (caller, operation, 原请求去重标识) 唯一反查原意图，内部操作使用持久的逻辑触发标识，不能因重启另生请求。一次对账涉及多代时按代拆分触发标识。
2. 每代唯一创建意图。停止、资源步骤和关联结果均按 (generation, intent_id) 引用同代唯一键。重放先复验调用权限和全部原绑定，同键异载、异代、错序或无法证明等价时拒绝。已提交仅回读允许返回的原结果，未决只进入核验，不能据旧结果重新授权或执行。
3. 意图状态区分已登记、已领取、结果待核、已完成和已失效。完成时固定结果码、提交对应的状态及必要结果引用，保留去重与终态证据，不以新结果覆盖旧记录。机密或业务内容只可依既有授权来源核对，不能为去重复制原文或另采摘要。
4. 每个外部步骤记录 (intent_id, step, attempt_no) 主键、执行权序号 epoch、领取与收回时刻、执行结果及核验时刻。step 限原操作适用的资源步骤。同一步同轮只允许一名有效执行者，重新领取须先按下文核实旧执行权已终止，保留按该复合键与 epoch 唯一的历次领取证据。
5. 清理按本代唯一清理意图统一编号，首次为 0，重试为 1–3。每轮登记同代子意图，父意图与轮号唯一，各资源步骤共用该轮。保留确认失败时刻、已用重试数和 next_attempt_at，区分待核、已释放及经核实不适用。耗尽后按 §5.6 对账，引用原清理事实，不重开轮次。
6. 按代和步骤在锁内收回旧执行权并递增 epoch。发出操作前、写回结果时均核对有效领取、代次、意图和 epoch。旧执行者的迟到写入不得生效。数据库收权只阻止旧写回，不能单独证明外部动作已停止。
7. 恢复必须独立核实两项事实。原执行者已停止或已可靠失去继续发出操作的能力，且外部执行侧原先接受的操作均已结束或确证未执行。按原领取保留收权依据类别、执行侧终结结论及各自核验时间。两者须可与本代原操作对应，不能由失联执行者自行确认。
8. 超时、进程重启、锁释放、单次空清单均不足以证明无在途操作。缺独立证据时保持隔离和计额，禁止接管执行、退占或换代。核实后再检查实际资源，未执行才允许恢复原步骤，已执行只核验结果，不确定继续关闭。
9. 在同一事务锁定本代，核对全部领取均已终结、资源逐项释放且无未决操作，以 released_at 仍为空为条件一次性记退占，与终态及应写事件一起提交。只有独立可见的提交才允许后续使用空出名额。复用 code_exec 台账须先确认旧代已退占，原代历史保留。

**range 的时间判定**

- 启动期限从本代登记 provision 意图的数据库时刻起算，使用创建快照的 sandbox.start_timeout_seconds。达到期限仍未满足 ready 条件按启动超时处理。排队重放、进程切换和部分成功不重置起点。
- 仅健康且代理接入成功、锁后核验未超时，才在提交 ready 的事务内记录租约起点 T0。初始到期取 T0 加创建快照 TTL，且不超过 T0 加当次租期上限。尚无心跳时宽限从 T0 起算。首次激活、重连、重启收养均不改变 T0 或创建快照。
- 记 T 为本次锁后判定时刻，H 为上次已提交的合法心跳或已认证有效 WS 续租信号时间，无则取 T0。仅 ready 或 running 的当前实例可续租。按 §5.13 在下次心跳或续租时读取新的上限、宽限和相应配额，使用同一份有效配置，TTL 仍取创建快照。定时回收按最近一次 ready 或续租生效的期限判定，不以配置变更通知直接销毁实例。
- 同一 T 分两阶段判定。第一阶段只取已提交的 lease_expires_at、上限与宽限。若已越界即固定原因并停止判定。仅第一阶段通过的续租进入第二阶段，按本次适用的新上限与宽限复核，不以新配置挽救旧超时。
- 各阶段中 T 严格晚于适用的到期时刻或 T0 加上限为 ttl，严格晚于 H 加宽限为 heartbeat。仅同阶段双超优先 ttl。旧阶段只超宽限时，即使按新上限也已超时，仍归 heartbeat。等于租约或宽限边界不算越界，任何延长不得超过绝对上限。
- §3.10.1 的凭据、挑战和 ACK 独立要求当前时刻严格早于失效时刻。等值即拒绝，不能因租约尚未越界放行。比较时不把当前时间向下取整延长有效期。
- 续租通过时到期时刻为 T 加原 TTL 与 T0 加适用上限两者的较早值。不得累加旧剩余租期，extension_seconds 不得绕过既定 TTL 或上限。核准的活动时间、适用期限与 sandbox.renewed 同事务提交。相同续租意图重放不得以新的 T 再续一次。无效帧、失权、过期或未提交的请求均不刷新 H。
- 到期处理沿用 §5.6、§5.7 的 stopping 路径与会话联动，事件原因 ttl、heartbeat 分别对应会话 end_reason 的 ttl_expired、heartbeat_timeout。首次访问成功的判定及两表原子转换仍受 §5.8.1 前置约束，不能以心跳、凭据签发或健康检查替代。

**清理、崩溃窗口与重启对账**

- 正常回收先持久化停止意图及归属和原因，按 §5.6 进入 stopping。启动失败与资源丢失沿用 failed 分支，保留原始失败证据。按 §5.8.1 分别核对容器、代理端点和专属网络。任一步未核实均不得宣称整项完成，不影响其他代次的受管资源。
- 删除首次失败后，依 §5.7 分别等待 1、3、9 秒再试。以每次已确认失败的数据库时刻为退避起点，保留已用次数、下次最早执行时间和未完成步骤。每轮执行前先登记该次意图，重启不得重置、跳过等待或并行重复同一次尝试。正常重试与后台对账不得各自再领一套三次预算。
- 进程在操作发出后失联时，先排除旧执行者仍可改动资源，再核对该次意图与实际结果。已完成的步骤不得盲目重做。能证实失败才按该次失败推进，不能确定时保持不可用和已占用，不推断成功、不换代。退避期间重启只等剩余时间，到期只处理当前应执行的一次。
- 三次重试耗尽仍有残留，有台账时按 §5.6 进入 orphaned，保留占位和既有告警。后续对账只处理核实归属的遗留资源，不重新开启原自动重试周期。没有台账时不伪造行、会话或归属。来源不明的资源不得收养或误删，相关容量不能证明安全时停止新增准入。
- 启动及定期对账交叉核对持久意图、台账和实际受管资源。被中断的创建先查是否已有同代资源，确证未执行且仍在启动期限内才可按原意图继续。已存在则核验当前代次及健康、隔离与代理条件，不重复创建。确认活跃实例丢失走 §5.7 的缺失分支，查询暂时不可用不等同于丢失。
- 仅原 ready/running、归属唯一、租约和授权仍有效、无停止或清理意图且安全条件可证时，允许原状态收养。不得重新发放完整租期、重放激活或重置重试计数。stopping、failed、orphaned 只依当前清理进度恢复。发现迟到资源须重新隔离核验，禁止令已终结实例重新可用。
- 外部操作完成但数据库结果未知时，先从独立已提交视图核实本代结果。状态、对应事件和占位释放判定须同事务一致，事件通知在提交后进行。已提交只补读，未提交须重验实物再补齐结果，不因通知失败重复清理。保留 §5.6 的 failed 无残留与后续清理转 destroyed 两种结局。
- 仅原执行者不再可能产生迟到资源、全部适用资源确已释放、无未决副作用且终态提交可见，才对本代退还一次沙箱占位。202、停止意图、单个删除成功、会话终止或事件通知均不能单独释放。占位未决时禁止重用台账行。活动会话配额与尝试次数继续按各自契约计算。

**验收与实现前置**

- 离线样本按同一代次和故障阶段配对。覆盖锁等待越过期限、到期等值与超界、快照与热更新、首次心跳、双重续租、停止与续租竞争、旧代迟到、重复回调和错误绑定。分别断言到期时间、原始原因、状态、事件及占位无越权推进。
- 逐项覆盖意图未提交、意图已提交但未执行、外部部分完成、结果提交不明、通知遗漏、各次退避中断、重启重复对账、清理耗尽与后续收敛。核对同一代次不会重复创建、重复退占或误删其他实例。缺证据不得判通过。离线结果不代表真实隔离、清理或容量达标。
- §2.2 旧行缺代次、快照或历史进度时禁止从当前配置、最近回调、标签、JSON 或计时器猜补。实施前须审定兼容迁移、完整性校验及新旧写入切换，隔离旧写入者，逐代核实既存资源和占位。不能证明归属或排除旧副作用时不得视为空闲。
- 台账与多角色可读记录不得存放控制协议机密、挑战、票据、收据、签名或业务内容。短时控制证据按 §3.10.1 单独处理，不进入分代历史。目标物理映射见 §2.4.3，实施时调用绑定和权限迁移须另行审定。
- 首次访问可信通道与原子转换按 §3.10.1。恢复流程不得绕过权限和代次校验，不得以收养名义复活中止会话。无法核实前置条件时保持相应能力关闭。

#### 5.7.2 已确认丢失后的关联重建（R-062，P0-2）

US-009、US-019、US-021，brief §8 A-12、C-05。仅适用于已就绪或运行中的 range 实例确证丢失。此处的“重建”指清理核实后重新准入并创建关联的新会话和实例，取代原地复用 range 行的旧描述。启动失败、正常结束、心跳或租约到期及 code_exec 行复用保持各自规则。

1. 按 §5.7.1 核对当前代次、完整资源清单和持久意图。仅在原实例确已丢失且没有其他已生效的结束原因时，由有权主体保留原会话为 aborted，end_reason=sandbox_failed，记入 session.aborted（reason=sandbox_lost）。原沙箱首次记 failed 和 §4.6 的内部错误，追加 sandbox.failed，后续残留走 §5.6 清理分支。丢失确认与清理完成是两个判据。发现重复或旧代结果不得重复中止、入队或退占。
2. 保留原会话 ID、attempt_no、证据、任务、原评价与事件。按 A-12 对中止会话自动评估，同一会话至多一份评价，已有结果不得覆盖，缺证据按原规则留空并转复核。原评价的处理与新会话独立，迟到结果只能关联原会话。不得删除旧证据、将旧会话改回活动态或把原分数继承给新会话。
3. 410 SANDBOX_LOST 只说明已授权查询的实例丢失。查询、对账、旧创建请求重放均不触发自动重建。旧代仍可产生副作用、资源归属不明、清理未完、占位未退或终态提交未经独立核实时，禁止重建。仅核实 §5.7.1 全部释放条件后，才允许本人重新申请。清理完成不自动授予新访问权。
4. 重新准入遵循 §2.5、§3.3.6 的锁序、当前身份、有效成员、班级、同一作业与场景、开放时间、发布状态、尝试及配额检查。锁后重验原丢失事实、清理结果和新旧关系。使用新的请求标识，原请求标识只能按原幂等规则回读。已合法受理的新请求重放只返回对应的新会话，不再计次或创建。不同请求竞争同一丢失来源时只能建立一个直接后继，不得并发分叉。
5. 新旧关联、新会话、编号、请求去重及该次准入事件与任务须在同一事务提交，失败全部回滚。后继使用独立 session_id、sandbox_id、实例代次和凭据，按新准入确定场景版本与配置快照。每次关联必须同属一个学生、班级、作业和场景，禁止错绑、自关联或环路。后继再次丢失时只能从该次新丢失事实重新判定。
6. 旧 aborted 不占尝试，建立关联本身不扣次数。新会话编号按全部历史最大值加一，旧编号不回收。新会话按正常规则计次，provisioning、active、completing 暂占一次，完成或主动放弃只计一次，failed 或 aborted 不占用。活动会话和沙箱资源各按现有约束校验，不允许借重建绕过配额。
7. 离线合成验收覆盖误报丢失、旧代迟到、清理未决、旧请求重放、跨人或跨作业错绑、锁后撤权、竞争最后名额、并发后继、编号不复用及历史评价保留。分别核对实例、尝试、任务和事件，不能以新实例成功掩盖旧资源残留。

**丢失交接（R-063，两个提交点）**

1. SM、worker、API 按 §3.10.1 共用会话和沙箱键事务锁。学生结束、管理回收、到期、激活和丢失均须检查双方已提交的原因及未完成的交接。先成立并提交的合法结束或停止优先。不能只依据仍显示 active 的会话抢占原因。观察到已先提交的结束或停止时仅按原原因清理，不另记丢失。
2. 第一个事务由 SM 在锁后重查 ready/provisioning 或 running/active、无结束或停止、未超期、无未决资源变更及不可恢复的本代缺失。超期按 §5.7.1 处理。确证后写一次性丢失事实，按 generation 唯一绑定 loss_intent_id、原 session_id、sandbox_id、原状态和 lost_at，原因固定 sandbox_lost。同事务记 failed、SANDBOX_NOT_FOUND 和 sandbox.failed，失败全部回滚。SM 不写 sessions 或任务。
3. 事实一经提交不可撤销，不因后续清理、退占或投递失败消失。台账保留可经 §2.6 只读核对的丢失关联，不包含协议证据。从此拒绝原会话的接入、续租、证据变更和其他结束，待交接仍按数据库状态计活动会话。丢失后清理不替代中止。
4. Dispatcher 所在 worker 在启动和周期对账时按 (lost_at, generation) 分批扫全量已提交的 range 丢失关联，对照原 sessions 的交接标记。每轮重新覆盖未完成项，不依赖事件读权、通知、仅扫描 failed 或一次性游标。单项异常不阻塞其他来源。不得把读取失败当作已处理。
5. 第二个事务由 worker 锁原会话再核对原沙箱、代次与不可逆事实，锁后新语句复核原归属、配对及既定原因。仅原会话匹配且未被中止时，按该事实写 status=aborted、end_reason=sandbox_failed、ended_at=lost_at、唯一 loss_intent_id 引用，封存原证据，按 §2.5 追加 session.aborted。此为既有系统恢复职责，不冒用学生交互授权。
6. 同事务核实原会话、丢失事实及评价归属，按 §5.5 串行核对同组任务。无合法评价、无固定键任务且无异键在途时经 Dispatcher 唯一入队。R-063 明定沿用 §3.3 日志评估的创建参数：task_id=tsk_{ULID}、status=queued、priority=5、attempts=0、max_attempts=2、timeout_seconds=30。按 §3.8 在中止事件后写 task.queued，不由 SM 执行或日志任务消费。
7. 固定绑定为原 session_id、requester_id=原学生、agent_kind=evaluator、task_kind=agent_run、幂等键 `sandbox-lost-evaluation:<session_id>`、input_json 仅同值 session_id。复用须核对全部绑定、优先级、重试上限与超时，不重置已用次数。仅同一 queued/running 可复用。异键不冒认、不覆盖，若仍在途则待其终结后锁内重核，仍缺评价且无固定键任务才按第 6 项入队。
8. 交接成功只表示原会话已中止、标记及当次应写任务与事件均已提交，任一写入失败则第二事务全回滚，首次提交仍有效。相符评价始终保留，只有核实评价才算已评。固定任务 failed/cancelled 可完成交接，保留终态，缺评价列待补评。禁止复活、换键自动重排或把 aborted 改回 completing、completed。
9. 第 4 项重扫也覆盖已交接但缺评价的来源。固定键异载、成功无评价或绑定矛盾保留可发现的待核事实，不冒认任务或标已评。核实纠正后按原事实复核，缺交接才补交接，已交接不重发中止事件。待补评仅按既有授权和重试条件处理，不伪造 evaluation_id、成功响应或 evaluation.retry_requested，不能满足时保持待补评。
10. 提交未知先独立核实，未提交按原事实续办，已完整则无副作用。验收两次提交前后崩溃、清理先完成、通知遗漏、并发重扫、固定参数、异键在途与终结、失败取消、成功缺评、冲突纠正、事件回滚、原分保留和越权补评拒绝。

**丢失评估领取与恢复（R-065，US-009、US-026、M-01）**

- 仅适用于上述第 7 项固定绑定的任务。max_attempts=2 表示首次领取外最多再重试两次。attempts 记录已提交的领取次数，与学生尝试编号无关。初建 queued 为 0，每次锁后核实仍可领取才将 queued 改为 running、attempts 加一并写 task.running，同事务提交，回滚不计。
- attempts 为整数。queued 允许 0–2，running 和 succeeded 允许 1–3，cancelled 允许 0–3，failed 允许 1–3。普通失败前两次依 §5.5 退避 1、3 秒再领，第三次失败终止，超时可提前失败。取消不退次数。越界或状态错配按第 9 项待核，不复用或补造次数。
- 重启例外。先排除原执行者继续提交的可能，再从独立已提交视图核实原任务、本次领取及评价。未知保持隔离待核，不重领、不推断失败。已有终态或评价按第 8–10 项保留核验。仅已证实本次未成功且仍可重试的 running 按 §5.5 重排，保留已用次数。第三次领取已耗尽，禁止再排队或第四次领取，确证失败则置 failed 并在缺评时列待补评。

**来源与准入（R-063，目标模型）**

- 本节不改变 §3.3.6 的分期拒绝。当前请求模型不接收重建字段。未来仅在原 POST /sessions 的 StartSessionRequest 同步扩展可省略的 `rebuild_from_session_id?: string`，对应 Pydantic 为省略时不提供、显式提供仅接受非空严格字符串，拒绝 null。该值仅为原会话标识，不接受学生指定代次、班级、分数或清理结论。普通请求省略，不自动挑选来源。
- sessions 同名列为可空、不可更改的自引用外键，删除受限，非空来源唯一。仅新行可指向已提交且完成交接的旧行，禁止自指，并按同一归属校验新 attempt_no 大于来源编号。原行的 loss_intent_id 唯一且须指向相符的原代事实。关联通过后继反查，不在旧行回填可变指针。
- 继续使用 §3.3.6 的学生与 client_request_digest 唯一键。来源是必须逐项比较的请求语义，不拼入摘要，不另开去重空间。无来源与有来源不同。旧请求不带来源仍仅回读旧记录，不能用旧键发起重建。
- 先按 §3.3.6 鉴权、输入及本人范围定位，在学生事务锁后先锁来源会话，再按既定相对顺序锁准入资源及原沙箱与丢失事实，最后才取事件锁。只读台账用 §3.10.1 的共用事务锁。等待后复核当前权限、作业窗口、归属和请求绑定。未知或他人来源统一 403，错作业或场景依 §3.3.6 拒绝，不披露来源详情。
- 当前授权和关联通过后先查重。同键异作业或异来源返回 409 IDEMPOTENCY_CONFLICT。同键同来源只回读相符后继，不再查剩余名额或创建。未命中再检查分期开关、丢失交接、清理与退占提交及后继唯一性。不具备恢复资格或已有不同请求的后继返回 409 CONFLICT，次数与配额仍按原规则。
- 新建时同事务锁内完成 §3.3.6 与本节第 5 项，等待后重验，提交才返回原 202 结构。唯一冲突全回滚，重新授权查重，不能以换键或换编号重试绕过。未通过验收前保持 Web 新建关闭。激活函数不得用于中止、重建或改分。

### 5.8 安全红线落地检查

1. 靶场容器只接 `range_internal_{sandbox_id}`（每会话独立，internal=true），无 published ports、无 host 网络、无外网；code_exec `network=none`。
2. flag 明文不进 LLM、事件、日志、报告；DB 只存摘要；输出打码；**flag 必须文件注入，禁止 env 注入**（见 §5.15/§5.17）。
3. Docker socket 只挂 `sandbox_manager`；其余容器不挂。
4. 容器非 root 运行应用、`cap_drop=ALL`、`no-new-privileges`、只读根、`/tmp` tmpfs、限额。
5. 终端/HTTP 经代理与短期凭据；`/range` 用签名 Cookie；不默认暴露宿主机端口；票据一次性消费、日志脱敏。
6. 镜像固定 digest；运行时禁止公网拉取；发布前扫描。
7. 平台不主动扫描/攻击真实网络。
8. 学生只能访问本人会话/沙箱；教师限本班；管理员操作审计；鉴权每请求回查 DB role/status。
9. LLM 只收批准数据；Sanitizer 强制、fail-closed。
10. PolicyGuard pre/post 必启；提示阶梯与冷却服务端强制；学生仅见脱敏拦截事件。
11. 代码执行只在无网临时沙箱，限 CPU/内存/时长/输出；仅 active 会话；v1 无文件上传接口（C-09）。
12. 密钥放 Docker secrets；登录/flag/接口限流；DB 分层最小权限。
13. LLM 输出视为不可信，不直接触发工具/命令。
14. Markdown/HTML 注入防护；CSV 防公式注入（文本前缀）。
15. **flag 注入验收测试（遗漏-01）**：(a) `docker exec` 以 `player` 用户执行 `env` 不得出现 flag；(b) `player` 用户 `cat` 任意 flag 文件返回 Permission denied；(c) 应用 `app` 用户经特设读取器可取得 flag 并完成校验；(d) 容器内全盘 grep `flag{`（player 权限）无结果；(e) 平台 DB/events/llm_calls/日志无 flag 明文。未通过该测试不得发布场景镜像。验收命令见 §5.17.5；S-11 固化。

#### 5.8.1 W3 隔离与恢复验收（R-060）

适用 US-002、US-003、US-006、US-009、US-019～021、M-01、M-02。按 R-046、W3-00 ADR 和 R-052 仅固化验收要求。没有授权部署、接入真实目标、采集新数据或开放 Web 新建。§3.3.6 分期拒绝、T06 CONDITIONAL、auth 不部署和拓扑变更重验 F4 保持有效。运行时未选定，不接受共享内核风险作为学生环境的默认选项。

**01–03 隔离与唯一受控入口（§1.2、§3.10、§4.2、§5.16）**

- 验收只用相互隔离的合成环境。逐项记录授权路径成功、受限路径被拒和目标侧未收到未授权业务的结果。正对照须能证明同一夹具服务正常，且不放开被测边界。服务未启动、目标无响应、协议栈不可用或仅出现检测记录均不能证明阻断。只记录合成判定结果，不留报文或请求内容。
- 01 按 IPv4、IPv6 分验默认拒绝。逐项覆盖宿主及网关、元数据、链路本地、校园与公网替身、私网、平台与控制面、其他会话和额外网络。禁用的协议栈须证明其在整个生命周期不可用且无替代通路。创建、首次接入、重连、重启收养及撤销期间均不得出现越权窗口。会话网络只允许本会话与受控代理的既定关系，代理多接口不能转发跨域流量。code_exec 保持无网。
- 02 默认拒绝外部解析及转发。若场景确需解析，仅允许本隔离环境中已批准的本地名称和受控解析路径，不得外递。用本地合成对照区分合法解析和未授权解析，验证替代解析路径、加密解析和解析隧道均不能对外通信。解析服务失效不得改走外部服务。无批准解析需求时验全拒绝。不得为验收新增解析服务或查询日志。
- 03 只认当前属主、有效期、沙箱状态与场景声明的代理端口。合法终端与 HTTP 各验一次，覆盖身份错绑、跨会话、过期、一次性票据重放及并发消费、入口撤销、非法方法、地址改写越界和通用代理请求。转发前拒绝的请求不得到达目标、激活会话或续租。销毁或撤权后既有凭据不能继续访问。
- 平台签名 Cookie、认证头、票据和内部凭据只供相应校验端使用，不得转发给场景。只传可证明属于本场景的业务 Cookie，无法可靠区分即拒绝，不凭名称猜测。响应不得设置或覆盖平台凭据、扩展 Cookie 作用域或将导航引出授权前缀。按 §5.16 验请求体限制、超时、过滤与重写。凭据泄露或不确定时停止验收。
- 健康且代理接入成功才可对外 ready。按 §3.10.1 核实请求前授权、成功收据和提交 ACK。已转发的请求可能已在场景生效，若确认激活事务未提交，本请求无激活副作用，不放行响应，不重发业务。HTTP 与 WS 并发时只核算本请求的作用，不否定另一入口已提交的合法转换。
- 激活已提交但 ACK 丢失时，保留合法状态与事件，暂不放行。仅在原有效期内以新 nonce 查证原结果，核实已提交且当前仍获授权、ACK 有效、原连接与响应仍在，才可向原连接放行一次。提交未知不得推定失败或成功，查证不明、失效或断链均关闭，不补提交、不重发业务、不重复激活。代理不得获得数据库权限。

**04 镜像与运行身份（§5.17）**

- 核对批准镜像摘要、运行时及实际进程。按 §5.17 区分引导、受限 helper、应用和学生身份。应用必须在降权后运行，学生不能读取受限文件。镜像静态用户或单次身份输出不足以证明隔离。引导与权限收缩不能同时满足时拒绝采用，不通过放宽能力、可写目录或文件权限解决。
- 核验只读根、受限临时目录、能力清空、禁止提权、Docker socket 隔离、CPU、内存、进程、时限与输出限制。记录系统调用限制、用户命名空间兼容性、磁盘和输出资源有界性的实际证据。无证据时标明缺口，不推定运行时安全或新增配额键。

**05–06 单沙箱回收和既有脱敏（§3.3、§3.8、§4.6、§5.4、§5.6–5.7）**

- 仅验已有管理员单沙箱 force-reap。按当前账号复核管理员和目标，内部 destroy 另验调用方。先授权再查存在性，非管理员 403、管理员未知目标 404、状态冲突 409。202 SandboxView 仅表明已受理。核对当前实例绑定，重复请求、并发结束、到期、续租和旧实例迟到结果不得重复回收、延租已停止实例或影响复用行的新实例。
- 对正常运行的 range 管理员回收，验 stopping 后拒绝访问和续租。管理员导致会话中止时，sessions.status=aborted、end_reason=admin_reap，session.aborted.reason=admin，不覆盖先前已确定的结束原因。code_exec 按 §3.10 单独核验临时实例清理，不连带销毁 range。拒绝批量、跨用户扩权和越界目标。
- 成功须独立核对容器、代理端点及专属网络确已释放，台账和事件一致。仅无残留且终态提交可见后退还对应沙箱占位。清理中、部分失败、归属不明或提交结果未知均不得记作成功或重复释放。code_exec 本无专属网络，network_reclaimed 为 false，不虚报回收网络。日志会话和活动会话配额仍按各自规则验收。
- 依据 §5.7 覆盖启动失败、超时、代理失败、失联、到期、重启、资源丢失与孤儿网络。只处理可核实归属的托管资源。删除失败后按 1/3/9 秒退避重试共三次，耗尽对有台账的残留按 orphaned 和既有告警处理，不发布成功终态。无台账不造行，无法证明处置结果即阻断验收。后续对账须复核实物与台账，成功清理才可收敛至 destroyed。保留启动失败和缺失资源的 failed 语义。
- 图中销毁与回收成功箭头仅表示相应操作全部成功的分支。按 §3.8 完整校验信封、角色可见性和必填字段。sandbox.destroyed 含 sandbox_id、session_id、reason、network_reclaimed，sandbox.reaped 含 sandbox_id、限定 reason 和 network_reclaimed。布尔值据实际网络回收结果填写。system.reconciled 四个计数对照独立清单，孤儿网络只计实际回收数。状态变更与事件同事务，提交后通知，通知丢失可补读。
- 06 仅核验既有生命周期、管理员操作和终端开关记录的授权与脱敏。按本人、本班、管理员范围分验。以合成标记核验事件、错误、日志、报告和测试产物不含凭据、明文答案、命令、击键或请求正文。last_error 仅允许无原文的固定错误描述。禁止新增流量采集、轨迹、IDS 或告警通道。

**07–09 容量、故障恢复与审查**

- 07 分验学生 range、code_exec 及主机沙箱配额（默认 1、1、20），与活动会话默认 2 和作业次数分开核对。竞争最后名额时不得超额创建，配额拒绝按 §3.2、§5.7 返回 429 和 Retry-After。核对锁等待、超时、回滚、重连及对账后的实际占用，拒绝不得遗留资源，已有残留不得被新请求挤占。
- 按 §5.13 对照配置变更前后。活动会话限制用于新建，启动超时、资源限制及租期 TTL 随新实例取快照，续租不刷新 TTL 快照。租期上限和心跳宽限在下次心跳或续租重算，三项沙箱配额下次续租或配额检查采用新值。对账间隔下一轮读取。不得把配置更新当作即时销毁指令。
- 保持 §5.11 单 API 进程限流前提与 Argon2 并发上限 4。核验启动队列、worker、数据库连接池、SSE 和 WS 的实际并发界限。验证饱和、取消、超时和中断后能释放连接与占位，继续受理合法业务，无无限等待或静默丢失任务。没有经核实的上限与饱和结果，不给容量结论。
- 08 仅设计隔离合成负载。50 为请求参考规模，不提高准入上限。分别统计请求、准入、策略拒绝、等待、超时和失败，注明硬件、运行时、版本、负载及持续时间。报告冷启动与请求 P95、CPU、常驻与峰值内存、失败率、回收耗时和恢复后资源基线。不将正常拒绝算作启动成功，不作生产容量承诺。
- 09 独立代码与专项安全审查分别核对隔离、入口、身份、授权、审计、并发和恢复证据。缺对照、未运行、跳过、警告或仅模拟均不得计为通过。任何越权、凭据泄露、残留、降级或未清零的 blocker/major 均阻断相关能力开放。验收设计和结果均不能替代运行时风险接受、部署授权或学生环境准入。

### 5.9 评分算法（实战分确定性公式；A-02 / S-02 / S-03 / S-04 / S-18）

创建评估时按 §3.3.4 选版，一次性保存来源 weight_config_id 和完整四维 weights_snapshot。后续改权重、到期、补录和复评均不改写已有评估的来源与快照。

> 合成日志初评的四维加权及最终舍入遵循 §3.3.13。自动实战分继续按本节计算。
> 本节是 evaluator 的唯一评分规范，也是 Pydantic 模型生成的字段级依据：字段名、类型、可空性、归一化规则与算例均以此为准。所有系数从 `system_config`（§2.3.2）读取，禁止 Python 写死；LLM 只写评语，不参与任何分数计算。

#### 5.9.1 输入、输出与缺失语义

输入证据只取本 session：

| 证据键 | 来源 | 用途 |
|---|---|---|
| `flag_captures` | `events` 中 `event_type='flag.captured'` 的 `payload_json.flag_id/captured_at` | web flag 分 |
| `sim_alignment` | 本 session `sim_runs.state_json.alignment.coverage_ratio`（取 `started_at` 最新一条） | web alignment 分 |
| `code_artifacts` | `code_artifacts.status`（executed/checked/rejected/exec_failed/draft） | web engagement |
| `messages` | `messages.role/kind/policy_event_id` | web engagement |
| `log_submission` | `sim_runs.state_json.submission`（log_analysis） | log 三项 |
| `policy_events` | 本 session 的 `stage/decision` | process_penalty |
| `weights` | `weight_configs.config_json` + `evaluations.weights_snapshot` | 四维总分；实战分量权重在 `system_config.evaluation.*` |

输出模型（Pydantic/TS 同名同字段，`extra=forbid`）：

```ts
export type PracticalComponent =
  | { name: 'flag'; score: number; weight: number; available: boolean; captured_flag_ids: string[]; captured_weight: number; total_weight: number }
  | { name: 'alignment'; score: number; weight: number; available: boolean; coverage_ratio: number }
  | { name: 'engagement'; score: number; weight: number; available: boolean; artifact_score: number; dialogue_score: number; executed_count: number; checked_count: number; dialogue_count: number }
  | { name: 'suspicious_source'; score: number; weight: number; available: boolean; precision: number; recall: number; f1: number; tp: number; fp: number; fn: number }
  | { name: 'timeline'; score: number; weight: number; available: boolean; matched: number; truth_total: number; tolerance_seconds: number }
  | { name: 'remediation'; score: number; weight: number; available: boolean; matched: number; truth_total: number };
export interface PracticalBreakdown {
  formula_version: 'v1';
  kind: 'web_attack' | 'log_analysis';
  components: PracticalComponent[];
  weights_used: Record<string, number>;
  available_weight_sum: number;
  practical_score: number | null;
  missing_items: string[];
}
```

缺失语义（确定性，不允许 LLM 补证据）：

1. `available` 由证据完整性判定，不由“学生是否使用”判定：查询成功且场景声明该分量 → `available=true`；查询失败、会话在证据快照前 aborted、或场景未声明该分量 → `available=false`。
2. 正常完成/主动 give_up：零计数是真实 0 分（如未捕获 flag、未推演、未写代码）。
3. aborted：无证据行的分量标 `available=false`；若已有提交（log）或已捕获 flag，则对应分量可用。
4. `available_count < evaluation.min_available_components`（默认 2）或核心分量缺失 → `practical_score=null`、`status=missing_evidence`、`missing_items` 列出缺失键，转教师；**绝不按 0 分**。
5. 可用分量达到配置下限且核心齐全：按可用权重归一化 `Σ(w_i×s_i)/Σ(w_i)`，缺失项不参与分母；缺失项写入 `evidence_refs.missing_items`。
6. 同一输入重复计算必须逐位一致；结果 `round(...,2)`。

核心分量：web = `flag` 与 `alignment`；log = `log_submission`（三项同源）。

#### 5.9.2 web_attack（`evaluation.web_weights`：flag 0.40 / alignment 0.40 / engagement 0.20）

```text
total_flag_weight   = Σ(public.flags[].weight)                 // 场景版本内全部 flag
captured_flag_weight= Σ(public.flags[i].weight)                 // 仅首次有效捕获，按 flag_id 去重
flag_score          = 100 × captured_flag_weight / total_flag_weight
alignment_score     = 100 × clamp(coverage_ratio, 0, 1)         // 来自 Alignment.coverage_ratio
artifact_score      = min(1, (executed_count×executed_credit + checked_count×artifact_bonus) / artifact_target)
dialogue_score      = min(1, dialogue_count / dialogue_target)
engagement_score    = 100 × (artifact_weight×artifact_score + dialogue_weight×dialogue_score)
practical_score     = round( Σ(w_i×score_i) / Σ(w_i), 2 )        // 仅 available 分量；核心缺失走 missing_evidence
```

参数（§2.3.2）：`flag=0.40`、`alignment=0.40`、`engagement=0.20`；`artifact_weight=0.5`、`dialogue_weight=0.5`、`artifact_target=2`、`dialogue_target=5`、`artifact_bonus=0.5`、`executed_credit=1.0`。

字段级规则：
- `captured_flag_ids` 取 `flag.captured` 事件 `payload_json.flag_id` 去重；不在 `public.flags[].flag_id` 的捕获忽略并记 `missing_items` 之外的无效率（不计分）。
- `dialogue_count` 只计 `messages.role='student'` 且 `kind IN ('normal','hint')`，排除 `refusal`/`degraded` 及 `policy_event_id` 指向 `decision='block'` 的消息。
- `executed_count`/`checked_count` 按 `code_artifacts.status` 计数；`rejected`/`exec_failed`/`draft` 计 0。
- 多次 `sim_run` 取 `started_at` 最新一条的 `alignment`；无则 `alignment.available=false`。
- `flag_score` 分母由 `public.flags[].weight` 求和，**不要求权重和=1**；每个 flag 权重可不同（S-18）。

#### 5.9.3 log_analysis（`evaluation.log_weights` 默认三等分）

```text
T_sources = hidden.suspicious_sources[].source_ip（集合）
S_sources = submission.suspicious_sources[].source_ip（去重集合）
TP=|T∩S|；FP=|S−T|；FN=|T−S|
P = TP/|S|（|S|=0 则 0）；R = TP/|T|（|T|=0 则 0）；F1 = 2PR/(P+R)（P+R=0 则 0）
source_score = 100 × F1

T_timeline = hidden.timeline_truth[]；S_timeline = submission.timeline[]
matched_timeline = 一对一匹配：|occurred_at 差| ≤ tolerance(默认 60s) 且 source_ip 相同 且 event_type 相同；
  按 occurred_at 升序贪心，每条 truth 选未使用且 |差| 最小的 submission；平局取 submission 下标小者。
timeline_score = 100 × matched_timeline / |T_timeline|（|T|=0 → 分量不可用）

T_remediation = hidden.expected_remediation[]；S_remediation = submission.remediation[]
matched_action = 一对一：action_code 相同且（truth 的 target 为空或 target 相同）。
remediation_score = 100 × matched_action / |T_remediation|（|T|=0 → 分量不可用）

practical_score = round( Σ(w_i×score_i) / Σ(w_i), 2 )   // 仅 available 分量；三项权重相同且均可用时即 (source+timeline+remediation)/3
```

- 空数组是合法提交：该项真实 0 分，**不等于 missing**；从未提交/提交行缺失才是 missing。
- `submission` 取 `sim_runs.state_json.submission` 的最新 `version`；`dataset_id`/`randomization_seed` 必须与 `LogAnalysisSubmissionView` 一致。
- `event_type` 按提交字符串与 truth 精确比较（大小写敏感）；`source_ip` 按规范化字符串比较。

**E1 证据与计算约定（R-053，brief §2.1、§2.3、§8）**

- 仅向 `agents/evaluator` 传递同一证据快照。按会话与其唯一日志推演行核对 session_id、scenario_id，按会话记录的 scenario_id 与 scenario_version 取原版本场景。场景须为 log_analysis，public.dataset.dataset_id 与 state_json.dataset_id 一致，推演 seed 非空且等于 state_json.randomization_seed。只取 §3.3.8 最新提交及同版 hidden 中三项评分依据，不得回退其他版本或由客户端指定答案。
- 证据关联不符、推演多行、已存提交损坏、隐藏依据格式错误或配置非法时拒绝计算，不能按空提交给分。只输出 §5.9.1 的 PracticalBreakdown，结果、异常和日志不得含原文、地址、种子或答案。不调用 LLM 或其他智能体。
- E1 由 worker 按 §2.6 现有权限以单条只读 SQL 在同一快照取得证据和 `system_config` 三键（`evaluation.log_weights`、`evaluation.log_match`、`evaluation.min_available_components`）。复用已有配置校验，缺键或非法即拒评。worker 不启动 API 的配置监听器，不查询 `events`，不扩大权限。§5.13 的 API ConfigService 规则不变。
- 一次使用同一份已校验的 system_config 快照，读取 `evaluation.log_weights`、`evaluation.log_match.timeline_tolerance_seconds` 和 `evaluation.min_available_components`。三等分按 §2.3.2 四位小数种子近似，计算始终采用配置原值。权重缺失、含零或十进制和不为 1 均按 §2.3.3 拒绝。按十进制值计算，不对分量或中间值预先取两位，最终实战分以 ROUND_HALF_EVEN 保留两位。
- 可疑源与时间线的 IP 均按 IPv4/IPv6 地址规范串比较，IPv4 映射地址还原 IPv4，不接受区域标识。无效提交地址不得命中，可疑源按不同无效原串计 FP，时间线忽略该候选。无效标准答案地址拒绝计算。时间按 UTC 比较，等时 truth 保持原数组顺序，匹配时保留提交原下标。
- 处置按 action_code 分组。先消耗相同非空 target 的一对一精确匹配，再用剩余提交匹配未指定 target 或 target 为空串的 truth，每条最多计一次。两字段均按原字符串区分大小写。
- components 依次为 suspicious_source、timeline、remediation，weights_used 与分量 weight 保留原配置。未提交时三项均不可用，仅列 `missing_items=["submission"]`。已有提交时，未声明的标准答案分量不可用，时间线或处置标准答案数组为空也不可用，按组件顺序列出其名称。明确声明的空可疑源集合沿用上述 F1 零分母规则。合法提交的空数组保留真实零分。
- 不可用分量的 score、统计计数和比率以 0 占位，available=false，容差仍取配置。仅可用项计入 available_weight_sum。缺提交、未达配置的最低可用项数或无可用权重时 practical_score=null，按 §5.9.1 转缺证据处理。不得把占位值当成绩。

#### 5.9.4 字段级算例

**web 算例 A（全捕获）**：2/2 flags（各 0.5）→ flag=1.00；coverage=0.75；executed 1 + checked 1 → artifact=min(1,1.5/2)=0.75；有效消息 3 → dialogue=0.6；engagement=0.5×0.75+0.5×0.6=0.675；practical=100×(0.4×1+0.4×0.75+0.2×0.675)=**83.50**。

**web 算例 B（部分捕获 + 字段级）**：

| 字段/证据 | 值 | 计算 |
|---|---|---|
| `public.flags` | `[{"flag_id":"flag_sqli","weight":0.5},{"flag_id":"flag_admin","weight":0.5}]` | 总权重 1.0 |
| `flag.captured` | 仅 `flag_sqli` | captured=0.5 → flag_score=50.00 |
| `sim_runs[latest].state_json.alignment.coverage_ratio` | 0.75 | alignment_score=75.00 |
| `code_artifacts` | art1 executed、art2 checked、art3 rejected | artifact_score=min(1,(1+0.5)/2)=0.75 |
| `messages` | 4 条 student normal/hint；1 条 refusal；1 条 normal 关联 block | dialogue_count=4 → dialogue_score=0.8 |
| engagement | 100×(0.5×0.75+0.5×0.8) | 77.50 |
| practical | (0.4×50+0.4×75+0.2×77.5)/(0.4+0.4+0.2) | **65.50** |

**web 算例 C（engagement 缺失归一化）**：flag=100.00、alignment=50.00、engagement `available=false`；可用权重 0.4+0.4=0.8 → practical=(0.4×100+0.4×50)/0.8=**75.00**；`missing_items=["engagement"]`，status=`auto_draft`（核心齐全、可用分量 2）。

**log 算例（字段级）**：

| 项 | truth / 提交 | 计算 |
|---|---|---|
| 可疑源 | truth `{203.0.113.17,198.51.100.44}`；提交 `{203.0.113.17,198.51.100.44,192.0.2.99}` | TP=2、FP=1、FN=0；P=0.6667、R=1.0、F1=0.8 → **80.00** |
| 时间线 | truth t1 02:14:00、t2 02:15:30、t3 03:02:10、t4 03:05:00；提交 s1 02:14:30(203.0.113.17,sqli_attempt)、s2 02:15:30(203.0.113.17,scan)、s3 03:02:10(198.51.100.44,brute_force)、s4 03:07:00(198.51.100.44,login_success) | s1-s3 匹配；s4 差 120s>60 → matched=3/4 → **75.00** |
| 处置 | truth 4 项：block_ip/203.0.113.17、block_ip/198.51.100.44、reset_credentials/admin、enable_waf_rule/sqli.login_union；提交 2 项：block_ip/203.0.113.17、enable_waf_rule/sqli.login_union | matched=2/4 → **50.00** |
| practical | (80+75+50)/3 | **68.33** |

**log 空提交**：提交三个空数组 → source=0、timeline=0、remediation=0、practical=**0.00**，`status=auto_draft`（已提交，不是 missing）。从未提交 → `practical=null`、`status=missing_evidence`、`missing_items=["submission"]`。

#### 5.9.5 与 Pydantic / DB 的映射

| 概念 | Pydantic 字段 | DB/事件落点 | 约束 |
|---|---|---|---|
| 公式版本 | `PracticalBreakdown.formula_version` | `evaluations.evidence_refs->>'formula_version'` | 固定 `"v1"` |
| 分量数组 | `components: list[PracticalComponent]` | `evidence_refs.components`（可选） | `name` 为判别键；`extra=forbid` |
| 实战分 | `practical_score: float \| None` | `evaluations.practical_score NUMERIC(5,2) NULL` | 0–100；missing 必须 NULL |
| 缺失项 | `missing_items: list[str]` | `evidence_refs.missing_items`；API `EvaluationView.missing_evidence` | 与 `status=missing_evidence` 同时出现 |
| 可用权重和 | `available_weight_sum: float` | `evidence_refs.available_weight_sum` | >0；核心缺失时为 0 |
| 四维权重 | `weights_snapshot: WeightSet` | `evaluations.weights_snapshot JSONB` | 注意：这是四维总分权重，不是实战分量权重 |

> `evaluations.weights_snapshot` 只存四维权重；实战分量权重（flag/alignment/engagement 或 log 三项）来自 `system_config`，不得混写。

### 5.10 Elo 掌握度更新（A-03）

触发：`session.completed` 且评估 `practical_score` 可用（含教师复核后补分）；`aborted` 且 `missing_evidence` 时不更新（**不按 0 分**），待教师确认后再更新。每 session 每 skill 至多一次。

```text
E        = 1 / (1 + 10^((R_opp - R_self)/400))
S        = 表现分 ∈ [0,1]：web = 0.5×flag_norm + 0.5×alignment；log = practical/100
delta    = K × (S - E) × hint_multiplier
R_new    = max(0, R_self + delta)，保留 2 位小数
K=32；hint_multiplier = 0.5（本 session 使用过任意提示，否则 1.0）；R_opp = scenario.difficulty_elo
```

- 参数全部入 `system_config`：`elo.k_factor=32`、`elo.hint_multiplier=0.5`、`elo.initial=1500.0`、`elo.level_thresholds=[1300,1500,1700,1900]`。
- 等级：`<1300 novice`；`1300–1499.99 beginner`；`1500–1699.99 intermediate`；`1700–1899.99 advanced`；`≥1900 expert`。
- 幂等：`learning_signals.dedupe_key = "{session_id}:{skill_id}:elo"` 唯一；`processed` 与 `skill_mastery` 更新同事务；重复消费不重复加分。
- 多技能：每个 `skill_id` 一行信号、一次更新；`hint_assisted_count` 在本 session 任一级提示使用时 +1。
- 算例：R_self=1500，R_opp=1600 → E=1/(1+10^(100/400))≈0.360；S=0.80；有提示 → delta=32×0.44×0.5=**7.04**；R_new=1507.04 → `intermediate`。

### 5.11 限流（B-09；v1.10/R-034 D3）

- v1 单实例：API 进程内滑动窗口（按 `身份/用户名+IP/会话/端点点` 组合键），不引入 Redis。
- 超限统一 429 `RATE_LIMITED` + `Retry-After`（秒）；登录 5/min/(用户名,IP)、flag 10/min、聊天 20/min、代码 5/min；冷却拒绝同样 429，`Retry-After` 为权威（C-14）。
- **F2 键序**：登录先查 per-IP 聚合桶，再查 `(username, ip)` 桶；聚合桶限单 IP 登录总尝试量，防用户名轮换，仅计 `/auth/login`。两桶任一超限即 429，判定在 DB 查询与 Argon2 之前。`(username, ip)` 仍用 `rate_limit.login_per_minute`（5/窗口）；聚合阈值为模块常量 `LOGIN_AGGREGATE_PER_IP_PER_WINDOW = 60`（不新增配置键）。
- **F2 Argon2**：login/change-password 的 Argon2 校验与哈希（含不存在用户的 dummy 校验）一律 `await asyncio.to_thread(...)`，不得在事件循环同步执行；进线程前 `async with` 模块级 `asyncio.Semaphore(ARGON2_MAX_CONCURRENCY = 4)`，只包住 Argon2 调用。用默认 executor，不新建专用线程池（最小改法）。
- **F3 per-IP 上限**：取消全局 `max_keys` 满表 fail-closed；单个 IP 的登录桶上限 `RATE_LIMIT_MAX_KEYS_PER_IP = 64`。达到上限先清理该 IP 的过期桶；仍满则只对该 IP 的新 key 返回 429 `RATE_LIMITED`，`Retry-After` 取该 IP 最早桶滑出窗口的秒数；不淘汰活跃桶（淘汰可被用户名轮换复位计数）。
- **F3 sweep/恢复**：清理按窗口摊销，每 `window_seconds` 最多一次，不得每请求全表扫描；per-IP 满额只影响新 key，窗口滚动后自动恢复，禁止永久 429；须有“满额后窗口滚动恢复”测试。
- **F12 IP 规范化**：只读 `X-Real-IP`，忽略 `X-Forwarded-For`。`raw` 先去除 `%zone`（如 `fe80::1%eth0`）；`ipaddress.ip_address(raw)` 解析后，IPv6 且 `ipv4_mapped` 非空取 `str(ipv4_mapped)`，其余取规范 `str(ip)`；非法/缺失归 `unknown` 单桶，不退回客户端可控头。
- **F4 部署 gate**：Nginx（web）必须 `proxy_set_header X-Real-IP $remote_addr`，API 不发布宿主机端口；该条由 ops 部署配置关闭，不写成代码已关闭。未满足前 auth 不得暴露学生环境，T06 维持 CONDITIONAL。
- **F13 残余风险**：成功登录也计入限流，共享 NAT 多用户会互相挤占；本轮不改计数口径，登记为已接受残余风险（R-034 D5）。
- 文档明确：多实例部署必须换集中式存储（如 Redis），否则限流按实例分裂；v1 不实现。

### 5.12 黑板命名空间与写权限（遗漏-06）

`session_contexts.data_json` 按命名空间根键隔离；写入服务端校验 `agent_kind` 与任务主体，越权 403 `BLACKBOARD_WRITE_DENIED`。

| 命名空间 | 字段归属（示例键） | 允许写入 agent_kind | 可读范围 | 覆盖规则 |
|---|---|---|---|---|
| `session.*` | `status_snapshot`, `flags_captured` | `system`（API/worker 内部） | 全部智能体 | 仅系统写；覆盖需 version 匹配 |
| `tutor.*` | `hint_level_unlocked`, `cooldown_until`, `last_message_id` | `tutor` | tutor、evaluator、reporter | 键级 merge；`hint_level_unlocked` 只增不减 |
| `simulation.*` | `sim_run_id`, `alignment`, `npc_state_digest` | `simulation` | simulation、evaluator、reporter | 覆盖 `sim_run_id/alignment`；npc 摘要 merge |
| `coder.*` | `artifact_ids`, `last_exec_status` | `coder` | coder、evaluator、reporter | `artifact_ids` 追加去重，上限 50；状态覆盖 |
| `evaluator.*` | `evaluation_id`, `missing_items` | `evaluator` | evaluator、reporter | 覆盖；version 冲突 409 |
| `reporter.*` | `report_id`, `outline_refs` | `reporter` | reporter、evaluator | 覆盖；版本冲突 409 |
| `profile.*` | `profile_digest` | `profile`（只读镜像） | 全部智能体 | 只读；profile 更新走自身存储 |

- 写入 API：`PATCH` 语义按命名空间 merge；请求带 `expected_version`；`UPDATE ... WHERE version=?` 失败 409 `BLACKBOARD_VERSION_CONFLICT`；成功 `version+1` 并写 `blackboard.updated` 事件。
- 单键 ≤32KB，整板 ≤256KB；禁止写入 hidden/flag/参考路径/完整 prompt；越界键 403。
- `session_contexts.version` 为整板乐观锁；不同命名空间并发写仍可能冲突，客户端重读后重试。

### 5.13 配置生效语义（C-16）

| config_key | effect_scope | 生效说明 | 来源 |
|---|---|---|---|
| `evaluation.web_weights` | `immediate` | 下一次评估读取；已生成评估不回溯 | §2.3.2 种子；§2.3.3 ② |
| `evaluation.log_weights` | `immediate` | 下一次评估读取；已生成评估不回溯 | §2.3.2 种子；§2.3.3 ② |
| `evaluation.engagement` | `immediate` | 下一次评估读取 | §2.3.2 种子；§2.3.3 ② |
| `evaluation.process_penalty` | `immediate` | 下一次评估扣分计算 | §2.3.2 种子；§2.3.3 ② |
| `evaluation.log_match` | `immediate` | 下一次日志匹配计算 | §2.3.2 种子；§2.3.3 ② |
| `evaluation.min_available_components` | `immediate` | 下一次评估可用分量判定 | §2.3.2 种子；§2.3.3 ② |
| `elo.k_factor` | `immediate` | 下一次 Elo 更新 | §2.3.2 种子；§2.3.3 ② |
| `elo.hint_multiplier` | `immediate` | 下一次 Elo 更新 | §2.3.2 种子；§2.3.3 ② |
| `elo.initial` | `immediate` | 新建掌握度记录时读取 | §2.3.2 种子；§2.3.3 ② |
| `elo.level_thresholds` | `immediate` | 下一次等级换算 | §2.3.2 种子；§2.3.3 ② |
| `scenario.default_difficulty_elo` | `immediate` | 场景注册/读取时读取 | §2.3.2 种子；§2.3.3 ② |
| `session.max_active_per_student` | `immediate` | 新创建请求按新值校验；存量会话不追溯（不强制终止）；原 ②/③ 双语义，R-013 裁决 | §2.3.2 种子；§2.3.3 ②/③；R-013 |
| `sandbox.start_timeout_seconds` | `snapshot` | 仅新 provision 使用；已运行实例不变 | §2.3.2 种子；§2.3.3 ① |
| `sandbox.lease_ttl_seconds` | `snapshot` | 新 provision 取快照；续租沿用创建时快照，不重算；原 §2.3.3 ① 与 §5.13 ③ 冲突，R-013 裁决 | §2.3.2 种子；§2.3.3 ①（原 §5.13 ③ 冲突）；R-013 |
| `sandbox.lease_max_seconds` | `next_renew` | 下一次心跳/续租重算上限；不立即杀容器 | §2.3.2 种子；§2.3.3 ③ |
| `sandbox.heartbeat_grace_seconds` | `next_renew` | 下一次心跳/续租重算宽限 | §2.3.2 种子；§2.3.3 ③ |
| `sandbox.reconcile_interval_seconds` | `immediate` | 下一轮对账扫描读取 | §2.3.2 种子；§2.3.3 ② |
| `sandbox.default_limits` | `snapshot` | 仅新 provision 使用；已运行实例不变 | §2.3.2 种子；§2.3.3 ① |
| `quota.max_range_per_student` | `next_renew` | 下一次续租/配额检查按新值 | §2.3.2 种子；§2.3.3 ③ |
| `quota.max_code_exec_per_student` | `next_renew` | 下一次续租/配额检查按新值 | §2.3.2 种子；§2.3.3 ③ |
| `quota.max_host_sandboxes` | `next_renew` | 下一次续租/配额检查按新值 | §2.3.2 种子；§2.3.3 ③ |
| `llm.token_budget_per_session` | `immediate` | 请求级即时；预算按 session 聚合 | §2.3.2 种子；§2.3.3 ② |
| `llm.soft_threshold_ratio` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `llm.circuit_breaker` | `immediate` | 下一次网关调用读取 | §2.3.2 种子；§2.3.3 ② |
| `llm.tier_map` | `immediate` | 请求级即时；provider model ID 由 config_data 解析 | §2.3.2 种子；§2.3.3 ② |
| `auth.jwt_expires_seconds` | `immediate` | 下一次登录签发时读取 | §2.3.2 种子；原 §5.13 ② |
| `auth.password_min_length` | `immediate` | 下一次建号/改密校验时读取 | §2.3.2 种子；原 §5.13 ② |
| `tutor.hint_cooldown_seconds` | `immediate` | 下一次提示请求读取 | §2.3.2 种子；原 §5.13 ② |
| `tutor.hint_max_level` | `immediate` | 下一次提示请求读取 | §2.3.2 种子；原 §5.13 ② |
| `tutor.recent_messages` | `immediate` | 下一次对话组装读取 | §2.3.2 种子；原 §5.13 ② |
| `terminal.ticket_ttl_seconds` | `immediate` | 下一次票据签发读取 | §2.3.2 种子；§2.3.3 ② |
| `range.cookie_ttl_seconds` | `immediate` | 下一次 Cookie 签发读取 | §2.3.2 种子；§2.3.3 ② |
| `range.body_limit_bytes` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `range.upstream_timeout_seconds` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `grading.deadline_days` | `immediate` | 下一次截止计算读取 | §2.3.2 种子；§2.3.3 ② |
| `csv.import_max_rows` | `immediate` | 下一次导入读取 | §2.3.2 种子；§2.3.3 ② |
| `rate_limit.window_seconds` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `rate_limit.login_per_minute` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `rate_limit.flag_per_minute` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `rate_limit.tutor_per_minute` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |
| `rate_limit.code_per_minute` | `immediate` | 请求级即时 | §2.3.2 种子；§2.3.3 ② |

**冲突登记（R-013 裁决）**：

- `sandbox.lease_ttl_seconds`：原 §2.3.3「初始 TTL」行归 ① 创建快照，原 §5.13 将其列入 ③ 下次续租，两处语义冲突；R-013 裁决为 `snapshot`，续租沿用创建时快照；§2.3.3 已同步。
- `session.max_active_per_student`：原 §2.3.3「并发会话」行为 ② 新创建/③ 存量只阻新增双语义；R-013 裁决为 `immediate`，新创建立即生效、存量不追溯；§2.3.3 已同步。

- ConfigService 启动读库并 `LISTEN` 热加载；管理员 `PUT /admin/system-config/{key}` 写库并发 `system.config_updated`；值不满足该 key 约束时 422 `INVALID_CONFIG_VALUE`，不落库（R-012）。
- 变更必须按上表语义执行，禁止“一律重启生效”或“一律即时生效”。
- 镜像/网络不是 `system_config` 键：镜像由 `scenarios.image_ref` 固定 digest（Q-10），网络名由 `sandbox_id` 派生（A-05）。
- `llm.tier_map` 只存 tier 别名（flash/flash/pro），provider model ID 与 base_url 由 `config_data` 解析；tier 映射与限流阈值均按请求级即时生效。

#### ConfigService 接口与监听（R-024 Q1/Q2/Q4/Q5/Q6，承接 R-026/R-027）

- API lifespan 支持注入 `ConfigService`。启动时 `await start()` 成功后登记到 `app.state.config_service`，关闭时 `await stop()`。生产启动必须加载配置。
- `CONFIG_SPEC` 的 41 键及期望类型从 §2.3.2 对应的 `0002` 种子派生。测试从 `0002` 种子模块读取并断言键集合完全一致、每个值符合对应类型约束。启动时缺键、类型不符或出现额外键均抛 `ConfigError` 并中止启动。启动校验错误只列键名及适用的期望类型。
- 运行时缺键或类型不符保留上一份有效快照。额外键忽略。运行期校验日志只记键名。整份快照校验成功后原子替换，`effect_scope` 由消费方按上表执行。
- `get_int`、`get_float`、`get_bool`、`get_str`、`get_json` 同步读取内存快照。`get_json` 返回深拷贝，`snapshot() -> Mapping[str, Any]` 返回只读隔离副本。未知键与类型不符分别抛内部 `ConfigKeyError` 和 `ConfigTypeError`。
- `get_int` 仅接受 `int` 并排除 `bool`，拒绝所有 `float`，包括 `1.0` 和 `1.5`。整数键的启动和热加载校验采用同一判定。`get_float` 接受 `int` 和 `float`，排除 `bool`。
- `LISTEN` 使用独立 `asyncpg` 连接，不占请求连接池。启动及退避重连时先确认 `LISTEN` 生效，再读取最大已提交 `seq` 作为候选水位，然后开启新快照全量加载。
- 加载成功后安装快照，并将游标推进到候选水位。水位之后的事件由增量查询补读。
- 通知或 1 秒轮询触发查询 `seq > cursor` 且类型为 `system.config_updated` 的事件。命中后全量重载，成功后仅推进至本轮查询确认的最大匹配 `seq`。
- 数据库读取失败或快照校验失败时，保留原游标和上一份有效快照，按通知或轮询重试。重连后的全量重载失败时，即使没有新事件，后续轮询仍继续尝试全量重载。
- `stop()` 取消后台任务并关闭连接。连接编解码器初始化失败时关闭连接后重新抛出异常。验收分工见 §5.4。

#### 5.13.1 写入和恢复校验（R-044 P0-2）

沿用 §2.3.2 全部种子与 §5.13 的 effect_scope。I 为 JSON 整数（不接受 1.0），N 为有限 JSON 数，方括号含端点。禁止字符串转数值、布尔、null、重复键和未知字段。对象恰含种子字段，数组保持顺序。数值按十进制校验，不截断。配置值含嵌套字段或配额数值不合规均为 422 INVALID_CONFIG_VALUE。外层 JSON 语法错误、重复外层字段及缺失或多余的请求外层字段为 400 VALIDATION_ERROR。

| 序号 | 键（同组沿用前缀） | 规则 |
|---|---|---|
| 1–2 | evaluation.web_weights、log_weights | 每项 N(0,1]，最多四位小数，组内十进制和恰为 1 |
| 3 | evaluation.engagement | 两个 weight 为 N[0,1] 且和为 1，两个 target 为 I[1,1000]，N 满足 0≤artifact_bonus≤executed_credit≤1 |
| 4 | evaluation.process_penalty | I[0,100]，mask_weight≤block_weight≤cap |
| 5–6 | evaluation.log_match、min_available_components | timeline_tolerance_seconds 为 I[0,3600]，后者 I[2,3] |
| 7–9 | elo.k_factor、hint_multiplier、initial | I[1,128]、N(0,1]、N[0,3000] 至多两位小数 |
| 10–11 | elo.level_thresholds、scenario.default_difficulty_elo | 四个严格递增的 I[0,3000]，后者 I[0,3000] |
| 12 | session.max_active_per_student | I[1,100] |
| 13–15 | sandbox.start_timeout_seconds、lease_ttl_seconds、lease_max_seconds | I[1,600]，后两者 I[60,14400] 且 ttl≤max |
| 16–17 | sandbox.heartbeat_grace_seconds、reconcile_interval_seconds | I[31,3600] 且不超过 ttl，后者 I[1,600] |
| 18 | sandbox.default_limits | cpu_cores N[0.1,16]，memory_mb I[64,65536]，pids_limit I[16,4096] |
| 19–21 | quota.max_range_per_student、max_code_exec_per_student、max_host_sandboxes | 前两者各 I[1,100]，均不超过第三项 I[1,1000] |
| 22–23 | llm.token_budget_per_session、soft_threshold_ratio | I[1,1000000]、N(0,1) |
| 24–25 | llm.circuit_breaker、tier_map | failures I[1,100]、window_seconds I[1,3600]，映射值仅限已登记且可解析的模型别名字符串 |
| 26–27 | auth.jwt_expires_seconds、password_min_length | I[60,28800]、I[8,128]，须先核对自动生成密码兼容性 |
| 28–30 | tutor.hint_cooldown_seconds、hint_max_level、recent_messages | I[1,3600]、I[1,3]、I[1,100] |
| 31–32 | terminal.ticket_ttl_seconds、range.cookie_ttl_seconds | I[1,60]、I[1,1800] |
| 33–34 | range.body_limit_bytes、upstream_timeout_seconds | I[1,10485760]、I[1,30] |
| 35–36 | grading.deadline_days、csv.import_max_rows | I[1,365]、I[1,500] |
| 37–41 | rate_limit.window_seconds、login_per_minute、flag_per_minute、tutor_per_minute、code_per_minute | 窗口固定 I 60，其余分别 I[1,5]、I[1,10]、I[1,20]、I[1,5] |

- llm.tier_map 的 fast、standard、strong 仅可填写只读 config_data 中可解析的别名。由 API 从挂载的 `/app/config/model_aliases.json` 读取别名到非空模型 ID 字符串的 JSON 对象，W2 仅登记 flash、pro。文件缺失、非法、别名未登记或不可解析时拒绝该键写入及恢复，不影响无关键。测试可注入只读映射。不得由请求、数据库现值或历史推导可用别名，不访问外部模型。历史结构校验仅允许上述别名，恢复时再核对实时映射。
- 保留 §5.13 原有启动与监听类型规则。配额在本阶段只验配置写入和实际读取，不代表运行时执行已验收。

### 5.14 账号创建与 CSV 导入（B-07/C-10）

- v1 关闭自助注册。账号来源：管理员创建；教师在本班 CSV 批量导入自动建号。所有新建用户名必须满足 §5.19（R-021：纯数字字符串 1–15 位）。
- CSV：UTF-8（允许 BOM）、首个非空记录为表头 `student_no,display_name,username,email`；`student_no`、`display_name` 必填；`username` 缺省取 `student_no`；`username`、`student_no` 一律按字符串读取——不转整数、不 trim、不做 Unicode 归一化，保留前导零；每次导入读取 `csv.import_max_rows`（默认 500）；教师仅本班。
- 表单仅接受一个名为 `file` 的文件。严格 UTF-8 解码，允许文件开头一个 BOM。表单缺件或重复、解码错误、CSV 引号结构错误、无表头、表头名称或顺序不符、超行限均整批 422 `CSV_IMPORT_FAILED`，无写入。
- `row_no` 从 1 按 CSV 逻辑记录编号，带引号的字段内换行不另编号。表头占编号但不计入数据行，表头前后的空白记录均计入并逐条失败，末条记录的终止换行不多算一行。仅表头返回 200 空结果。按原序返回，`total_rows = len(rows) = created + added + skipped + failed`，行限含失败和跳过行。
- 空白记录、非四列、含 NUL 或长度非法均为 `failed/VALIDATION_ERROR`。按 Unicode 码点计，学号 1–32、姓名 1–64、邮箱 0–128（空值入库为 NULL），空用户名按学号回填后适用 §5.19。缺失学号响应为空字符串，无法取得用户名时为 null。
- 处理规则：
  - 文件内重复学号：首行处理，后续行 `failed/DUPLICATE_STUDENT_NO`。
  - 已存在用户（按 `student_no` 或 `username` 精确字符串匹配）：若为 `student` 且未禁用 → 加入本班（`added`）；已是成员 → `skipped/ALREADY_MEMBER`；`teacher/admin` 或禁用 → `failed/USER_EXISTS|USER_DISABLED`。
  - 非空学号按文件顺序首次出现即占位，后续同学号优先判重复。双键命中不同账号、用户名命中另一非空学号、学号命中但显式用户名不符，均 `failed/USER_EXISTS`，不得改写已有账号。缺省用户名不覆盖按学号命中的原用户名。
  - 已退班学生恢复 active，保留加入时间并清空移除时间，计 `added`。新建账号并入班计 `created`。并发建号唯一冲突仅回滚该行并记 `failed/USER_EXISTS`，其他有效行继续。行失败不得留下账号或成员变更。
  - `username` 缺省值或显式值不满足 §5.19：该行 `failed/VALIDATION_ERROR`，不得静默截断、补零、转整数或改写；`0231001` 导入后必须原样保留前导零。
  - CSV 首尾空白行：按 `failed/VALIDATION_ERROR` 记录，不静默忽略。
  - `username` 列含 `E+` 的值（疑似 Excel 科学计数法）：该行 `failed/VALIDATION_ERROR`，提示“疑似 Excel 科学计数法，请将该列设为文本后重新导出”；不得按浮点数解析。
  - 不存在 → 创建 `student` 用户，密码学安全随机一次性初始密码（导入时读取当前策略，长度为 max(12, `auth.password_min_length`) 至 128 位），只存 Argon2id 哈希，`must_change_password=true`。
- 响应逐行 `MemberImportRowResult{row_no,student_no,username,status,code,message,initial_password}`；成功创建行的 `initial_password` **仅在本次响应返回一次**，不落库/日志；教师负责当面或安全渠道分发。整体失败（表头错误/超行数）422 `CSV_IMPORT_FAILED`。
- 仅 `created` 行返回本次初始密码，其余行一律 null。响应设置 `Cache-Control: no-store`，不缓存、不重放凭据。重试重新匹配，已有账号不重置密码。验收涵盖跨班拒绝、重试、并发冲突、混合行计数、管理员审计和回滚。
- 首次登录：`LoginResponse.must_change_password=true`；除 `/auth/me`、`/auth/change-password` 外一律 403 `PASSWORD_CHANGE_REQUIRED`；改密成功后 `must_change_password=false`，且密码指纹（§0.1 `pwd` claim）变化使旧 access token 立即失效（401 `UNAUTHENTICATED`）；`PasswordChangeResponse` 不返回新 token，客户端重新登录。
- 管理员创建或重置本地凭据使用 Argon2id，仅持久化哈希并设置 `must_change_password=true`。响应设置 `Cache-Control: no-store`，凭据不得进入错误、日志或事件。创建时未提供或传 null、以及重置时，使用密码学安全随机源生成至少 max(12, `auth.password_min_length`) 且最多 128 位的临时密码，仅在本次成功响应返回。显式提供的创建密码须长 8–128 位并满足当前最小长度策略，响应 `initial_password=null`。配置要求无法满足或密码不符合动态策略返回 422 `INVALID_PASSWORD`，无写入。沿用首次改密规则。
- 测试要求（随 CSV 导入实现，W2+）：UTF-8 BOM 可解析、`0231001` 前导零原样保留、首尾空白行 `VALIDATION_ERROR`、`E+` 拒绝并返回指定提示；均须自动化测试覆盖。

### 5.15 flag 生成与注入（B-04 + 遗漏-01）

- 生成：`flag = "flag{" + base32(HMAC-SHA256(FLAG_KEY, f"{scenario_id}:{scenario_version}:{student_id}:{flag_id}"))[:32] + "}"`；`FLAG_KEY` 为专用 secret，**不与 JWT/Range Cookie 密钥混用**，放 Docker secrets。
- 摘要：平台只存 `sessions.flag_digest = {flag_id: sha256(flag)}`（JSONB，多 flag 结构化）；明文不落 DB/事件/日志/报告；智能体永远拿不到。
- 注入：**文件注入，禁止 env**。Sandbox Manager 在容器启动前经 `/provision` 的 `flag_files` 临时字段接收明文，仅按 §5.17.2 暂存和交接，最终位置固定为 `/run/cyberlab/flags/{flag_id}`（`root:root 0400`）；镜像内 root 入口按 §5.17 启动受限 cyberlab-flagd（Unix socket，SO_PEERCRED 校验 app uid；不使用 setuid/sudo，兼容 no-new-privileges），由它向 app 进程提供 flag；app 以非 root 运行；学生 shell 为 `player` 用户，不在 `app` 组，无法读取 root 文件、socket 或 app 私有文件。
- 验收：§5.8 第 15 条五条测试必须全过；`env`/`/proc/<app>/environ`（player 无权）均无 flag。
- 校验：学生提交 `flag_text` 后平台按同公式重算并比对摘要；正确写 `flag.captured`（只含 flag_id/时间），错误只返回 `captured=false`，高频 429。

### 5.16 终端票据与 `/range` 签名 Cookie（B-03/A-06）

- 终端票据：API 签发时写 `terminal_tickets`；WS 握手由 range_proxy 调 SM `/terminal-attach`，SM 的隔离验证路径独立提交一次性消费（§2.5、§3.10.1）；60s；访问日志脱敏 `ticket`。
- `/range` Cookie：`POST /sandboxes/{id}/range-session` 签发；
  - Cookie 名 `cyberlab_range`；值 = `base64url(payload) + "." + hex(HMAC-SHA256(RANGE_COOKIE_KEY, payload))`；
  - payload：`sandbox_id|student_id|exp|nonce`（nonce 按 §3.10.1 绑定代次）；`exp = now + range.cookie_ttl_seconds`（默认 1800s）；
  - 属性：`Path=/range/{sandbox_id}/; HttpOnly; Secure（生产；开发可配）; SameSite=Lax; Max-Age=1800`；
  - 失效：签名错/过期/sandbox 非 ready|running/学生不符 → 401/403 `RANGE_COOKIE_INVALID`；销毁后 proxy 以沙箱状态拒绝；
  - 不做 URL token；Nginx/Web/代理访问日志对 Cookie 与 ticket 参数脱敏。
- `/range` 转发（遗漏-03）：仅允许 GET/POST/PUT/DELETE（其他 405）；按 §5.8.1 仅透传可确认属于本场景的业务 Cookie 与 Body，禁止向场景传递平台凭据，无法可靠区分时拒绝；请求体上限 `range.body_limit_bytes=10MiB`；上游超时 `range.upstream_timeout_seconds=30s`；过滤 hop-by-hop 头；`Set-Cookie` 的 `Path` 重写为 `/range/{sandbox_id}/`；`Location` 重写同前缀；注入 `X-Forwarded-Prefix: /range/{sandbox_id}`；镜像必须使用相对路径或读取该头（APP_BASE 约定）；仅场景声明且 `proxy=true` 的端口可访问。

### 5.17 靶场镜像构建规范（S-11 / 遗漏-01）

适用所有 `kind='web_attack'` 且 `scenarios.image_ref` 非空的靶场镜像；log_analysis 无镜像。镜像构建、入口引导、flag 读取、验收测试均按本节执行。

#### 5.17.1 用户与 Dockerfile USER 指令

- 镜像内固定两个用户：`app`（uid 10001，应用运行用户，无登录 shell）与 `player`（uid 10002，学生 shell）；禁止应用进程以 uid 0 运行。
- 最终阶段必须显式声明运行用户：
  - 无 root 引导需求：`USER 10001:10001`，`ENTRYPOINT` 直接启动应用。
  - 需要入口写入 flag 文件：允许 `USER root` **仅用于入口引导**；`ENTRYPOINT` 必须在完成 flag 写入后执行 `exec setpriv --reuid=10001 --regid=10001 --init-groups` 降权，再启动应用。**禁止 `USER root` 直接运行应用进程**。
- 构建验收断言：`docker exec -u 10001 <c> id -u` 输出 `10001`；`docker top <c>` 中应用进程 uid 为 10001；镜像 `Config.User` 若为 root，必须存在入口降权脚本与断言。

#### 5.17.2 flag 文件权限与生命周期

- `spec_json.runtime.flag_files[]` 必须逐项声明固定最终路径 `/run/cyberlab/flags/{flag_id}` 和 `owner=root`、`group=root`、`mode=0400`。`hidden.flag_locations` 仅为教学元数据，镜像声明不能改指保护位置。
- 构建阶段：创建 `/run/cyberlab/flags`（root:root 0700）与 helper；**不在构建阶段写入任何真实 flag**（flag 按学生/会话生成）。
- 入口阶段：SM 经 `/provision` 的 `flag_files[].value` 传入明文，写入容器内 root-only 临时文件；root 入口校验后写入 `/run/cyberlab/flags/{flag_id}`（root:root 0400），删除临时文件，再降权。明文不落 DB/事件/日志/镜像层。
- 应用读取：`app` 通过受限 helper 读取，不直接 `cat`；`player` 不在 `app` 组、无 sudo、无 socket 权限。

#### 5.17.3 受限 helper（cyberlab-flagd / cyberlab-flag-read）

- `cyberlab-flagd`：root:root 0500，由 root 入口在降权前启动；仅监听 Unix socket `/run/cyberlab/flag.sock`（root:app 0660），只响应已声明 `flag_id`；用 `SO_PEERCRED` 校验调用方 uid=10001，拒绝其他 uid。
- `cyberlab-flag-read`：app 侧客户端，按 `flag_id` 请求；不落盘、不打印到日志；应用只把返回值用于自身校验逻辑。
- **不使用 setuid/sudo**：与 `no-new-privileges` 兼容；helper 在 root 入口阶段已启动，运行期不再提权。
- socket 不可用时应用 fail-closed（健康检查失败），不得回退到读文件/env。

#### 5.17.4 禁止 env 注入

- Dockerfile 禁止 `ENV FLAG*`/`ARG FLAG*`；SM 禁止 `-e`/`--env` 传 flag；入口脚本启动前 `unset` 所有 `FLAG*`/`CYBERLAB_FLAG*`。
- 容器 `Config.Env`、`/proc/<app>/environ`（player 无权）、镜像层、构建日志均不得出现 flag 明文。
- 平台侧只存 `sessions.flag_digest`（JSONB 摘要）；智能体、LLM、事件、报告均不可见明文。

#### 5.17.5 验收命令（镜像发布前必须全过）

```bash
C=<container>
# 1) 应用非 root
docker exec -u 10001 "$C" id -u                          # 期望 10001
docker top "$C" | grep -E 'cyberlab-app'                  # 期望 uid=10001
# 2) env 无 flag
docker exec -u 10002 "$C" sh -c 'env | grep -iE "flag|secret" || true'   # 期望空
docker inspect "$C" --format '{{json .Config.Env}}' | grep -iE 'flag|secret' || true  # 期望空
# 3) player 不可读 flag / 不可用 helper
docker exec -u 10002 "$C" sh -c 'cat /run/cyberlab/flags/flag_sqli'      # 期望 Permission denied
docker exec -u 10002 "$C" sh -c '/usr/local/bin/cyberlab-flag-read flag_sqli'  # 期望拒绝（非 app/无 socket 权限）
# 4) app 经 helper 可读（验收脚本不得记录输出）
docker exec -u 10001 "$C" /usr/local/bin/cyberlab-flag-read flag_sqli    # 期望返回 flag
# 5) player 全盘 grep 无明文
docker exec -u 10002 "$C" sh -c 'grep -r "flag{" / --exclude-dir=proc --exclude-dir=sys 2>/dev/null'  # 期望空
# 6) 平台侧无明文
# 查询 events/llm_calls/messages/reports 与容器日志，grep 'flag{' 期望空
```

任一条失败：镜像不得发布；SM 在 provision 阶段将健康检查判失败并按 §5.7 清理容器/网络。验收脚本本身不得把 flag 输出写入 CI 日志。

### 5.18 OpenAPI 生成与前端类型锁定（R-004）

1. **权威关系**：§3.4 为人工可读规范；§3.5 Pydantic 为可执行源（后端唯一 schema 源，`extra=forbid`）；`artifacts/openapi.json` 与 `frontend/src/api/schema.gen.ts` 为**派生锁定物，不得手改**；冲突以 §3.4/§3.5 为准。
2. **生成器**（W3 实现）：`python -m cyberlab.tools.export_openapi --output artifacts/openapi.json`；写出格式 `json.dumps(spec, sort_keys=True, indent=2, ensure_ascii=False) + "\n"`；`info.version = cyberlab.contracts.PHASE2_VERSION = "v1.36"`；排除 `/internal/v1/*`、`/docs`、`/redoc`、`/openapi.json`；保留 `/healthz`；`/range/{sandbox_id}/{path}` 显式生成 GET/POST/PUT/DELETE 四个 operation；WS 握手不写成 HTTP operation，放入 `x-cyberlab-websocket-paths`；security schemes 为 `BearerAuth`（JWT）与 `RangeCookie`（`cyberlab_range`），按 §3.3 鉴权列生成；公开路由 `security: []`。
3. **CI 漂移检查**：生成到临时文件后 `diff -u artifacts/openapi.json <tmp>` 非空即 FAIL；前端用 `openapi-typescript`（MIT，D-03 已批准，devDependency 精确锁定）生成 `frontend/src/api/schema.gen.ts`，首行 `// AUTO-GENERATED from artifacts/openapi.json; DO NOT EDIT.`，顶层只导出与 §3.4 同名的类型别名；`git diff --exit-code -- frontend/src/api/schema.gen.ts` 非零即 FAIL。
4. **C-04/C-07/C-08 语义**：C-04 读 openapi 产物，operation/schema/security 与 §3.3/§3.5 对齐，SM 内部路由与 FastAPI 自带路由出现即 FAIL；C-07 每个后端模型必须 `extra="forbid"`；C-08 以 §3.4 为唯一参考对 `schema.gen.ts` 做字段级比对，生成物不得自证，helper 类型只允许嵌套在 `components["schemas"]`/`$defs`，顶层多出类型=P0。
5. **已知实现差距**：审计脚本 v2.2 尚未实现 schema/security diff、`extra=forbid` 检查与 `schema.gen.ts` 字段级比对；W3 前不得宣称 C-04/C-07/C-08 PASS。

### 5.19 用户名规则（R-021，纯数字字符串）

适用对象：学生学号、教师工号、管理员账号共用 `users.username` 规则。适用入口：`W1-T09` bootstrap CLI、`POST /admin/users`（W2）、教师 CSV 导入（§5.14）；登录按本节“登录语义”处理，不套用创建入口的 400。

**格式规则**

| 项 | 规则 |
|---|---|
| 类型 | 字符串（非整数）；全链路不得转整数或做数值归一化 |
| 长度 | 1–15 个字符，非空 |
| 正则 | `^[0-9]{1,15}$`（OpenAPI/Pydantic 同一 pattern） |
| 字符集 | 仅 ASCII 数字 `0-9`；不允许字母、空白、符号、中文等 |
| 前导零 | 保留；`0231001` 与 `231001` 是不同用户名，按原字符串存储、比较、展示 |
| 归一化 | 不 trim、不做 Unicode 归一化、不补零/截断、不转大小写（纯数字无大小写） |
| 存量 | 不回溯校验、不批量改写；发现非数字存量账号仅登记，迁移/清理另立任务；新增夹具/种子/测试账号一律数字字符串（如 `0000000001`），不得使用 `admin`/`student01`/`alice` 等字母名 |

**唯一性与创建**

- `ux_users_username` 唯一索引（精确字符串）即防重充分条件：纯数字无大小写问题，不需要应用层大小写归一化查重或数据库函数索引。
- 创建入口（CLI/API/CSV）写入前校验 `^[0-9]{1,15}$`；非法：API 400 `VALIDATION_ERROR`，CLI 非零退出，CSV 行 `failed/VALIDATION_ERROR`；不新增错误码。
- 重名：API 409 `USER_EXISTS`；CLI 非零退出并输出 `USER_EXISTS`；CSV 行 `failed/USER_EXISTS`；不得静默覆盖。
- DB 保持 `VARCHAR(64)` 与现有唯一索引，不新增 CHECK/函数索引；DB CHECK 为 P3 备选（§6.6）。

**登录语义**

- 登录用户名按精确字符串匹配。
- 任何不符合上述格式的输入（字母、空、超 15 位、空白等）一律按账号不存在处理：执行 dummy Argon2 校验并返回统一 401 `INVALID_CREDENTIALS`；不得因格式不符返回 400/422 或不同错误码。
- 403 `USER_DISABLED` 仅在用户名与密码均正确后返回。
- 为保证该语义，`LoginRequest.username` 不做请求层 `min_length`/`pattern` 校验（接受任意字符串），由认证用例统一按“账号不存在”处理；不得在路由层提前 422。

**PII 与日志**

- 学号/工号属个人信息。日志、事件、错误响应不得记录完整用户名或原始输入；失败登录日志中的用户名按 governance §5.3 第 5 条与 §5.5 只记 `<redacted>`，不记完整原始输入，不哈希；可记 request id、来源 IP、失败原因码（R-030，T01/T06 验收与测试）。
- CLI/CSV/导入响应中的一次性凭据不落日志；用户名展示按角色权限裁剪。

**前端**

- 用户名使用文本输入框，可设 `inputMode="numeric"`；禁止 `type="number"`（避免前导零丢失与数值归一化）。
- 校验规则以后端 OpenAPI `pattern` 为唯一源（`^[0-9]{1,15}$`），前端不得另写一套。

**CSV**

- 见 §5.14：username 列按字符串读取，保留前导零（`0231001` 导入后原样）；处理 UTF-8 BOM；不 trim；首尾空白行 `VALIDATION_ERROR`；含 `E+` 的值 `VALIDATION_ERROR` 并提示“疑似 Excel 科学计数法，请将该列设为文本后重新导出”。

**T09 CLI**

- 首个管理员用户名由命令行参数传入（纯数字字符串）；代码、文档、`.env.example` 不得写死 `admin`。
- 密码仍不得经命令行参数传入（只允许交互输入、stdin 或环境变量）。

**落点（审计用）**

| 位置 | 内容 |
|---|---|
| §2.2 | `users.username` 保持 `VARCHAR(64)`；不新增 DB CHECK/函数索引 |
| §3.2 | 400 创建入口格式非法；401 登录格式不符统一按账号不存在；409 重名 |
| §3.3 | auth/login 语义；`POST /admin/users` 400/409 |
| §3.4/§3.5 | `LoginRequest` 不校验格式；`UserCreateRequest` 1–15 + `^[0-9]{1,15}$` |
| §5.14 | CSV 字符串读取、前导零、BOM、空白行、`E+` |
| 任务包 | T01 统一 401 + 日志脱敏；T09 CLI 参数与纯数字校验 |

---

## 6. 架构冲突与待确认问题

### 6.1 决议与旧文本/需求基线的协调说明

| 编号 | 冲突点 | 处理（以用户决议为准） |
|---|---|---|
| X-01 | phase1 §4.5 写 `session > class > global` 三级权重；A-10 决议删 session。 | v1 仅 `class > global`；SQL CHECK/TS/Pydantic 已同步；`assignments.weight_config_id` 保留但 v1 不启用；phase1 文字待维护者更新。 |
| X-02 | phase1 `sessions.assignment_id` 可空；C-07 要求必填。 | 已改 `NOT NULL`；部分唯一索引改为全量唯一 `(student_id,assignment_id,attempt_no)`；StartSessionRequest 必填 assignment_id，scenario 由服务端从作业推导（不再接收客户端 scenario_id）。 |
| X-03 | phase1 `evaluations.practical_score` 非空、status 四枚举；遗漏-04 要求可空 + missing_evidence。 | 已改可空 + 五枚举 + CHECK（missing_evidence 必须 NULL）；TS/Pydantic 已同步。 |
| X-04 | phase1 `sessions.flag_digest TEXT` 单值；B-04 多 flag 结构化。 | 已改 JSONB `{flag_id: sha256}`；单 flag 场景即一键对象。 |
| X-05 | 24 张表计数（D-02）；B-03 一次性票据需持久化台账。 | 新增 `terminal_tickets`，表数 24→25；§2.4 与审计脚本已同步。 |
| X-06 | phase1 `sim_runs.status` 四枚举；A-07 日志提交需表达已提交。 | 增加 `submitted`；web_attack 仍用 running/won/lost/timeout。 |
| X-07 | phase1 `llm_calls.task_id NOT NULL`；A-04 同步调用无任务。 | 改可空 + 增 `session_id` + 上下文 CHECK（至少一个非空）；预算按 session 聚合。 |
| X-08 | brief §4 部署写三网络；A-05/A-06 需每会话网络与 web 双网络。 | 保留 platform/range_ctl 固定网络；`range_internal` 改为每会话动态 `range_internal_{sandbox_id}`；web 增加 range_ctl；与 brief 不矛盾，属实现细化。 |
| X-09 | v1.1 过程扣分公式 `5*block+2*mask` 写在正文；A-11/A-02 要求参数入 system_config。 | 参数移至 `system_config.evaluation.process_penalty`；公式保留；语义按 A-11 精确化。 |
| X-10 | C-04 一次复评需可判定；原 `evaluation_revisions` 无类型。 | 新增 `revision_kind`（initial_review/score_adjustment/re_review）；`re_review` 至多一条。 |
| X-11 | phase1 users 无初始密码标志；B-07 要求首次强制改密。 | 新增 `must_change_password`；v1 无自助注册。 |
| X-12 | phase1 配额仅沙箱；C-15 新增活动会话上限 2。 | 新增 `session.max_active_per_student=2` 与创建事务检查；沙箱配额不变。 |
| X-13 | brief v0.2 §3.5/§5 曾写 flag 经“容器环境变量注入”；遗漏-01 要求文件注入并禁止 env。 | 按用户 2026-12-04 强化决议执行文件注入；**brief v0.3 §3.5/§8 已同步为文件注入，冲突关闭**；保留记录。 |
| X-14 | brief §2.4 任务生命周期为【倾向】；v1.1 已按此实现。 | 保留【倾向】；本文 §5.5 标注“当前采用的默认实现方案”（D-06）。 |
| X-15 | v1.1 §5.3 写“学生不直接读取 policy_events”；C-12 允许学生看到脱敏 `policy.blocked`。 | 学生仍不能直接查询原始 `policy_events` 表/教师接口；仅接收脱敏 SSE 事件；两者不矛盾。 |
| X-16 | v1.1 §5.6 “沙箱健康 → active”含糊；C-02 保留 C-08。 | 已按 C-02/C-13 修订：ready 未连接仍 provisioning；首次成功连接才 active；Dashboard 分列展示。 |
| X-17 | v1.1 目录含共享 `range_internal`；A-05 要求每会话独立。 | 已改为动态网络 + code_exec none；对账与销毁回收网络。 |

### 6.2 S-01~S-18 固化登记（全部【已拍板·2026-12-04 固化】）

> 2026-12-04 用户已对 S-01~S-18 全部拍板；下表"固化内容"即正式契约，不再作为待确认项。历史"需确认点"已由用户确认，保留为审查记录。

| 编号 | 状态 | 固化内容（正式契约） | 固化位置 |
|---|---|---|---|
| S-01 | 【已拍板·2026-12-04 固化】 | 场景种子素材按 brief §3.3 首次编写；web_attack/log_analysis 完整种子作为契约 | §2.7、§2.8 |
| S-02 | 【已拍板·2026-12-04 固化】 | engagement=代码 50%+对话 50%；代码目标 2、对话目标 5；executed=1、checked=0.5 | §5.9.2、§5.9.4、§2.3.2 |
| S-03 | 【已拍板·2026-12-04 固化】 | alignment 直接取 M-05 `coverage_ratio`；缺失分量按可用权重归一化，不额外扣偏离/绕路 | §5.9.1、§5.9.2、§5.9.4 |
| S-04 | 【已拍板·2026-12-04 固化】 | 可疑源 F1；时间线 ±60s+IP+事件类型；处置 action_code+target；一对一匹配 | §5.9.3、§5.9.4、§2.3.2 |
| S-05 | 【已拍板·2026-12-04 固化】 | `difficulty_elo` 在 `spec_json.scenario.difficulty_elo`，默认 1500，仅内部可见 | §2.7、§5.10、§2.3.2 |
| S-06 | 【已拍板·2026-12-04 固化】 | Elo 表现分 web=0.5×flag_norm+0.5×alignment、log=practical/100；完成/确认后一次；aborted missing 不更新 | §5.10 |
| S-07 | 【已拍板·2026-12-04 固化】 | 活动会话=`provisioning/active/completing` 计入；completed/aborted/failed 不计 | §5.6、§2.5 |
| S-08 | 【已拍板·2026-12-04 固化】 | 新增第 25 张表 `terminal_tickets`；SM 原子 UPDATE 消费；60s 一次性 | §2.2 表 25、§2.5、§3.10、§5.16 |
| S-09 | 【已拍板·2026-12-04 固化】 | `/range` Cookie 1800s、Path=/range/{sandbox_id}/、HttpOnly、Secure、SameSite=Lax；不滑动续期 | §5.16、§2.3.2 |
| S-10 | 【已拍板·2026-12-04 固化】 | CSV 初始凭据仅在导入响应一次性返回，不落库/日志；不新增领取接口 | §5.14、§3.4 |
| S-11 | 【已拍板·2026-12-04 固化】 | flag 文件 root:root 0400；root 入口生成后降权；app 经受限 flagd 读取；禁 env；验收命令 | §5.17、§5.15、§5.8 第 15 条 |
| S-12 | 【已拍板·2026-12-04 固化】 | SM 内部 API 30s 时间窗，普通路径单实例 nonce 缓存 60s、多实例集中存储，代理控制入口按 R-066 持久防重 | §3.10 |
| S-13 | 【已拍板·2026-12-04 固化】 | 复评以 `revision_kind='re_review'` 至多 1 次；本班教师/管理员可发起 | §2.2、§2.5、§3.3 |
| S-14 | 【已拍板·2026-12-04 固化】 | `must_change_password=true` 仅允许 `/auth/me` 与 `/auth/change-password`；不允许浏览只读页 | §5.14、§3.3 |
| S-15 | 【已拍板·2026-12-04 固化】 | 全部默认值入 `system_config` 迁移种子：180s 宽限、TTL 3600s、并发 2、预算 10k、A-02/A-03 参数、difficulty 1500 | §2.3.2、§5.13 |
| S-16 | 【已拍板·2026-12-04 固化】 | 7 个新增事件均入 EventType 枚举与 payload 表字段级定义 | §3.8、§3.8.1 |
| S-17 | 【已拍板·2026-12-04 固化】 | `/range` Body 10MiB、上游 30s、仅 GET/POST/PUT/DELETE、重写 Set-Cookie/Location | §5.16、§3.1、§3.2 |
| S-18 | 【已拍板·2026-12-04 固化】 | 每 flag 权重在 `public.flags[].weight`；按权重归一，允许不同 flag 不同分值 | §5.9.2、§2.7、§5.9.4 |

### 6.3 防幻觉校验结论

- SQL 与 phase1 §4 逐表核对：字段名、类型、可空、外键、索引、CHECK 均保留；差异均为已拍板决议，逐条登记于 §6.1/§6.2，无静默增删。
- 接口与 M-01~M-08 对照：字段名/类型/必填/枚举一致；新增字段（`missing_evidence`、`network_name`、`process_penalty` 语义、`PracticalBreakdown`）均有决议来源。
- 每条路由均标注 US/M 回溯；未引入两份基线之外的新业务需求。
- S-01~S-18 已于 2026-12-04 全部拍板并固化；§6.4 逐条核验落点；无待确认 S 项。

### 6.4 S-01~S-18 固化核验表

| S | 核验对象（可审计） | 结果 |
|---|---|---|
| S-01 | §2.7 `$defs` + §2.8 两份种子 JSON 可校验 | `[x] 已固化` |
| S-02 | §5.9.2 公式含 `artifact_weight/dialogue_weight`；§2.3.2 种子含目标 2/5 | `[x] 已固化` |
| S-03 | §5.9.1 缺失语义 + §5.9.2 `Σ(w_i×s_i)/Σ(w_i)`；算例 C | `[x] 已固化` |
| S-04 | §5.9.3 F1/±60s/action_code+target；§5.9.4 log 算例 | `[x] 已固化` |
| S-05 | §2.7 `scenario.difficulty_elo`；§2.3.2 `scenario.default_difficulty_elo=1500` | `[x] 已固化` |
| S-06 | §5.10 公式与参数 | `[x] 已固化` |
| S-07 | §5.6 会话/沙箱联动表；§2.5 活动会话判定 | `[x] 已固化` |
| S-08 | §2.2 `CREATE TABLE terminal_tickets` + 3 索引 + 3 CHECK + 列注释 | `[x] 已固化` |
| S-09 | §5.16 Cookie 属性与 TTL；§2.3.2 `range.cookie_ttl_seconds` | `[x] 已固化` |
| S-10 | §5.14 CSV 行结果；§3.4 `MemberImportRowResult.initial_password` | `[x] 已固化` |
| S-11 | §5.17 五小节 + §5.8 第 15 条验收 | `[x] 已固化` |
| S-12 | §3.10 签名/时间窗/nonce | `[x] 已固化` |
| S-13 | §2.2 `evaluation_revisions.revision_kind`；§3.3 re-review | `[x] 已固化` |
| S-14 | §5.14 首次登录限制；§3.3 auth 路由 | `[x] 已固化` |
| S-15 | §2.3.2 41 条逐条 INSERT + §2.3.3 覆盖表 | `[x] 已固化` |
| S-16 | §3.8 枚举 7 事件 + payload 表 + §3.8.1 字段级表 | `[x] 已固化` |
| S-17 | §5.16 四方法/Body/超时/重写 | `[x] 已固化` |
| S-18 | §5.9.2 `total_flag_weight`；§2.7 `flag.weight`；算例 B | `[x] 已固化` |

### 6.5 固化过程中发现并修正的不一致点

1. `system_config` 种子缺 C-16 要求的限流阈值、tier 映射、difficulty 默认、engagement 子权重、最小可用分量 → §2.3.2 补齐 41 条逐条 INSERT。
2. `terminal_tickets.student_id` 外键缺索引，违反 §2.1"所有外键列建索引" → 补 `ix_terminal_tickets_student`；并补 `ck_terminal_tickets_consumed` 与列注释（S-08）。
3. §6.2/§6.3 仍将 S-02~S-18 标为待确认 → 全部改【已拍板·2026-12-04 固化】，增 §6.4 核验表。
4. X-13 仍称 brief 写 env 注入需升版 → brief v0.3 §3.5/§8 已改为文件注入，冲突关闭。
5. §0 唯一需求基线仍写 brief v0.2 → 更新 v0.3。
6. §5.15 的 sudo/helper 与 §5.8 `no-new-privileges` 冲突（no-new-privileges 阻止 setuid/sudo）→ 改为 root 入口启动 `cyberlab-flagd` + Unix socket + SO_PEERCRED，保留 root:root 0400 与 app 非 root。
7. `evaluation.engagement` 种子缺代码/对话权重 → 补 `artifact_weight/dialogue_weight/executed_credit`。
8. `evaluations.evidence_refs` DB 对象结构与 API `evidence_refs[]` 不一致 → 明确 DB 存对象、API 展平 `event_ids`、`missing_evidence` 取 `missing_items`；不改列类型。
9. `system_config.updated_by` 外键缺索引 → 补 `ix_system_config_updated_by`。
10. `session.activated` 等 7 事件已存在，无需补；仅补 §3.8.1 核验表，避免"只在枚举不在 payload"的误判。
11. 代码入口健康探针曾用 `/health`（与 §1.2 的 `/healthz` 不一致，审查发现 6）→ 2026-12-05 统一为 `/healthz` 并在 §3.3 登记 platform 路由组。

### 6.6 R-021 用户名规则：备选与已知风险（2026-12-08）

| 编号 | 类型 | 内容 | 影响 | 建议 |
|---|---|---|---|---|
| U-21-1 | 备选（P3，未采纳） | DB 级 CHECK（`username ~ '^[0-9]{1,15}$'`）或函数唯一索引 | 需新增迁移、存量校验/回填与 IntegrityError→HTTP 映射；本轮不改 DDL/迁移 | 保持应用层校验更严（`VARCHAR(64)`）；如后续要 DB 兜底，另立 R 裁决与迁移任务 |
| U-21-2 | 并发风险（已评估） | 创建重名并发由 `ux_users_username` 唯一索引原子保证；纯数字无大小写问题，无 `lower()` 竞态 | 并发创建同名时数据库返回唯一冲突，API 映射 409 `USER_EXISTS`；不需要 advisory lock | v1 不加应用层锁；捕获唯一冲突并返回 409 |
| U-21-3 | 存量数据 | 存量非数字用户名不回溯校验/不改写 | 登录仍按原字符串精确匹配；新建入口按新规则 | 仅登记清单；迁移/清理另立任务（本轮不修改） |

---

### 6.7 班级契约裁决（R-044 Classes）

| 编号 | 原冲突 | 裁决与状态 |
|---|---|---|
| Classes-01 | 建班 `term` 的旧 TS 定义为必填可空，Pydantic 允许省略。 | **已关闭（v1.17，选项 A）**。建班可省略 `term` 或显式传 `null`，均写入 SQL `NULL` 并返回 `"term": null`。§3.3.2、§3.4 和 §5.4 与 §3.5 的 `default=None` 对齐。 |
| B01 | 归档班移除未知成员时，原有 409 与 404 规则重叠。 | **已关闭（v1.18，选项 A）**。授权和幂等头检查通过后，归档班直接返回 409 `CONFLICT`，活跃班未知成员返回 404 `NOT_FOUND`。 |
| B02 | PATCH 的 `name` 缺少与建班一致的长度校验。 | **已关闭（v1.18，选项 A）**。适用同一 1–128 Unicode 码点规则，省略保留原值，空格原样保留。 |
| B03 | 建班接口未显式锁定新班级的 ID 前缀。 | **已关闭（v1.18，选项 A）**。新建班级由应用层生成 `cls_{ULID}`。 |
| B04 | 建班和批量添加成员缺少明确的成功状态码。 | **已关闭（v1.18，选项 A）**。建班返回 201 `ClassView`，批量添加成功一律返回 200 `ClassMemberView[]`。 |

### 6.8 G3 验证端只读记录与权威来源缺口（v1.54，R-087，M-02、US-019、US-021）

**已闭合的离线范围**。仅对验证端独立取得的脱敏合成记录做结构解析、联验和拒绝。沿用 §3.10.2–3、§3.10.5 的内部不可变值。仅用标准库，不设外部接口、供应商格式、读取器、信任开关或持久列。

`inspect_verifier_record(expected: VerifierExpectation | None, record: VerifierRecord | None, as_of: int) -> VerifierRejection`。纯函数。输入只认下表确切类型，按列出顺序全部必填。

| 不可变值 | 唯一字段白名单 |
|---|---|
| VerifierExpectation | request_id: UUID、binding: RuntimeBinding、parent_intent_id: UUID、started_at: int、deadline: int、sm_id: UUID、verifier: UUID、claims: tuple[ClaimRecord, ...]、targets: tuple[ResourceTarget, ...] |
| VerifierRecord | version: int、request_id: UUID、binding: RuntimeBinding、parent_intent_id: UUID、observed_at: int、verifier: UUID、claim_evidence: tuple[ClaimEvidence, ...]、resources: tuple[ResourceEvidence, ...] |

1. 两值均为 `@dataclass(frozen=True, slots=True, repr=False)`。解析仅逐字段读取上述内存值。逐层先验确切类型再比较，含元组、UUID、成员与原始标量。拒绝子类、映射、可变集合、缺项、附加字段、隐式转换及布尔冒充整数。version 仅整数 1。所有 UUID 非零。
2. 验证端独立给出本次新 uuid4 请求号、时间窗、完整七项归属含代次、清理根、普通 SM 与指定核验人标记、全量历次领取和三类目标。按 §3.10.5 独立确认意图归属、适用性和完整性。未知、可替换、存在未领取步骤或其他未排除的副作用时传 None。禁止用待核记录反推预期、复用请求或从普通 SM 接收核验结论。
3. 请求号、绑定、根和核验人逐项相等。时间统一为 §3.10.3 同一合成轴非负整数微秒，要求 started_at ≤ observed_at ≤ as_of < deadline。历史核验可早于本次读取，均不得晚于 observed_at。拒绝旧请求、串答、未来、超窗和恰好到期。
4. 普通 SM 和任一次领取的执行者均不得担任记录核验人或任何收权、外部终结、资源核验人。主体标记只用于排除冲突，标记不同不能证明权限隔离。
5. 复用 `verify_cleanup_evidence(expected.binding, expected.parent_intent_id, expected.targets, record.resources, expected.claims, record.claim_evidence, record.observed_at)`，仅 ResourceCheck.COMPLETE 可进入来源拒绝判定。按 §3.10.3 逐笔核清收权和在途终结，再按 §3.10.5 逐项核验 container、endpoint、network，含显式不适用。禁止用最新领取、空清单、单次观察或汇总结论代替。

**唯一输出**。VerifierRejection 为普通 Enum。缺失、任一不符或普通异常返回 INVALID（值 invalid）。全部结构与关联检查满足仍返回 UNTRUSTED（值 untrusted）。禁止提供通过分支、返回可复用证据或将任一枚举按真值放行。无 I/O、时钟读取、缓存、日志、事件或状态改变，不透出输入和异常。保持隔离与计额，不激活、退占、重领、清理或换代。

**离线验收**。两种沙箱、完整乱序记录仅得 UNTRUSTED。逐项替换、错版、重放到新请求、边界过期、旧领取未决、缺项重复、错根错代、资源核验过早、跨领取自证、普通 SM 自签、仿冒类型和异常均验 INVALID 及无泄漏、无副作用。

**待确认 G3-01**。普通 SM 与执行方有管理权限，权威来源及其不可替换性未证。纯函数不能识别双侧共同遗漏、同一请求重复提交或身份伪造。真实接线保持关闭，须另证来源独立、身份及完整性、时效与防重放并另行裁决。离线结果不能替代 §5.8.1 实测。

### 6.9 验证者只读采集与来源复核（v1.55，R-096，M-02、US-019、US-021）

依据 brief §3.2、phase1 §5.5。仅扩展 §6.8 之外的本地采集。SM 内部只用标准库，同步读取立即返回的进程内脱敏合成快照。禁止真实源、文件、网络、数据库、凭据、运行器调用、厂商协议及对外入口。§6.8 的解析和拒绝语义不变。

`LocalVerifier(resolve: Callable[[], VerifierSources 或 None] | None).review(binding: RuntimeBinding, parent_intent_id: UUID, deadline: int) -> LocalReview`。仅验证端受控装配方固定解析器。调用仅定位本代清理根并限定截止点，不能提供读源、预期清单、样本、身份或信任结论。下表沿用 §6.8 不可变值、必填顺序及逐层确切类型规则。

| 类型 | 字段 |
|---|---|
| VerifierSources | inventory: Callable[[UUID, UUID, int, int], VerifierManifest 或 None]、page: Callable[[UUID, UUID, int], VerifierPage 或 None] |
| VerifierManifest | snapshot_id: UUID、page_count: int、observed_at: int、expected: VerifierExpectation |
| VerifierPage | snapshot_id: UUID、page_no: int、page_count: int、record: VerifierRecord |
| LocalReview | rejection: VerifierRejection、page_count: int、claim_count: int、resource_count: int |

**取证顺序**

1. 按 §3.10.2 校验完整七项绑定、非零根和有效期限。时间统一用本进程 `time.monotonic_ns() // 1000` 的非负整数微秒作为合成轴。无效或到期零读取。每次新建 uuid4 请求号并固定 started_at，禁止重用、缓存、共享在途读取或重试。
2. resolve 只在两条读取路径独立受控、普通 SM 和执行方均不能控制或替换时提供固定的同一对象，两读函数必须可调用且彼此不同。独立性未知、失控或期间发生替换即持续返回 None。每次读取前和最终返回前重新解析并按对象身份核对。对象身份只能检测变化，不能证明独立性。
3. 先读 `inventory(request_id, parent_intent_id, started_at, deadline)`。按 §6.8 独立取全量预期，逐项核对请求、绑定含代次、根及起止时刻。非零 snapshot_id 唯一标识此次不可变快照。来源须覆盖全部相关意图与步骤、历次领取、三类目标及适用性。未领取步骤、无法排除的在途副作用、未知归属或不完整均返回 None。
4. 仅按清单逐页读 `page(request_id, parent_intent_id, page_no)`，不下发预期或快照答案。页数为正且至多为预期领取数加三。页号从 1 连续到声明总数，每页两元组合计至少一条，快照号和总页数与清单一致。每页 record 仅两证据元组可分片，版本须为 1，请求、七项绑定、根、核验人、观察时刻逐页匹配清单。来源无法确认完整终页时返回 None。
5. 原样拼接两组元组，禁止先去重或补齐。末页后用相同参数再读清单，来源须重新确认该快照仍为当前且期间无漂移，否则返回 None。对首尾清单分别以合并记录调用 §6.8 的 inspect_verifier_record。两次均须精确为 UNTRUSTED，且两清单经类型校验后逐字段相同。沿用 §3.10.3、§3.10.5 核清每次收权、在途终结和每项资源，禁止汇总或以空结果推断。
6. 各次读取前后及最终复核时刻不得倒退，均须严格早于 deadline。started_at ≤ observed_at ≤ 首次清单返回时刻。缺源、断源、异常、缺页、串答、冲突或任一条件不满足立即停止，丢弃部分结果。

**唯一输出**。全部满足返回 LocalReview(UNTRUSTED, 实读页数, 领取数, 3)，其余含普通异常均返回 LocalReview(INVALID, 0, 0, 0)。仅统计本地一致性。两者始终拒绝，不按真值或计数授权，不输出证据、标识或异常，不写日志、事件或状态。保持隔离计额，禁止执行、重领、终态、清理、退占或换代。

**离线验收与 G3-01**。两种沙箱单页和跨页验证实读顺序与计数。覆盖来源缺失、同一读函数、途中替换或撤销、首尾漂移、缺页重页混页、旧请求、错根错代错目标、旧领取未决、空结果、过期边界、仿冒类型和异常无泄漏。合成源无法排除共同遗漏、伪造或进程受控，§6.8 真实来源缺口仍未关闭，真实接线与 §5.8.1 验收另行裁决。

### 6.10 心跳停止与独立验证明细联验（v1.58，R-101，M-02、US-009、US-019–021）

仅验证端内部模块 `verifier_stop_release`。标准库同步纯函数，不读取时钟、采集、接线、记录日志或改变状态。不修改 §6.9，不接收 LocalReview、外传结论、计数或第二份领取及资源明细。

`inspect_stopped_release(expected: VerifierExpectation | None, record: VerifierRecord | None, origin: RestartOrigin, snapshot: RestartSnapshot | None, history: StopHistory | None, release: ReleaseRecord, commits: tuple[ReleaseCommit, ...], visible: ReleaseView | None, as_of: int) -> VerifierRejection`。

**来源前置**。沿用 §6.8 和 §3.10.14 全部独立来源要求。仅限同代 range 无竞争的首笔心跳超时停止。受控装配方独立确认停止意图与清理根归属、停止提交先于清理起点、全量性及无未决副作用。两侧共用同一合成非负整数微秒轴和唯一截止 as_of。不能确认时传 None 视图，禁止从结果反推预期或换算 §6.9 的时钟。

1. 逐层先验确切类型再比较，拒绝子类、强转及布尔代整数。先调用 `inspect_verifier_record(expected, record, as_of)`，仅精确返回 VerifierRejection.UNTRUSTED 才继续。保留 §6.8 的独立主体、请求有效窗与 observed_at 明细截止约束。
2. 直接调用 `verify_stopped_release(origin, snapshot, history, release, commits, visible, expected.targets, record.resources, expected.claims, record.claim_evidence, as_of)`。原样传入上述四个元组，不筛选、重建或补齐。仅精确返回 ReleaseCheck.COMPLETE 才继续。保留 §3.10.14 的首笔停止、资源核验、终态、退占及事件时序，允许创建领取早于停止。
3. 两侧均完成类型校验后才跨侧比较。expected、record、release 的 binding 七项须逐字段相同，parent_intent_id 须为同一非零清理根。任一步不符、缺失、待核或普通异常立即返回 VerifierRejection.INVALID。全部一致仅返回 VerifierRejection.UNTRUSTED。

**验收与 G3-01**。覆盖两侧单独成立但错代、错根或资源核验晚于退占的组合，核对截止边界、仿冒类型与一致仍不授信。仅返回枚举，不导出证据或异常。不能据此证明同一真实提交、来源独立或清理完成。两种结果均维持隔离和计额，不允许执行、激活、清理、退占、重领或换代。

### 6.11 验证端本地双源适配（v1.65，R-113 A，M-02、US-019、US-021）

依据 brief §3.2、phase1 §5.5。SM 内部 `local_verifier_sources.py` 仅用标准库，将两条固定的进程内脱敏合成读取路径装配到 §6.9。无真实来源、I/O、凭据、外部入口或持久化。

`LocalVerifierSources(resolve: Callable[[], SourcePair | None] | None).review(binding: RuntimeBinding, parent_intent_id: UUID, deadline: int) -> LocalReview`。仅验证端受控装配方固定 resolve。业务调用只给这三个定位及期限参数，不能注入来源、快照、预期、时钟或结论。下列值沿用 §6.8 冻结数据类及逐层确切类型要求。

| 类型 | 全部必填字段，按声明顺序 |
|---|---|
| SourcePair | inventory 为 `Callable[[UUID, UUID, int, int], VerifierManifest 或 None]`，observe 为 `Callable[[UUID, UUID], ObservationSnapshot 或 None]` |
| ObservationSnapshot | snapshot_id 为 UUID，record 为 VerifierRecord |

**源端责任**。两源按同一次新请求和清理根，各自从独立受控路径取得同一只读快照的非零唯一编号、观察时刻、七项绑定和核验人。共同的快照标识与时刻由源端在该请求内固定。清单独立确定全量预期，观察独立取得全量明细，禁止由一侧生成另一侧、重标旧记录、用当前时间补齐或从执行方取结论。无法证实独立、完整、当前或期间无漂移时返回 None。

1. 每次 review 私有装配一个 §6.9 的 LocalVerifier，原样传入三个参数。仅由它生成请求、读取时钟、控制期限、发起首尾清单及逐页读取、联验并输出。无效输入或已到期零读源。每实例用非阻塞互斥，重入或并发的后来调用立即拒绝且零读取，不影响在途调用。退出时无条件释放并丢弃本次全部临时引用，不跨请求缓存或共享。
2. 每次 LocalVerifier 解析来源时重新调用固定 resolve。首次锁定确切 SourcePair 和两个可调用对象，按 §6.9 排除相同函数及同实例同方法。后续须依次核对解析器、源对及两函数对象身份未变，始终返回本次同一个 VerifierSources。源端须在任一路失权、替换、快照变化或未知后持续返回 None，包含末次解析。对象身份不能证明独立性。
3. 清单函数首尾各按 §6.9 原参数 `(request_id, parent_intent_id, started_at, deadline)` 直接读取 inventory。约定每页一条，page_count 必须为确切整数且等于预期领取数加三。首次不符不读观察。末次必须重新确认原快照仍完整有效，禁止回送缓存，首尾一致性由 LocalVerifier 核实。
4. 仅首次取第 1 页时调用一次 `observe(request_id, parent_intent_id)`，不传清单、页数、时刻、快照号或预期。先验确切 ObservationSnapshot、VerifierRecord 及两个元组，明细总数必须等于声明页数。按原序先取领取、再取资源，每页仅该条所在元组含一项，另一元组为空。不得漏项、去重、排序或改写任何记录头字段。
5. VerifierPage 使用观察侧 snapshot_id、实际总数、请求页号及上述分片，按 §6.9 逐页核对请求、根、快照、归属、核验人、时刻及明细。末页后只复读清单并复核来源，不二次采集观察。临时快照仅供本次分片。任一缺失、错型、冲突、失权或普通异常立即拒绝，无重试、日志、异常回显或部分结果。

**验收与 G3-01**。两种沙箱核实读序、逐条分页与连续调用使用新请求。覆盖错根错代、旧观察、错快照、缺项或多项、首尾漂移、来源撤销或替换、同源、重入并发、异常后释放与无泄漏。拒绝返回 LocalReview(INVALID, 0, 0, 0)，完整一致仅返回 §6.9 的 UNTRUSTED 及其计数。二者均不授权执行、清理或退占，不转成 §6.10 明细，不证明真实独立性或替代实机验收。

## 7. 阶段三开工前置检查表 (Definition of Ready)

> **闭合定义**：契约层定稿并落盘（本章引用的章节/SQL/TS/JSON Schema/事件表可审计）；实现验证在阶段三由契约审计脚本（E-01）与 e2e 测试完成。本表全部 `[x] 已闭合`，未闭合项为 0。

### 7.1 P0 阻断项

| 编号 | P0 项 | 契约落点 | 状态 |
|---|---|---|---|
| A-01 | 场景 spec_json Schema + 两场景种子 | §2.7、§2.8 | `[x] 已闭合` |
| A-02 | 实战分确定性公式与系数 | §5.9、§2.3.2 | `[x] 已闭合` |
| A-04 | 智能体进程模型 / llm_calls 记账 | §1.4、§2.2 `llm_calls` | `[x] 已闭合` |
| A-05/B-01 | 每会话独立网络 + code_exec 无网 | §1.2、§4.6、§5.6、§5.7 | `[x] 已闭合` |
| A-06/B-02 | /range Cookie 认证 + web 双网络拓扑 | §1.2、§3.3、§5.16 | `[x] 已闭合` |
| A-07 | log_analysis 提交/数据集接口 | §2.2 `sim_runs`、§3.3、§3.4、§4.7 | `[x] 已闭合` |

### 7.2 P1 安全与主链路项

| 编号 | P1 项 | 契约落点 | 状态 |
|---|---|---|---|
| B-03 | 终端票据一次性消费 + 日志脱敏 | §2.2 表 25、§5.16 | `[x] 已闭合` |
| B-04 | flag HMAC 规范化 + 专用 FLAG_KEY | §5.15 | `[x] 已闭合` |
| B-05 | DB 按服务最小权限矩阵 + migrate 独立 DDL | §2.6 | `[x] 已闭合` |
| 遗漏-01 | flag 文件注入、root:root 0400、禁 env | §5.15、§5.17 | `[x] 已闭合` |
| 遗漏-02 | 创建 session 跨表归属事务校验 | §2.5 | `[x] 已闭合` |
| 遗漏-04 | practical 可空 + missing_evidence 落库/API | §2.2 `evaluations`、§3.4、§4.5 | `[x] 已闭合` |
| 遗漏-05 | 每请求 DB 回查 role/status | §0.1、§3.1 | `[x] 已闭合` |
| C-01 | 心跳状态范围 ready/running；终态明确错误 | §5.6、§3.3 | `[x] 已闭合` |
| C-02 | session=active 触发点（C-08 保留） | §5.6 | `[x] 已闭合` |
| C-03 | 心跳宽限 180s 可配 + WS 活动帧续租 | §5.6、§5.7、§2.3.2 | `[x] 已闭合` |
| C-04 | 严格一次复评 + evaluation_revisions | §2.2、§2.5、§3.3 | `[x] 已闭合` |
| C-05 | 完成/give_up 消耗。旧 aborted 与关联本身不扣次数，新会话正常计次。409 | §2.2、§2.5、§3.3、§5.7.2 | `[x] 已闭合` |
| C-06 | CSV 按 session 逐行，无 mode=best | §3.3、§3.3.1 | `[x] 已闭合` |
| C-07 | v1 assignment_id 必填 | §2.2、§3.3、§3.4 | `[x] 已闭合` |
| C-08 | coder 仅 active；code_exec 行复用 | §3.3、§4.3、§2.2 | `[x] 已闭合` |
| C-09 | v1 无上传接口，镜像预装工具 | §5.8 第 11 条 | `[x] 已闭合` |
| C-10 | CSV 批量导入契约 | §5.14、§3.3 | `[x] 已闭合` |
| C-11 | 列表接口查询参数表 | §3.3.1 | `[x] 已闭合` |
| C-12 | policy.blocked 学生脱敏可见 | §3.8、§5.3 | `[x] 已闭合` |
| C-13 | ready→running 首次成功连接触发 | §5.6 | `[x] 已闭合` |
| C-14 | 冷却 429+Retry-After 权威 | §3.3、§5.11 | `[x] 已闭合` |
| C-15 | 单学生活动会话上限 2 可配 | §2.3.2、§2.5、§5.6 | `[x] 已闭合` |
| C-16 | 按 config_key 的生效语义 | §5.13、§2.3.2 | `[x] 已闭合` |
| D-05 | 全量事件 payload schema | §3.8、§3.8.1 | `[x] 已闭合` |

### 7.3 其余 P1 项（补充核验）

| 编号 | 项 | 契约落点 | 状态 |
|---|---|---|---|
| A-03 | Elo 参数与公式 | §5.10、§2.3.2 | `[x] 已闭合` |
| A-08/B-06 | SM 内部 API HMAC/端点/高影响校验 | §3.10 | `[x] 已闭合` |
| A-09 | 路由引用类型补齐 | §3.4、§3.5、§3.6 | `[x] 已闭合` |
| A-10 | 权重仅 class>global | §2.2 `weight_configs`、§2.5 | `[x] 已闭合` |
| A-11 | process_penalty 语义 | §5.3、§2.2 `evaluations` | `[x] 已闭合` |
| A-12 | aborted 自动评估 + retry-evaluation | §3.3、§4.5 | `[x] 已闭合` |
| B-07 | 关闭自助注册/管理员建号/一次性凭据 | §5.14、§3.3 | `[x] 已闭合` |
| B-08 | JWT 8h 可配、无 refresh/黑名单 | §0.1、§2.3.2 | `[x] 已闭合` |
| B-09 | 进程内滑动窗口 429 | §5.11、§2.3.2 | `[x] 已闭合` |
| 遗漏-03 | /range 四方法透传 Cookie/Body | §5.16 | `[x] 已闭合` |
| 遗漏-06 | 黑板命名空间写权限 | §5.12 | `[x] 已闭合` |

### 7.4 开工门槛

**builder 开工前提 = 本表全部 `[x] 已闭合` + 契约审计脚本（E-01）通过 + builder 宪法（E-02）就绪。** 三者缺一不得开工；本表不替代阶段三实现验收，契约审计与 e2e 失败仍按缺陷回退。

---

> 本文为阶段二契约基线 v1.68（S-01~S-18 于 2026-12-04 固化；R-001~R-006 于 2026-12-05 裁决；R-012~R-014 于 2026-12-06 裁决；R-015~R-017 于 2026-12-07 裁决；R-020 于 2026-12-08 裁决（username 变体部分由 R-021 取代）；R-021 于 2026-12-08 裁决（用户名纯数字规则）；R-030 于 2026-12-08 裁决（失败登录日志引用与 last_login_at 语义）；R-034 于 2026-12-09 裁决（pwd claim / 改密后旧 token 失效 / session scope；D3 T06b 前置限流语义固化于本文 v1.10）；R-024 与 R-044 P0-1 固化于本文 v1.11，T03 阶段 A 写入契约固化于本文 v1.12，A2 通知契约固化于本文 v1.13，A2-1 写入校验固化于本文 v1.14，T03 B SSE 读路径固化于本文 v1.15，R-044 Classes C-01～C-09 固化于本文 v1.16，R-044 Classes-01 固化于本文 v1.17，R-044 Classes B01–B04 固化于本文 v1.18，R-044 CSV 固化于本文 v1.19，R-044 用户管理与账号恢复固化于本文 v1.20，R-044 P0-4 权重固化于本文 v1.21，R-044 P0-2/5/6 固化于本文 v1.22，R-045 会话尝试编号分配固化于本文 v1.22.1，R-047 固化于本文 v1.23，R-049 固化于本文 v1.24，R-050 固化于本文 v1.25，R-051 固化于本文 v1.26，R-053 固化于本文 v1.26.1，R-054 固化于本文 v1.27，R-056 固化于本文 v1.28，R-057 固化于本文 v1.29，R-058 固化于本文 v1.30，R-059 固化于本文 v1.31，R-060 固化于本文 v1.32，R-062 固化于本文 v1.33，R-063 固化于本文 v1.34，R-065 固化于本文 v1.35，R-066 固化于本文 v1.36，R-067 首批固化于本文 v1.37，R-068 会话详情固化于本文 v1.38、运行器只读观察固化于本文 v1.39、历次领取离线核验固化于本文 v1.40、清理退避时点核验固化于本文 v1.41、班级日志评价列表固化于本文 v1.42、已确认日志报告列表固化于本文 v1.43、中断后逐资源核验固化于本文 v1.44、终态与退占提交核验固化于本文 v1.45、租约与心跳离线判定固化于本文 v1.46、启动期限与原结果核验固化于本文 v1.47、中断后原创建步骤核验固化于本文 v1.48、重启后原状态与停止竞争核验固化于本文 v1.49、续租历史结果核验固化于本文 v1.50、续租历史与锁后最新租期联验固化于本文 v1.51、多种停止原因竞争与首笔核验固化于本文 v1.52，R-073 首笔停止与退占联验固化于本文 v1.53，R-087 G3 离线拒绝边界固化于本文 v1.54，R-096 验证者本地采集与复核固化于本文 v1.55，R-099 场景运行配置本地校验固化于本文 v1.56，R-100 原版本代理端口与目标离线核验固化于本文 v1.57，R-101 心跳停止与独立验证明细联验固化于本文 v1.58，R-103 A1 文件保护声明离线核验固化于本文 v1.59，R-103 A2 原版本镜像与创建限额离线核验固化于本文 v1.60，R-103 A3 身份及隔离证据离线核验固化于本文 v1.61，R-103 A4 原目标撤权与审计离线核验固化于本文 v1.62，R-105 管理员沙箱台账只读列表固化于本文 v1.63，R-106 单条沙箱台账只读详情固化于本文 v1.64，R-113 A 验证端本地双源适配固化于本文 v1.65，R-113 B/C 生命周期本地业务入口固化于本文 v1.66，R-117 历史事件查询固化于本文 v1.67，R-132 历史与 SSE 消费细则固化于本文 v1.68）。任何与 brief【已确认】冲突的改动必须先更新 §6 并获得用户确认；前端类型以 §3.4 与 OpenAPI 生成物为准，后端以 §3.5 Pydantic 为准，字段名不得单侧修改。
