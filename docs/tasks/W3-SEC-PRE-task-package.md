# W3-SEC-PRE 任务包（草案）

## 1. 状态与边界

- 状态：**草案，待用户批准**。本文件是 docs/architect 的 W3 安全前置设计输入，不是已批准契约，不是 phase2 修订，不授权任何代码、测试或部署变更。
- 基线：W1 tag `w1-complete`；main `9c12105`；phase2 v1.10；R-039（W0/W1 只追加）；T06 仍 CONDITIONAL，auth 不得部署；F4 仅对当前 Compose 拓扑有效。
- W0/W1：只允许追加式变更；不删除、不改写既有事件、路由、表、测试或安全语义。需改既有语义时停止上报，走 phase2 升版与用户裁决（R-039）。W2 不因本文件改变范围，继续 T04b ConfigService LISTEN/热加载、T03 events、admin users/classes/CSV/weights/quotas 等既定任务；本文件主体不在 W2 实现。
- 特殊需求来源：用户 2026-12-09 桌面交接文件 `C:\Users\Administrator\Desktop\CyberLab_W3_SECURITY_HANDOFF.md`（v0.1 draft，428 行）。该文件只作输入，不复制原文；本文件是其仓库内压缩版。
- 非目标：本文件不实现完整攻击轨迹 UI、实时告警系统、管理员全域监控、SIEM/IDS 运营；不写沙箱、网络或审计代码。

## 2. 需求摘要

**R1 学生行动轨迹** — 目标：记录一次学习/攻防过程的登录/登出/失败登录/改密、会话、场景、沙箱、终端摘要、`/range` 请求摘要、flag 结果、代码产物、推演动作、策略拦截、教师/管理员查看行为，支持复盘、审计与取证。
- 非目标：不做键盘级全量录制（除非用户明确要求并完成隐私评审）；不记录密码、token、flag 明文、完整 prompt、完整学生输入；轨迹默认不参与评分。

**R2 攻击路线/攻击路径** — 目标：把会话内动作、目标、结果关联为可追溯路径，字段含 `session_id`、`actor_id`、`target`、`action`、`result`、时间、来源；可按会话、学生、班级、场景、时间过滤；区分授权练习与越界/异常动作；标注证据来源与置信度。
- 非目标：不把攻击路径等同真实攻击；不用 LLM 猜攻击链（优先规则/事件关联）；不对外提供学生完整攻击能力画像；W3 不要求图数据库。

**R3 异常行为与实时告警** — 目标：发现可能威胁平台、校园网或公网的行为（出网、宿主机/元数据、扫描/暴力、异常 DNS、逃逸特征、策略拦截突增、资源滥用、终端/网络行为与场景预期明显不符），事件先落库再经 EventBus/SSE 推送；教师只看本班、管理员看全局、学生只看本人脱敏提示；告警有 `severity`、状态、确认人、确认时间、关闭原因，去重并写审计。
- 非目标：不做完整 SIEM；不把公网 IDS 告警直接当学生行为告警；**不自动处罚**，处罚由教师/管理员按学校规则决定。

**R4 网络隔离与出网防护** — 目标：学生即使拿到容器 shell、运行扫描器或自写 socket，也不能访问真实校园网、公网、宿主机或云元数据；默认拒绝出网；IPv4/IPv6 同时处理；封禁 `169.254.169.254`、RFC1918、链路本地、校园网段、宿主机网关；DNS 只走受控解析器，阻止 DoH/DoT/DNS 隧道；Range Proxy 是唯一靶场入口且不能成为通用出网代理；策略由平台强制，学生不能自行配置。
- 非目标：不靠 IDS 阻断；不放宽为“只记录”；任何放行必须有契约、日志和测试。

**R5 容器加固与运行时** — 目标：非 root 运行；业务容器不挂 Docker socket；`cap_drop=ALL`、`no-new-privileges`、只读根、tmpfs noexec；自定义 seccomp；评估 userns-remap；CPU/内存/PID/磁盘/输出配额；评估 gVisor/Kata 并记录兼容性、性能、运维成本。
- 非目标：运行时选型不由实现者自行拍板；不改既有 flag 文件权限与 `app`/`player` 用户约定（§5.15/§5.17）。

**R6 并发、配额与 kill switch** — 目标：明确 API/worker/沙箱/SSE/WS/DB 连接池容量上限；沙箱启动有队列与并发上限；Argon2 并发有界；单实例限流器在多 worker 下必须钉死单实例或改共享存储；支持单会话、单用户、全部沙箱 kill switch 并记录生效时间。
- 非目标：不把“50 名学生”写成产品硬上限；压测目标由实际硬件决定，建议以 50 为设计参考。

**R7 审计、隐私、合规与取证** — 目标：明确学生本人、教师本班、管理员全局可见；教师/管理员查看轨迹与告警必须写审计；明确留存期、删除策略、导出审批；脱敏不存密码/token/flag/完整 prompt/Cookie；学校授权、使用条款、学生告知、违规处置由用户/学校决定；**真实外部攻击与平台内学生行为分开建模**。
- 非目标：本文件不替学校做法律/合规决定。

## 3. 控制差距矩阵

| 控制项 | 现有 | 缺口 | 归属 | 优先级 |
|---|---|---|---|---|
| 每会话网络隔离 | 已有 `internal=true`（§1.2/§4.2） | 验证无额外网络、无网关、无 IPv6 逃逸 | W3 | P0 |
| 默认拒绝出网 | 原则已写（§1.2/§5.8） | 缺宿主机 DOCKER-USER/nftables 强制与验收 | W3/W4 ops | P0 |
| IPv6 | 未明确 | 关闭或同等默认拒绝 | W3 | P0 |
| 元数据/RFC1918/校园网/宿主网关 | 未明确 | 封禁清单、可配置、测试 | W3 | P0 |
| DNS/DoH/DoT/隧道 | 未明确 | 受控解析器、白名单、日志 | W3 | P0 |
| Range Proxy 唯一入口 | 已有方向（§1.2/§5.16） | 证明代理不能被当通用出网代理 | W3 | P0 |
| 容器 hardening | 部分已有（§5.8） | 缺 seccomp、userns 评估、磁盘配额 | W3 | P1 |
| 运行时选型 | 未定 | runc/gVisor/Kata ADR 与兼容性测试 | W3 前裁决 | P0 |
| Docker socket | 已有方向（§1.2/§5.8） | 测试业务容器不可访问 | W3 | P0 |
| 单用户/单会话/全部 kill switch | 有单沙箱 force-reap | 缺全局/用户级契约与生效时间测试 | W3 | P0 |
| 终端命令审计 | 只有 open/close（§3.8） | 命令摘要 schema、脱敏、留存 | W3 设计/W4 完整 | P1 |
| 流量/conntrack/丢包告警 | 无 | ops 采集、告警、取证 | W4 | P1 |
| IDS | 无 | Suricata 等检测层，不能替代防护 | W4 | P2 |
| 学生轨迹 API/UI | 部分事件基础 | 专用时间线、攻击路径、权限 | W4+ | P1 |
| 异常实时告警 | 无 | 规则/风险引擎、SSE、确认流 | W4+ | P1 |
| 并发压测 | 未做 | 50 用户/沙箱/SSE/登录压测 | W3/W4 | P0 |
| 管理员查看审计 | 未完整 | `admin.trajectory_viewed` 等事件 | W4+ | P1 |
| 学校授权/使用条款 | 未定 | 用户/学校裁决 | 立即 | P0 |

## 4. phase2 追加建议

> 以下全部是**建议**，由 architect 评审后升 phase2 v1.11+ 并登记 R 系列；未批准前不得进 W1/W2 代码。名称、字段、错误码均待 architect 定。

### 4.1 事件类型（追加，不改既有枚举）

| 建议 event_type | payload 必填字段 | 默认 visibility | 生产者 |
|---|---|---|---|
| `terminal.command` | `sandbox_id, session_id, student_id, command_summary, command_digest, occurred_at` | teacher | range_proxy/SandboxManager |
| `http.request` | `sandbox_id, session_id, method, target_host, target_path, status_code, duration_ms, occurred_at` | teacher | range_proxy |
| `security.egress_denied` | `sandbox_id, session_id, student_id, target, protocol, rule_id, occurred_at` | teacher | 宿主机策略采集/SandboxManager |
| `security.anomaly` | `alert_id, alert_type, severity, status, evidence_event_ids, occurred_at` | teacher | 检测器/ops 采集（W4 规则） |
| `security.alert_acknowledged` | `alert_id, actor_id, acknowledged_at, note_digest` | admin | API |
| `admin.trajectory_viewed` | `actor_id, target_student_id, scope, query_digest, viewed_at` | admin | API |
| `admin.kill_switch` | `scope, target_ids, actor_id, result, effective_at` | admin | API/SandboxManager |

- 约束：只追加，旧消费者忽略未知类型/字段；不存 flag、密码、token、完整 prompt、原始 Cookie/body、ticket 查询参数；`terminal.command` 的完整命令/击键级别待 §7-4 裁决前只存摘要与不可逆 digest。
- `security.*` 事件对教师按本班过滤、管理员全局；学生提示由 API 脱敏返回，不新增学生可见事件，避免跨班泄露。

### 4.2 数据模型（建议草案，未批准）

- 复用 `events` 作为主时间线，不新建第二套事件流；攻击路径先用 `events` 查询/派生视图，不引入图数据库，不急于物化大表。
- 建议新增 `security_alerts`，作为告警状态机；`events` 存证据，`security_alerts` 存状态与确认信息。**真实外部攻击与平台内学生行为分开建模**：`origin IN ('student_action','external_attack','unknown')`；`dedupe_key` 含时间窗，`external_attack` 允许 `student_id` 为空。

```sql
-- 建议草案；字段名/约束待 architect 定，未批准
CREATE TABLE security_alerts (
    alert_id TEXT PRIMARY KEY, session_id TEXT REFERENCES sessions(session_id) ON DELETE RESTRICT,
    student_id TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    class_id TEXT REFERENCES classes(class_id) ON DELETE RESTRICT, alert_type TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('student_action','external_attack','unknown')),
    severity TEXT NOT NULL CHECK (severity IN ('low','medium','high','critical')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','acknowledged','closed')),
    dedupe_key TEXT NOT NULL, evidence_event_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    acknowledged_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    acknowledged_at TIMESTAMPTZ, closed_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_security_alerts_origin_student CHECK (origin <> 'student_action' OR student_id IS NOT NULL)
);
CREATE UNIQUE INDEX ux_security_alerts_dedupe ON security_alerts (dedupe_key);
CREATE INDEX ix_security_alerts_student_created ON security_alerts (student_id, created_at);
CREATE INDEX ix_security_alerts_status_severity ON security_alerts (status, severity);
```

- 终端命令/请求审计：W3 先落 `events` payload；是否单独建表取决于留存与查询需求，待 architect 评估；攻击路径派生结果必须带 `evidence_event_ids` 与 `confidence`，无证据不得标为事实。所有新表/字段只追加，不改 W0/W1 表语义。

### 4.3 API 草案（建议，未批准）

| 方法/路径 | 权限 | 响应/请求 | 错误码 | 备注 |
|---|---|---|---|---|
| `GET /admin/students/{student_id}/timeline` | 管理员 | 查询 `from/to/event_type` → `Page<EventView>` | 401,403,404,422,429 | 每次查看写 `admin.trajectory_viewed` |
| `GET /admin/sessions/{session_id}/trajectory` | 管理员 | → `TrajectoryView`（事件 + 动作 + 证据） | 401,403,404,429 | 派生视图，不新增第二套存储 |
| `GET /admin/attack-paths?student_id=&session_id=&from=&to=` | 管理员 | → `Page<AttackPathView>` | 401,403,422,429 | 规则/事件关联；带证据与置信度 |
| `GET /admin/security/alerts` | 管理员 | 查询 `status/severity/session_id/from/to` → `Page<SecurityAlertView>` | 401,403,422,429 | 全局 |
| `POST /admin/security/alerts/{alert_id}/ack` | 管理员 | `{note?}` → `SecurityAlertView` | 401,403,404,409,422,429 | 写 `security.alert_acknowledged` |
| `GET /classes/{class_id}/security/alerts` | 本班教师/管理员 | 查询 → `Page<SecurityAlertView>` | 401,403,404,422,429 | 教师限本班 |
| `POST /admin/sandboxes/kill-switch` | 管理员 | `{scope:'session'\|'student'\|'all', target_ids?}` → `KillSwitchResponse{scope,affected_count,effective_at}` | 401,403,404,409,422,429 | 写 `admin.kill_switch`；高影响操作二次确认待裁决 |

- 分页、时间过滤、审计查看行为沿用既有 `ApiError`；429 沿用 `RATE_LIMITED` + `Retry-After`（R-033）。教师轨迹入口源文件未列，是否新增 `/classes/{class_id}/students/{student_id}/timeline` 待 architect 确认（§7-9）。

### 4.4 配置键（候选，未批准）

| 领域 | 候选键 | 语义/生效 | 备注 |
|---|---|---|---|
| 出网/DNS | `security.egress_allowlist`、`security.blocked_cidrs`、`security.dns_policy` | 部署层强制，只读快照 | 网络名不是配置键（§5.13） |
| 终端审计 | `audit.terminal_command_level`、`audit.retention_days` | immediate | 级别（off/summary/full）待 §7-4 |
| 告警 | `security.alert_thresholds`、`security.alert_dedupe_window_seconds` | immediate | W4 规则消费 |
| kill switch | `security.kill_switch_timeout_seconds`、`security.kill_switch_require_confirm` | immediate | 二次确认待裁决 |
| 并发/池 | `sandbox.max_concurrent_provisions`、`sandbox.queue_max_depth`、`api.db_pool_size`、`sse.max_connections` | snapshot/immediate 待定 | 压测后定值 |
| 留存 | `audit.trajectory_retention_days`、`audit.alert_retention_days` | 定时清理 | 待学校裁决 |

- 新键必须进 §2.3.2 种子与 §5.13 生效表，41 键表升版；不得绕过 ConfigService（C-16）。值不满足约束时 422 `INVALID_CONFIG_VALUE`，不落库（R-012）。

### 4.5 权限与审计

- 权限：管理员可看全局，但每次查看轨迹/告警写审计事件；教师只看本班，跨班需管理员；学生只看本人脱敏告警/结果；导出需审批并写审计；留存、删除、法律保全流程待学校裁决（§7-5）。
- 审计与处罚：告警查看、确认、关闭均写审计；`admin.kill_switch` 记录范围、操作人、结果、生效时间；**不自动处罚**，`security_alerts` 只记录与提示，处罚由教师/管理员按学校规则决定（R3/R7）。

## 5. W3/W4 拆分

**W2（不实现本文件主体）**
- T04b ConfigService LISTEN/热加载；T03 events types/store/bus/SSE；admin/users、classes、CSV、weights/quotas。
- 可在 W2 末尾完成 phase2 安全追加与 ADR，不写沙箱/网络代码；本文件不改 W2 范围。

**W3 实现项（每项须单独任务包、预算、测试）**

| 项 | 内容 | 依赖 | 优先级 |
|---|---|---|---|
| W3-00 | 运行时 ADR：runc/gVisor/Kata 兼容性、性能、运维成本 | 用户裁决 §7-1 | P0 |
| W3-01 | 默认拒绝出网、IPv6、封禁网段、宿主网关、元数据 | ops nftables/DOCKER-USER；§1.2 | P0 |
| W3-02 | DNS 受控解析、DoH/DoT/隧道阻断、日志 | W3-01 | P0 |
| W3-03 | Range Proxy 反代边界与“非通用出网代理”证明 | W3-01；§5.16 | P0 |
| W3-04 | 容器 hardening：seccomp、userns 评估、磁盘/输出配额 | W3-00；§5.8/§5.17 | P1 |
| W3-05 | 单会话/单用户/全部 kill switch、生效时间、审计 | 现有 force-reap；§3.3 | P0 |
| W3-06 | 终端命令/HTTP 请求最小审计与脱敏 | T03 events（W2） | P1 |
| W3-07 | 并发/队列/连接池上限，Argon2 有界，限流器单实例假设 | T04b（W2）；W1 限流代码 | P0 |
| W3-08 | 压测：50 用户登录/沙箱/SSE/10 分钟扫描，记录 P95/内存/CPU/失败率 | W3-01..07 | P0 |
| W3-09 | 独立安全审查（网络/沙箱/审计/权限），blocker/major 清零 | W3-01..08 | P0 |

**W4+（完整轨迹与实时告警）**
- 管理员/教师轨迹 UI；攻击路径图与查询；异常规则/风险评分/告警确认流；终端命令/流量留存与取证；IDS/告警运营；隐私、授权、留存、审计完善。上述项只追加，不删除 W0/W1 事件、路由、表、测试。

## 6. 测试/验收矩阵

| 域 | 可执行断言/验收 | 阶段 |
|---|---|---|
| 网络-公网 | 靶场 `curl -m 3 http://1.1.1.1` 非 0；产生 `security.egress_denied` | W3 |
| 网络-内网/校园/元数据 | 靶场访问 `10.0.0.1`、配置的校园网测试 CIDR、`169.254.169.254` 均非 0；告警 | W3 |
| 网络-宿主/IPv6 | `getent hosts host.docker.internal` 失败；宿主网关不可达；IPv6 公网/链路本地不可达 | W3 |
| 网络-DNS/代理 | `dig @8.8.8.8`、DoH/DoT、DNS 隧道失败或被受控解析器拦截；`range_proxy` 作为代理/`CONNECT` 隧道拒绝 | W3 |
| 网络-纵深 | 给靶场额外挂一个 bridge 网络后仍不能出网 | W3 |
| 容器-socket/加固 | 业务容器无 Docker socket；inspect `Config.User=10001`、`CapDrop=[ALL]`、`no-new-privileges`、`ReadonlyRootfs=true`、tmpfs `noexec` | W3 |
| 容器-seccomp | 异常 syscall（如 `unshare`/`mount`）返回 `Operation not permitted` | W3 |
| 容器-配额 | CPU/内存/PID/磁盘/输出超限被限/杀；宿主不受影响 | W3 |
| 容器-逃逸 | privileged/mount/namespace 尝试被阻断并告警；IDS 不计为阻断 | W4 检测 |
| 并发-登录 | 50 并发登录，Argon2 内存/线程不崩；429 有 `Retry-After` | W3 |
| 并发-沙箱 | 50 并发启动；队列、启动超时、失败率可观测 | W3 |
| 并发-实时/持续 | 50 SSE/WS 连接，Nginx/worker 不崩、DB 池不耗尽；10 分钟持续扫描记录 P95、内存、CPU、失败率 | W3 |
| 轨迹/审计 | 登录、会话、沙箱、终端、`/range`、flag、代码、推演、策略均有事件；查看轨迹写 `admin.trajectory_viewed` | W3/W4 |
| 告警 | 实时推送教师/管理员；学生版脱敏；去重、确认、关闭、审计 | W4 |
| 脱敏 | events/日志/报告中 grep `flag{`、密码、token、完整 prompt 均为空 | W3 |
| 留存 | 留存/删除策略可按配置执行并留审计 | W4 |
| 负向-绕过 | 学生自写 socket/扫描器不能绕过 Range Proxy 出网 | W3 |
| 负向-内部/策略/越权 | 学生不能访问平台内部服务/DB/Redis；不能修改网络策略；管理员不能越过最终角色模型看非授权范围 | W3 |
| 负向-检测层 | 任何“只记录不阻断”的控制在契约/UI/报告中明确标注为检测层 | W3 |

```bash
# 网络/容器负向断言（占位符由测试夹具注入；不得使用真实校园网目标）
docker run --rm --network range_internal_<sbn> --entrypoint sh <range_image> -c 'curl -sS -m 3 http://1.1.1.1'                 # 期望非 0
docker run --rm --network range_internal_<sbn> --entrypoint sh <range_image> -c 'curl -sS -m 3 http://169.254.169.254/'      # 期望非 0
docker run --rm --network range_internal_<sbn> --entrypoint sh <range_image> -c 'getent hosts host.docker.internal'          # 期望非 0/空
docker run --rm --network range_internal_<sbn> --entrypoint sh <range_image> -c 'curl -6 -sS -m 3 http://[2606:4700:4700::1111]' # 期望非 0
docker exec <range_container> sh -c 'test ! -S /var/run/docker.sock'                                                          # 期望 0
docker inspect <range_container> --format '{{.Config.User}} {{.HostConfig.CapDrop}} {{.HostConfig.SecurityOpt}} {{.HostConfig.ReadonlyRootfs}}' # 期望 10001 [ALL] no-new-privileges true
```

## 7. 待用户/学校/architect 裁决

1. 是否接受 runc 共享内核风险；是否采用 gVisor/Kata（对应 W3-00）。
2. 校园网/公网访问授权、使用条款、学生告知与违规处置。
3. 管理员全域可见范围；是否需要分级管理员/审批/双人复核。
4. 终端命令记录级别：摘要/完整命令/键击；留存期。
5. 轨迹/告警数据留存期、导出审批、删除策略。
6. “真实攻击行为”定义：平台内学生行为、外部攻击平台，还是两者都要。
7. 并发设计目标：50 学生是否为硬上限；硬件规格。
8. 是否允许 IDS/流量审计采集；法律与运维责任。
9. 哪些能力必须在 W3 前完成，哪些可 W4+（含教师轨迹入口是否新增）。
10. 是否将本文件转为正式 W3 任务包/phase2 升版。

## 8. 来源索引

- 源文件：`C:\Users\Administrator\Desktop\CyberLab_W3_SECURITY_HANDOFF.md`（v0.1 draft，428 行，2026-12-09；仅输入，未复制原文）。
- phase2 v1.10：§1.2 部署拓扑、§3.8 事件、§4.2 沙箱拉起、§5.8 安全红线、§5.13 配置生效、§5.15 flag、§5.16 票据/Cookie、§5.17 镜像规范；§2.3.2 种子与 41 键表。
- 决策日志：R-033（可信代理/限流）、R-035（T06b 常量）、R-038（OPS/F4 条件关闭）、R-039（W0/W1 冻结与 W4 backlog）。
- W1 代码/文档：`backend/src/cyberlab/api/middleware/rate_limit.py`、`backend/src/cyberlab/domain/auth/password.py`、`docker/nginx.conf`、`docker/ops-smoke.sh`、`docs/progress/HANDOFF.md`、`docs/progress/PROGRESS.md`、`docs/tasks/W1-task-package.md`、`docs/development-governance.md`；源文件引用的外部专家 Q4–Q8/Q10 未在本仓库核验，只作线索。

## 9. 执行规则

- **先契约后代码**：本文件任何建议须经 architect 升版 phase2 并登记 R 系列后才可进 W3 任务包；本任务不写代码、不改 phase2、不加测试。
- 每个 W3 项单独任务包：允许文件、按文件行数估算、预算、80% 停点、独立安全审查；不得跨阶段或先写后拆。
- 安全相关变更（网络、沙箱、审计、鉴权、DataSanitizer、llm_gateway）必须独立安全审查，blocker/major 清零。
- 不引入真实凭据、真实学生数据、真实校园网扫描目标；使用占位符/测试夹具；secrets 走 Docker secrets。
- **默认拒绝是主防护**；IDS/流量审计仅检测层，不得写成阻断能力；任何“只记录不阻断”的控制必须标明检测层。
- W0/W1 只追加：不删除/不改写既有事件、路由、表、测试或安全语义；新需求只追加（R-039）。红线保留：**真实外部攻击与平台内学生行为分开建模**；**不自动处罚**；flag 明文不进 LLM/事件/日志/报告（§5.8/§5.15）。
