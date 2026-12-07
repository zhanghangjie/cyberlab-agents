# 需求收敛输出（阶段一）

> 版本 v1.1 · 2026-12-04 · 基线：`D:\buddy\cyberlab-agents\docs\project-brief.md`（v0.2 已定稿，已完整通读）
> 增补：2026-12-04 契约审查决议（`docs/contract-review-decision-log.md`，54 项已由用户逐条拍板）对本文件的若干条目作出更新（M-07 评分公式、权重作用域收窄、evaluations 状态与可空字段、事件 payload 完整契约等）。**冲突处以 brief v0.3 与 phase2 v1.6 为准**；本文件保留为阶段一历史产物，不再逐条回改（US-001 按 R-012 用户批准回写）。
> 输入补充：主对话任务描述中的用户需求（本地账号+JWT+预留 SSO、班级、2 个靶场场景、四维评价与报告/CSV、React 前端、Linux Docker Compose、6 个智能体入口）。
> 说明：仓库内 Demo 版架构文档的契约已被 project-brief §2.5 判定作废，本输出仅复用其 ID 前缀命名，不作为需求依据；所有冲突与待定项见第 6 部分。

## 0. 基线与全局约定

### 0.1 依据与优先级

| 来源 | 状态 | 使用方式 |
|---|---|---|
| `D:\buddy\cyberlab-agents\docs\project-brief.md` | v0.2 已定稿 | 唯一对齐基线；【已确认】事项不得推翻 |
| 任务提示中的需求补充 | 用户已确认 | 与 brief 一致处照旧；冲突/超范围处进入 §6.2 |
| Demo 版架构文档 | 契约已作废 | 仅复用 ID 前缀；SQLite、5 智能体、不执行代码等假设不采纳 |

### 0.2 ID 前缀

| 类别 | 前缀与实体 | 说明 |
|---|---|---|
| 既有 | usr 用户、skl 技能、scn 场景、ses 会话、msg 消息、tsk 任务、sim 推演、stp 推演步骤、art 代码产物、evl 评估、rev 教师评语、plc 策略事件、llm 模型调用 | 沿用 Demo 文档 §0，brief 未反对 |
| 新增（本输出提出） | cls 班级、asg 场景布置、sbn 沙箱实例、rpt 报告、wgt 权重配置、mst 掌握度记录、evt 事件、lsg 学习信号 | 需用户确认；不改变既有前缀 |

### 0.3 JSON 与命名约定

- 字段名 `snake_case`；枚举值小写 `snake_case`（如 `web_attack`、`auto_draft`）；错误码沿用 brief 的大写常量（如 `POLICY_BLOCKED`），不视为枚举字段。
- ID 统一 `{前缀}_{ULID}`，应用层生成，数据库存 TEXT。
- 时间统一 ISO-8601 UTC；分数 0–100；权重 0–1，四位小数。
- 智能体之间禁止直接调用，只经任务输入/输出、黑板、事件三通道；所有事件先落库再广播。

---

## 1. 用户故事清单

共 28 条：学生 10、教师 6、管理员 2、Sandbox Manager 3、六个智能体 6、LLM 网关 1。编号全局递增。

| 编号 | 角色 | 用户故事 | 优先级 | 验收标准（Given/When/Then） | 关联模块/智能体 |
|---|---|---|---|---|---|
| US-001 | 学生 | 作为学生，我希望用本地账号登录并只看到本班已布置的场景，以便在授权范围内开始实验。 | P0 | Given 已入班且场景未截止，When 登录打开工作台，Then 仅返回本班场景，越权场景 403；Given 密码错误或账号不存在，Then 401 INVALID_CREDENTIALS 且不签发 JWT；Given 账号禁用且密码正确，Then 403 USER_DISABLED；Given JWT 过期，Then 401。错误码语义以 phase2 v1.6 §3.2/§3.3 为准。 | 认证、班级、场景服务、学生工作台 |
| US-002 | 学生 | 作为学生，我希望点击开始场景后自动拉起隔离靶场，以便立即进入真实攻防环境。 | P0 | Given 配额充足，When 点击开始，Then 返回 202 且 session=provisioning，SSE 收到 sandbox.ready 后终端可用；Given 启动失败或 120s 超时，Then sandbox.failed、容器被强制清理、提供重试；Given 配额已满，Then 429 且不创建容器。 | Dispatcher、Sandbox Manager、Docker、SSE |
| US-003 | 学生 | 作为学生，我希望在网页终端里操作靶场并提交 flag，以便完成真实攻击验证。 | P0 | Given sandbox=ready，When 打开终端，Then WebSocket 建立、命令回显、刷新可重连同一实例；Given 提交正确 flag，Then HMAC 摘要校验通过并记录 flag.captured；Given 错误或高频提交，Then 拒绝并限流，不泄露答案。 | 终端代理、flag 服务、评估证据 |
| US-004 | 学生 | 作为学生，我希望向对话伴学提问并获得分级提示，以便在不过度泄题的前提下突破卡点。 | P0 | Given 普通提问，Then 回复不含 hidden、参考路径、flag；Given 冷却已过且请求提示，Then 只发放下一级预设提示并 hint_level+1；Given 冷却中或提示耗尽，Then 429/409 且不调用 LLM。 | tutor、PolicyGuard、LLM 网关 |
| US-005 | 学生 | 作为学生，我希望在推演板上看到自己的轨迹与专家路径的差异，以便理解攻击思路。 | P1 | Given 提交动作，Then 显示本步结果、NPC 行动、对齐状态，且仅含学生可见信息；Given 动作前置条件不满足，Then 422 且不消耗步数；Given 教师查看，Then 可见 hidden 与参考路径。 | simulation、场景规格、推演板 |
| US-006 | 学生 | 作为学生，我希望获得白名单用途的代码辅助并在隔离环境执行，以便完成日志解析、检测规则等任务。 | P1 | Given purpose 在白名单，Then 生成代码并做静态检查；Given 检查通过且请求执行，Then 无网沙箱执行并返回 stdout/exit_code；Given 用途越界，Then 422 POLICY_BLOCKED 并留痕。 | coder、CodeChecker、Sandbox Manager、PolicyGuard |
| US-007 | 学生 | 作为学生，我希望结束场景后立即看到评估卡，以便知道本次实战表现。 | P0 | Given 点击结束，Then session=completing、沙箱销毁、评估任务入队；Given 评估完成，Then 评估卡显示实战分、三维待教师评分、证据时间线；Given 评估重试耗尽，Then 会话保持 completing，可重新触发且不丢证据。 | evaluator、reporter、Dispatcher |
| US-008 | 学生 | 作为学生，我希望补充并确认报告草稿，以便报告进入教师评定。 | P0 | Given 草稿生成，When 学生补充并确认，Then report=student_confirmed 且锁定版本；Given 未确认，Then 教师不可评定；Given 教师退回，Then 可生成新版本且旧版本保留。 | reporter、报告服务、教师端 |
| US-009 | 学生 | 作为学生，我希望断线或关闭浏览器后能被妥善处理并支持重连，以便不丢实验进度。 | P0 | Given 断网超过宽限，Then 沙箱回收、session=aborted、重新进入显示原因；Given TTL 内重连，Then 恢复同一 sandbox 与未完成会话；Given 容器丢失，Then 提示 sandbox_lost 并可重建，保留会话记录。 | Sandbox Manager、会话服务、SSE |
| US-010 | 学生 | 作为学生，我希望完成蓝队日志分析场景，以便练习溯源与处置。 | P1 | Given 选择日志场景，Then 不创建容器，直接加载静态日志；Given 提交可疑源、时间线、处置建议，Then 结构化保存为评估证据；Given 场景随机化，Then 每学生数据集与噪声种子不同。 | 场景服务、simulation/evaluator、日志数据集 |
| US-011 | 教师 | 作为教师，我希望建班、加学生并按班布置场景，以便组织课程实验。 | P0 | Given 教师登录，When 建班并导入学生，Then 成员 active 且学生可见；Given 选择场景、截止时间、次数并布置，Then 生成 assignment；Given 非本班教师，Then 403。 | 班级、场景、assignment |
| US-012 | 教师 | 作为教师，我希望查看班级看板与学情，以便掌握整体进度和弱项。 | P0 | Given 班内有进行中/已完成会话，Then 看板显示进度、平均分、掌握度热力、异常与拦截；Given 学生未开始，Then 显示未开始，不编造数据；Given 数据刷新，Then SSE/轮询更新，演示延迟小于 5s。 | profile、评估、事件、教师端 |
| US-013 | 教师 | 作为教师，我希望对报告打三维人工分并复评，以便形成最终成绩。 | P0 | Given 报告 student_confirmed，When 打创新/协作/素养分并写评语，Then 按权重快照计算并固化总分；Given 改分，Then 生成新版本并留痕；Given 权重变更，Then 不影响已确认评估。 | evaluator、weight_configs、教师端 |
| US-014 | 教师 | 作为教师，我希望审阅、退回或归档报告，以便完成教学闭环。 | P0 | Given 审阅，Then 可批注、退回、通过；Given 通过，Then report=archived 且不可改，可导出 Markdown；Given 报告未确认，Then 不在待评列表。 | reporter、报告服务 |
| US-015 | 教师 | 作为教师，我希望导出班级成绩 CSV，以便归档和教务使用。 | P0 | Given 选择班级与时间范围，Then 导出 CSV（学号/姓名/场景/各维分/总分/状态/时间）；Given 无数据，Then 导出表头与提示，不报错；Given 非本班，Then 403。 | 评估、班级、导出服务 |
| US-016 | 教师 | 作为教师，我希望查看 PolicyGuard 拦截记录，以便发现越界提问与泄题风险。 | P1 | Given 发生拦截，Then 教师可查时间、学生、规则、阶段、摘要；Given 非本班，Then 不可见；Given 敏感原文，Then 仅存摘要或打码。 | PolicyGuard、policy_events、教师端 |
| US-017 | 管理员 | 作为管理员，我希望管理用户、角色与账号状态，以便控制平台访问。 | P0 | Given 创建/禁用用户或改角色，Then 生效并审计；Given 禁用用户，Then 其 JWT 被拒绝；Given 非管理员，Then 403。 | 认证、用户服务、审计 |
| US-018 | 管理员 | 作为管理员，我希望注册场景镜像并配置沙箱配额，以便安全运营靶场。 | P1 | Given 注册镜像 digest、版本、上下架，Then 学生只能看到 published；Given 配置并发、CPU、内存、TTL、端口池，Then Sandbox Manager 生效；Given 镜像未扫描或未固定 digest，Then 拒绝发布（建议）。 | 场景服务、Sandbox Manager、配置中心 |
| US-019 | Sandbox Manager | 作为 Sandbox Manager，我希望严格执行沙箱生命周期状态机，以便每个实例可追踪、可回收。 | P0 | Given provision，Then 严格按 provisioning→ready→running→stopping→destroyed 流转，每次落库并写事件；Given 任一步失败，Then 进入 failed/orphaned 且可清理，不跳过 stopping；Given 重复 provision 同一 sandbox_id，Then 幂等返回现有实例。 | Sandbox Manager、events、DB |
| US-020 | Sandbox Manager | 作为 Sandbox Manager，我希望通过心跳续租与 TTL 回收，以便兜住学生直接关浏览器的情况。 | P0 | Given running，When 每 30s 心跳，Then 续租 lease_expires_at；Given 超过宽限或 TTL 到期，Then 强制回收并写事件、session=aborted；Given 非属主续租，Then 403。 | Sandbox Manager、会话服务 |
| US-021 | Sandbox Manager | 作为 Sandbox Manager，我希望重启对账并清理孤儿容器，以便不产生僵尸容器。 | P0 | Given 平台重启，Then 按 label 对账：无 DB 记录容器删除、DB 活跃但容器缺失标 failed；Given 定时对账发现超租约，Then 回收；Given 删除失败，Then 重试 3 次后置 orphaned 并告警。 | Sandbox Manager、Docker、DB |
| US-022 | 学情画像智能体 | 作为学情画像智能体，我希望消费学习信号并更新 Elo 掌握度，以便给出个性化路径。 | P0 | Given 会话完成或评估确认，Then 消费 learning_signals 并按 Elo 更新技能，提示解出降权；Given LLM 不可用，Then 模板摘要但掌握度仍更新；Given 无新信号，Then 幂等不重复加分。 | profile、skill_mastery、LLM 网关 |
| US-023 | 对话伴学智能体 | 作为对话伴学智能体，我希望在 LLM 不可用时降级且坚持拒答规则，以便辅导不中断、不泄题。 | P0 | Given LLM 超时，Then 返回预设提示原文或引导问句，任务不失败；Given 学生索要答案，Then 拒答并留痕且不调用 LLM；Given 输出含 flag 样式或 hidden 内容，Then post 过滤/打码后再发送。 | tutor、PolicyGuard、LLM 网关 |
| US-024 | 攻防推演智能体 | 作为攻防推演智能体，我希望对齐学生轨迹与专家路径，以便量化达成、偏离和绕路。 | P1 | Given 学生轨迹与专家路径，Then 输出 matched/deviated/detour/coverage 并按可见性裁剪；Given LLM 不可用，Then 模板旁白但量化结果不变；Given 反事实请求，Then 仅在场景攻击图内输出，不自由生成新攻击方案。 | simulation、场景规格、推演板 |
| US-025 | 程序编写智能体 | 作为程序编写智能体，我希望生成代码、静态检查并在沙箱执行，以便安全辅助实验。 | P1 | Given 白名单用途，Then 生成代码并静态检查；Given LLM 不可用，Then 返回 TASK_FAILED，不降级，可重试；Given 静态检查不通过，Then artifact=rejected 且不执行。 | coder、CodeChecker、Sandbox Manager |
| US-026 | 实验评估智能体 | 作为实验评估智能体，我希望用确定性公式计算实战分并生成评语，以便成绩可复现、可申诉。 | P0 | Given 证据齐全，Then 实战分按公式计算、三维待教师、评语 LLM 或模板；Given 证据缺失，Then 标记 missing 并转教师复核，不编造；Given 同一输入重复计算，Then 结果一致。 | evaluator、events、weight_configs |
| US-027 | 报告助手智能体 | 作为报告助手智能体，我希望生成含证据引用的 Markdown 草稿，以便学生快速完成报告。 | P0 | Given 评估完成，Then 生成含时间线与证据引用的 Markdown；Given LLM 不可用，Then 纯证据草稿仍可提交；Given 学生确认，Then 锁定版本，教师退回可生成新版。 | reporter、报告服务、events |
| US-028 | 平台（LLM 网关） | 作为平台，我希望 LLM 调用失败时统一降级并记账，以便智能体不因模型不可用而整体失败。 | P0 | Given 任一 tier 调用失败，Then 重试 1 次后抛 LLM_UNAVAILABLE，智能体走降级（coder 除外）；Given 每次调用，Then 写 llm_calls；Given mock 模式，Then 离线可演示且输出确定。 | LLM 网关、全部智能体 |

---

## 2. 核心业务流程图（Mermaid）

共 6 张：全闭环（含异常）、沙箱状态机、对话伴学、攻防推演、代码辅助、评估-报告-画像。

### 2.1 场景生命周期全闭环（含容器失败、学生离线、LLM 降级）

```mermaid
flowchart TD
  subgraph CLIENT["学生端 / 教师端"]
    A1["学生点击开始场景"]
    A2["打开终端或 HTTP 靶场"]
    A3["做题：动作 / flag / 对话 / 代码"]
    A4["学生点击结束场景"]
    T1["教师评分与复评"]
    T2["归档并导出 Markdown / 班级 CSV"]
  end
  subgraph PLAT["API + Orchestrator / Dispatcher"]
    B1{"鉴权 + 班级授权 + 配额"}
    B1N["403 / 429<br/>不创建会话"]
    B2["创建 session=provisioning"]
    B3["入队 sandbox_provision"]
    B4["事件先落库再推送<br/>SSE / WebSocket"]
    B5["会话心跳与租约续期"]
    B6["session=completing<br/>请求销毁沙箱"]
    B7["evaluator 确定性计分"]
    B8["报告证据草稿<br/>学生补充并确认"]
    B9S["标记 session=aborted"]
    B9A["转教师复核<br/>保留证据"]
  end
  subgraph SBX["Sandbox Manager + Docker Engine"]
    C1["create + start<br/>label / internal 网络 / 限额"]
    C2{"120s 内 ready?"}
    C3F["remove force 清理残留"]
    C3D["stop 10s + remove force"]
    C4["sandbox=ready<br/>签发短期终端票据"]
    C5["sandbox=running<br/>TTL 租约生效"]
    C6["sandbox=destroyed<br/>写生命周期事件"]
    C6Q{"销毁时会话状态"}
    C7["启动 / 每 60s 对账"]
    C8["sandbox=failed<br/>SSE 通知 + 重试入口"]
    C9["无 DB 记录或已超租约的容器"]
  end
  subgraph AG["六个智能体"]
    D1["tutor / simulation / coder 介入"]
    D2{"LLM 可用?"}
    D3["确定性降级<br/>预设提示 / 模板旁白 / 模板评语"]
    D4["PolicyGuard + LLM 叙述"]
  end
  A1 --> B1
  B1 -->|"拒绝"| B1N
  B1 -->|"通过"| B2 --> B3 --> C1 --> C2
  C2 -->|"否：启动失败 / 超时"| C3F --> C8
  C2 -->|"是"| C4 --> C5
  C4 --> B4 --> A2 --> A3
  A3 --> D1 --> D2
  D2 -->|"否"| D3 --> B4
  D2 -->|"是"| D4 --> B4
  B4 --> A3
  A3 --> B5 --> C5
  B5 -->|"心跳超时 / 超过宽限"| B9S --> C3D
  A4 --> B6 --> C3D
  C5 -->|"TTL 到期 / 管理员回收"| B9S
  C3D --> C6 --> C6Q
  C6Q -->|"completing"| B7 --> B8 --> T1 --> T2
  C6Q -->|"aborted"| B9A
  C6Q -->|"failed"| C8
  R1["平台启动 / 定时 60s"] --> C7 --> C9 --> C3F
  C7 -->|"DB 活跃但容器缺失"| C8
  C8 -->|"重试或换场景"| A1
  C8 -->|"放弃"| X1["结束，保留会话与证据"]
```

### 2.2 Sandbox Manager 生命周期状态机

```mermaid
stateDiagram-v2
  [*] --> provisioning: 创建 sandbox 记录并入队
  provisioning --> ready: 容器启动且健康检查通过
  provisioning --> failed: 启动失败或 120s 超时
  provisioning --> stopping: 取消或配额回收
  ready --> running: 学生建立终端或 HTTP 会话
  ready --> stopping: 空闲超时或 TTL 到期
  running --> running: 心跳续租
  running --> stopping: 学生结束 / 心跳失败 / TTL 到期 / 管理员回收
  stopping --> destroyed: stop 10s + remove force 成功
  stopping --> stopping: 清理失败，退避重试最多 3 次
  stopping --> orphaned: 重试耗尽
  failed --> destroyed: 清理残留容器
  orphaned --> destroyed: 对账任务后续清理
  destroyed --> [*]
```

### 2.3 对话伴学（提示阶梯、冷却、PolicyGuard、LLM 降级）

```mermaid
flowchart TD
  A["学生发送消息或请求提示"] --> B["PolicyGuard.pre<br/>索要答案 / 越界用途扫描"]
  B -->|"拦截"| B1["拒答<br/>写 policy_events<br/>不调用 LLM"]
  B -->|"通过"| C{"请求类型"}
  C -->|"普通对话"| D["ContextBuilder 裁剪<br/>public + 已解锁提示 + 画像摘要"]
  C -->|"请求提示"| E{"冷却时间内?"}
  E -->|"是"| E1["429 HINT_COOLDOWN<br/>返回剩余秒数"]
  E -->|"否"| F{"存在下一级提示?"}
  F -->|"否"| F1["409 HINT_EXHAUSTED"]
  F -->|"是"| G["hint_level + 1<br/>读取该级预设提示原文"]
  D --> H{"LLM 可用?"}
  G --> H
  H -->|"否"| H1["降级：预设提示原文 / 引导问句"]
  H -->|"是"| H2["LLM 改写措辞<br/>不得增加信息量"]
  H1 --> I["PolicyGuard.post<br/>过滤 hidden / flag 样式打码"]
  H2 --> I
  I --> J["写 messages + 事件<br/>SSE 推送"]
  B1 --> J
  E1 --> J
  F1 --> J
```

### 2.4 攻防推演（轨迹对齐与可见性过滤）

```mermaid
flowchart TD
  A["学生提交动作 action_id"] --> B{"会话 active 且动作属于当前阵营?"}
  B -->|"否"| B1["422 INVALID_ACTION"]
  B -->|"是"| C["获取会话锁<br/>加载 sim_run.state_json"]
  C --> D{"规则引擎校验 requires"}
  D -->|"不满足"| D1["返回前置条件不满足<br/>不消耗步数"]
  D -->|"满足"| E["应用 effects<br/>seed 派生随机判定"]
  E --> F["写 sim_steps<br/>更新 sim_run 状态"]
  F --> G["NPC 按 npc_script 行动"]
  G --> H["判定胜负 / 超时"]
  H --> I["轨迹对齐 reference_paths<br/>达成 / 偏离 / 绕路量化"]
  I --> J{"可见性过滤"}
  J -->|"学生"| J1["仅 public + 已发生事实"]
  J -->|"教师"| J2["含 hidden + 参考路径"]
  J1 --> K["SSE sim.stepped"]
  J2 --> K
  K --> L{"LLM 旁白可用?"}
  L -->|"是"| L1["fast tier 生成旁白"]
  L -->|"否"| L2["模板旁白"]
  L1 --> M["事件落库"]
  L2 --> M
```

### 2.5 代码辅助（白名单→静态检查→沙箱执行）

```mermaid
flowchart TD
  A["学生提交代码需求"] --> B{"purpose 在用途白名单?"}
  B -->|"否"| B1["422 POLICY_BLOCKED<br/>写 policy_events"]
  B -->|"是"| C["LLM 生成代码草稿"]
  C -->|"LLM 不可用"| C1["TASK_FAILED<br/>不降级，可重试"]
  C --> D["静态检查<br/>语法 / 导入白名单 / 体积 / 危险 API"]
  D -->|"不通过"| D1["artifact=rejected<br/>返回 findings"]
  D -->|"通过"| E{"请求执行?"}
  E -->|"否"| E1["artifact=checked"]
  E -->|"是"| F["代码执行沙箱<br/>无网络 / 限额 / 10s 超时"]
  F --> G{"执行成功?"}
  G -->|"是"| G1["artifact=executed<br/>返回 stdout / exit_code"]
  G -->|"否"| G2["artifact=exec_failed<br/>killed_reason"]
  G1 --> H["写事件 + 报告证据"]
  G2 --> H
  E1 --> H
  D1 --> H
```

### 2.6 评估、报告与画像更新

```mermaid
flowchart TD
  A["学生结束或超时终止"] --> B["session=completing"]
  B --> C["evaluator 聚合证据<br/>flag / 推演 / 代码 / 对话 / 提示"]
  C --> D{"证据是否充分?"}
  D -->|"否"| D1["标记 missing_evidence<br/>转教师复核"]
  D -->|"是"| E["确定性公式计算实战分"]
  E --> F["载入权重配置<br/>生成 weights_snapshot<br/>默认 50/20/15/15"]
  F --> G["LLM 写评语 strong"]
  G -->|"LLM 不可用"| G1["模板评语"]
  G --> H["evaluation=auto_draft"]
  G1 --> H
  H --> I["reporter 生成证据草稿"]
  I -->|"LLM 不可用"| I1["纯证据草稿"]
  I --> J["学生补充并确认<br/>report=student_confirmed"]
  I1 --> J
  J --> K["教师评定<br/>三维人工分 + 评语<br/>可复评并留痕"]
  K --> L["按权重快照计算加权总分<br/>evaluation=confirmed"]
  L --> M["报告归档<br/>report=archived"]
  M --> N["导出 Markdown / 班级 CSV"]
  L --> O["profile 消费 learning_signals"]
  O --> P["Elo 更新<br/>提示解出降权"]
  P --> Q["重算等级 / 强弱项 / 推荐"]
  Q --> R["写 profile.updated 事件"]
```

---

## 3. 模块职责与 I/O 契约

### 3.1 模块职责表

| 模块 | 职责（做什么 / 不做什么） | 触发条件 | I/O 契约 | 依赖 | 失败降级策略 |
|---|---|---|---|---|---|
| M-01 调度中心（Orchestrator/Dispatcher） | 做：任务入队、优先级、超时、重试、取消、幂等；同一 `(session, agent)` 串行；子任务编排；事件先落库再广播。不做：不直接调 LLM、不直接操作 Docker、不做业务评分。 | API 创建任务；智能体完成创建子任务；重试/定时器。 | M-01-JSON | PostgreSQL、事件总线、AgentRegistry | 重试 2 次（1s/3s）后 failed；服务重启 running→queued；同会话同智能体串行防并发。 |
| M-02 Sandbox Manager | 做：容器生命周期、label 对账、终端/HTTP 代理、TTL/心跳、配额、审计事件。不做：不评分、不生成教学内容、不解析 hidden、不向其他服务暴露 Docker socket。 | provision/destroy/renew 任务；心跳；60s 对账；平台启动。 | M-02-JSON | Docker Engine、PostgreSQL、事件总线、配置中心 | 启动失败/超时→清理+failed；删除失败→重试 3 次→orphaned+告警；容器缺失→failed+通知。 |
| M-03 学情画像（profile） | 做：消费学习信号、Elo 掌握度、等级/强弱项、推荐排序、摘要。不做：不改评估分数、不直接读 hidden。 | 会话完成/评估确认；手动刷新。 | M-03-JSON | skill_mastery、events、LLM 网关 | LLM 失败→模板摘要；掌握度仍确定性更新。 |
| M-04 对话伴学（tutor） | 做：提示阶梯/冷却/拒答、上下文裁剪、回复改写、输出打码。不做：不越级给提示、不泄露 hidden/参考路径/flag。 | 学生发消息；请求提示。 | M-04-JSON | 场景规格、messages、PolicyGuard、LLM 网关 | LLM 失败→预设提示原文/引导问句；拒答不调 LLM。 |
| M-05 攻防推演（simulation） | 做：轨迹对齐、达成/偏离/绕路量化、旁白、反事实。不做：不自由生成攻击方案、不越权展示 hidden。 | 学生提交动作；旁白/反事实请求。 | M-05-JSON | 场景规格、sim_runs、推演板 | LLM 失败→模板旁白；量化结果不变。 |
| M-06 程序编写（coder） | 做：用途白名单、代码草稿、静态检查、沙箱执行。不做：不执行非白名单代码、不在平台进程执行、不访问外网。 | 学生提交代码需求；执行请求。 | M-06-JSON | CodeChecker、Sandbox Manager、LLM 网关 | LLM 失败→TASK_FAILED（不降级）；检查失败→rejected；执行失败→exec_failed。 |
| M-07 实验评估（evaluator） | 做：证据聚合、确定性计分、权重快照、评语。不做：不让 LLM 决定分数、不编造缺失证据。 | 会话 completing；教师复评。 | M-07-JSON | events、weight_configs、LLM 网关 | LLM 失败→模板评语；证据缺失→转教师复核。 |
| M-08 报告助手（reporter） | 做：证据草稿、时间线、Markdown、版本。不做：不代替学生确认、不代替教师评定、MVP 不导出 PDF。 | 评估完成；学生补充；教师退回。 | M-08-JSON | events、evaluations、LLM 网关 | LLM 失败→纯证据草稿。 |

### 3.2 I/O 契约（JSON）

> 字段值中的“类型, 必填/可选, 枚举”为契约声明；实现时用 Pydantic v2 校验。数组示例仅示结构。

**M-01 调度中心**

```json
{
  "input": {
    "task_id": "string, 必填, tsk_{ULID}",
    "task_kind": "string, 必填, 枚举: sandbox_provision|sandbox_destroy|agent_run|report_draft|profile_refresh",
    "priority": "integer, 必填, 0-9, 0 最高",
    "requester_id": "string, 必填, usr_{ULID}",
    "session_id": "string|null, 条件必填, ses_{ULID}",
    "agent_kind": "string|null, 条件必填, 枚举: profile|tutor|simulation|coder|evaluator|reporter|sandbox",
    "idempotency_key": "string, 必填, 同一 requester 内唯一",
    "timeout_seconds": "integer, 可选, 默认按任务类型 30-120",
    "payload": "object, 必填, 结构由 task_kind 决定"
  },
  "output": {
    "task_id": "string, tsk_{ULID}",
    "status": "string, 枚举: queued|running|succeeded|failed|cancelled",
    "attempts": "integer, 0-3",
    "result": "object|null",
    "error_code": "string|null, 错误码: LLM_UNAVAILABLE|SANDBOX_START_TIMEOUT|SANDBOX_START_FAILED|QUOTA_EXCEEDED|AGENT_TIMEOUT|POLICY_BLOCKED|INTERNAL_ERROR",
    "started_at": "string, ISO-8601 UTC",
    "finished_at": "string|null, ISO-8601 UTC"
  }
}
```

**M-02 Sandbox Manager**

```json
{
  "input": {
    "operation": "string, 必填, 枚举: provision|renew|destroy|reconcile",
    "sandbox_id": "string, 条件必填, sbn_{ULID}",
    "session_id": "string, provision 必填, ses_{ULID}",
    "student_id": "string, provision 必填, usr_{ULID}",
    "scenario_id": "string, provision 必填, scn_{ULID}",
    "scenario_version": "integer, provision 必填",
    "image_ref": "string, provision 必填, 镜像 digest",
    "sandbox_kind": "string, 可选, 枚举: range|code_exec, 默认 range",
    "resource_limits": "object, 可选, {cpu_cores:number=1.0, memory_mb:int=512, pids_limit:int=256}",
    "lease_ttl_seconds": "integer, 可选, 默认 3600, 上限 14400",
    "randomization_seed": "string, provision 必填",
    "env_injection": "object, 可选, 仅注入容器；flag 明文禁止落库/进事件"
  },
  "output": {
    "sandbox_id": "string, sbn_{ULID}",
    "state": "string, 枚举: provisioning|ready|running|stopping|destroyed|failed|orphaned",
    "container_id": "string|null",
    "endpoint": "object|null, {scheme:ws|http, host:string, port:int, path:string}",
    "lease_expires_at": "string|null, ISO-8601 UTC",
    "error_code": "string|null, 错误码: SANDBOX_START_FAILED|SANDBOX_START_TIMEOUT|SANDBOX_NOT_FOUND|SANDBOX_REMOVE_FAILED|QUOTA_EXCEEDED",
    "events_emitted": "array<string>, 事件类型列表"
  }
}
```

**M-03 学情画像**

```json
{
  "input": {
    "student_id": "string, 必填, usr_{ULID}",
    "session_id": "string|null, 条件必填, ses_{ULID}",
    "trigger": "string, 必填, 枚举: session_completed|evaluation_confirmed|manual_refresh",
    "signals": [
      {
        "signal_id": "string, lsg_{ULID}",
        "kind": "string, 枚举: question_topic|hint_used|sim_outcome|code_check|flag_capture",
        "payload": "object"
      }
    ],
    "current_mastery": [
      {
        "skill_id": "string, skl_{ULID}",
        "elo": "number, 默认 1500.0"
      }
    ],
    "evaluation_summary": "object|null, {practical:number, weighted_total:number|null}",
    "locale": "string, 可选, 默认 zh-CN"
  },
  "output": {
    "profile_digest": {
      "level": "string, 枚举: novice|beginner|intermediate|advanced|expert",
      "strong_skills": "array<string>, skl_{ULID}",
      "weak_skills": "array<string>, skl_{ULID}"
    },
    "mastery_updates": [
      {
        "skill_id": "string, skl_{ULID}",
        "elo_before": "number",
        "elo_after": "number",
        "delta": "number",
        "hint_assisted": "boolean"
      }
    ],
    "recommendations": [
      {
        "scenario_id": "string, scn_{ULID}",
        "reason_code": "string, 枚举: stretch_zone|weak_skill|review",
        "score": "number, 0-1"
      }
    ],
    "summary_text": "string",
    "degraded": "boolean",
    "updated_at": "string, ISO-8601 UTC"
  }
}
```

**M-04 对话伴学**

```json
{
  "input": {
    "session_id": "string, 必填, ses_{ULID}",
    "student_id": "string, 必填, usr_{ULID}",
    "operation": "string, 必填, 枚举: chat|hint",
    "message_text": "string, chat 必填, 1-2000 字符",
    "hint_request": {
      "requested_level": "integer, hint 必填, 1-3",
      "client_seq": "integer, 必填, 幂等去重"
    },
    "context": {
      "public_spec": "object, 必填, 仅 public 分区",
      "unlocked_hint_level": "integer, 必填, 0-3",
      "profile_digest": "object, 可选",
      "recent_messages": "array, 可选, 最近 12 条"
    }
  },
  "output": {
    "reply_text": "string",
    "reply_kind": "string, 枚举: answer|guiding_question|hint|refusal|degraded_template",
    "hint_level_granted": "integer|null, 0-3",
    "cooldown_seconds": "integer, 默认 90",
    "policy_event_id": "string|null, plc_{ULID}",
    "llm_used": "boolean",
    "degraded": "boolean"
  }
}
```

**M-05 攻防推演**

```json
{
  "input": {
    "session_id": "string, 必填, ses_{ULID}",
    "sim_run_id": "string, 必填, sim_{ULID}",
    "operation": "string, 必填, 枚举: align|narrate|counterfactual",
    "action_id": "string|null, align 必填, 场景动作目录 ID",
    "student_trajectory": [
      {"step_no": "integer", "action_id": "string", "occurred_at": "string, ISO-8601 UTC"}
    ],
    "expert_path": [
      {"step_no": "integer", "action_id": "string", "attck_tag": "string|null", "requires": "array<string>"}
    ],
    "visibility": "string, 必填, 枚举: student|teacher|internal",
    "counterfactual_action_id": "string|null, counterfactual 可选"
  },
  "output": {
    "alignment": {
      "matched_steps": "integer",
      "deviated_steps": "integer",
      "detour_steps": "integer",
      "coverage_ratio": "number, 0-1",
      "verdict": "string, 枚举: on_path|partial|off_path"
    },
    "counterfactual": "object|null, {if_action_id:string, outcome:success|detected|blocked, score_delta:number}",
    "narration_text": "string",
    "visible_to_student": "boolean",
    "degraded": "boolean"
  }
}
```

**M-06 程序编写**

```json
{
  "input": {
    "session_id": "string, 必填, ses_{ULID}",
    "student_id": "string, 必填, usr_{ULID}",
    "purpose": "string, 必填, 枚举: log_parse|detection_rule|hardening_config|sim_helper|analysis_script",
    "instruction": "string, 必填, 1-4000 字符",
    "language": "string, 必填, 枚举: python|bash|yaml",
    "parent_artifact_id": "string|null, art_{ULID}",
    "context": "object, {public_spec:object, sim_summary:object|null}",
    "execution": {
      "requested": "boolean, 默认 false",
      "stdin": "string|null, 最大 64KB",
      "timeout_seconds": "integer, 默认 10, 上限 30"
    }
  },
  "output": {
    "artifact_id": "string, art_{ULID}",
    "artifact_status": "string, 枚举: draft|checked|rejected|executed|exec_failed",
    "code_text": "string",
    "static_check": {
      "passed": "boolean",
      "findings": [
        {"rule_id": "string", "severity": "string, 枚举: low|medium|high", "line": "integer"}
      ]
    },
    "execution_result": {
      "exit_code": "integer|null",
      "stdout": "string",
      "stderr": "string",
      "duration_ms": "integer",
      "killed_reason": "string|null, 枚举: timeout|memory_limit|output_limit|policy"
    },
    "error_code": "string|null, 错误码: TASK_FAILED|POLICY_BLOCKED|STATIC_CHECK_FAILED|EXEC_TIMEOUT",
    "degraded": "boolean, coder 恒为 false"
  }
}
```

**M-07 实验评估**

```json
{
  "input": {
    "session_id": "string, 必填, ses_{ULID}",
    "scenario_id": "string, 必填, scn_{ULID}",
    "student_id": "string, 必填, usr_{ULID}",
    "operator": "string, 必填, 枚举: auto|teacher_review",
    "evidence": {
      "flag_captures": [{"flag_id": "string", "captured_at": "string, ISO-8601 UTC"}],
      "sim_alignment": "object",
      "hint_usage": {"levels_used": "array<integer>", "count": "integer"},
      "code_artifacts": "array<string>, art_{ULID}",
      "event_ids": "array<string>, evt_{ULID}"
    },
    "rubric": {
      "weights": {"practical": 0.5, "innovation": 0.2, "teamwork": 0.15, "literacy": 0.15},
      "practical_breakdown": "object, 确定性公式输入"
    },
    "manual_scores": "object|null, {innovation:0-100, teamwork:0-100, literacy:0-100}"
  },
  "output": {
    "evaluation_id": "string, evl_{ULID}",
    "scores": {"practical": "number", "innovation": "number|null", "teamwork": "number|null", "literacy": "number|null"},
    "weighted_total": "number|null, 三维齐全后计算",
    "weights_snapshot": {"practical": 0.5, "innovation": 0.2, "teamwork": 0.15, "literacy": 0.15},
    "comment_text": "string",
    "evidence_refs": "array<string>, evt_{ULID}",
    "status": "string, 枚举: auto_draft|teacher_reviewed|confirmed|archived",
    "degraded": "boolean"
  }
}
```

**M-08 报告助手**

```json
{
  "input": {
    "session_id": "string, 必填, ses_{ULID}",
    "student_id": "string, 必填, usr_{ULID}",
    "evaluation_id": "string, 必填, evl_{ULID}",
    "report_version": "integer, 必填, 从 1 递增",
    "evidence": {
      "timeline": "array",
      "sim_steps": "array",
      "code_artifacts": "array",
      "flag_timeline": "array"
    },
    "student_notes": "string, 可选, 最大 10000 字符"
  },
  "output": {
    "report_id": "string, rpt_{ULID}",
    "report_status": "string, 枚举: draft|student_confirmed|teacher_reviewed|archived",
    "markdown_text": "string",
    "sections": [{"heading": "string", "source_refs": "array<string>, evt_{ULID}"}],
    "missing_evidence": "array<string>",
    "degraded": "boolean"
  }
}
```

---

## 4. 数据库 ER 图描述与建表规范

### 4.1 类型与建表约定

- 推荐 PostgreSQL 16；project-brief 数据库选型标注【待定】，本部分按生产定位推荐 PostgreSQL，最终选型见 Q-01 拍板。
- ID 用 TEXT 主键，应用层生成 `{前缀}_{ULID}`；不使用数据库自增业务主键。
- 时间用 TIMESTAMPTZ，UTC 存储，展示层本地化。
- 枚举用 TEXT + 应用层校验；不用原生 ENUM，便于版本演进。
- 结构化数据用 JSONB：场景规格、黑板、事件 payload、证据引用、权重快照。
- 分数 NUMERIC(5,2)；权重 NUMERIC(5,4)；Elo NUMERIC(7,2)。
- 外键默认 RESTRICT；会话与报告不做物理删除，用状态归档。
- 所有外键列建索引；高频查询按各表“索引建议”补充。

### 4.2 ER 图

```mermaid
erDiagram
  USERS ||--o{ CLASSES : "教师创建"
  USERS ||--o{ CLASS_MEMBERS : "学生加入"
  CLASSES ||--o{ CLASS_MEMBERS : "包含"
  CLASSES ||--o{ ASSIGNMENTS : "布置"
  SCENARIOS ||--o{ ASSIGNMENTS : "被布置"
  USERS ||--o{ SESSIONS : "发起"
  SCENARIOS ||--o{ SESSIONS : "实例化"
  CLASSES ||--o{ SESSIONS : "归属"
  ASSIGNMENTS ||--o{ SESSIONS : "产生"
  SESSIONS ||--o| SANDBOX_SESSIONS : "至多一个"
  SESSIONS ||--|| SESSION_CONTEXTS : "黑板"
  SESSIONS ||--o{ EVENTS : "产生"
  SESSIONS ||--o{ AGENT_TASKS : "调度"
  SESSIONS ||--o{ MESSAGES : "对话"
  SESSIONS ||--o{ SIM_RUNS : "推演"
  SIM_RUNS ||--o{ SIM_STEPS : "步骤"
  SESSIONS ||--o{ CODE_ARTIFACTS : "代码"
  SESSIONS ||--o| EVALUATIONS : "评估"
  USERS ||--o{ EVALUATIONS : "教师评定"
  EVALUATIONS ||--o| REPORTS : "汇总"
  SESSIONS ||--o| REPORTS : "报告"
  USERS ||--o{ REPORTS : "提交"
  USERS ||--o{ SKILL_MASTERY : "掌握度"
  SKILLS ||--o{ SKILL_MASTERY : "被测量"
  USERS ||--o{ LEARNING_SIGNALS : "信号"
  SESSIONS ||--o{ LEARNING_SIGNALS : "来源"
  USERS ||--o{ POLICY_EVENTS : "触发"
  SESSIONS ||--o{ POLICY_EVENTS : "归属"
  AGENT_TASKS ||--o{ LLM_CALLS : "调用"
  WEIGHT_CONFIGS ||--o{ EVALUATIONS : "快照来源"
  CLASSES ||--o{ WEIGHT_CONFIGS : "班级覆盖"
```

### 4.3 核心表字段

**users**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | 主键 | usr_{ULID} |
| username | VARCHAR(64) | 非空，唯一 | 登录名 |
| password_hash | TEXT | local 账号非空；oidc 可空 | Argon2id/bcrypt 哈希 |
| role | TEXT | 非空，student/teacher/admin | 角色 |
| display_name | VARCHAR(64) | 非空 | 显示名 |
| email | VARCHAR(128) | 可空 | 联系方式 |
| status | TEXT | 非空，active/disabled，默认 active | 账号状态 |
| auth_provider | TEXT | 非空，local/oidc，默认 local | 认证源 |
| oidc_subject | TEXT | 可空，非空时唯一 | SSO 预留 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |
| last_login_at | TIMESTAMPTZ | 可空 | 最近登录 |

索引建议：唯一(username)；唯一(oidc_subject) 部分索引；普通(role, status)。

**classes**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| class_id | TEXT | 主键 | cls_{ULID} |
| name | VARCHAR(128) | 非空 | 班级名 |
| teacher_id | TEXT | 非空，外键 users.user_id | 任课教师 |
| term | VARCHAR(32) | 可空 | 学期 |
| status | TEXT | 非空，active/archived，默认 active | 状态 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |
| updated_at | TIMESTAMPTZ | 可空 | 更新时间 |

索引建议：(teacher_id)；(status)。

**class_members**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| class_id | TEXT | 联合主键，外键 classes.class_id | 班级 |
| student_id | TEXT | 联合主键，外键 users.user_id | 学生 |
| status | TEXT | 非空，active/removed，默认 active | 成员状态 |
| joined_at | TIMESTAMPTZ | 非空，默认 now() | 加入时间 |
| removed_at | TIMESTAMPTZ | 可空 | 移除时间 |

索引建议：联合主键(class_id, student_id)；(student_id, status)。

**scenarios**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| scenario_id | TEXT | 主键 | scn_{ULID} |
| code | VARCHAR(32) | 非空，唯一 | web_attack / log_analysis |
| name | VARCHAR(128) | 非空 | 场景名 |
| kind | TEXT | 非空，web_attack/log_analysis | 场景类型 |
| version | INTEGER | 非空，默认 1 | 场景版本 |
| spec_json | JSONB | 非空 | 五分区规格：public/hidden/hints/npc_script/reference_paths |
| image_ref | TEXT | 可空，日志场景为空 | 镜像 digest |
| status | TEXT | 非空，draft/published/retired | 上下架 |
| target_skills | JSONB | 可空 | 目标技能点列表 |
| created_by | TEXT | 外键 users.user_id | 创建人 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |
| updated_at | TIMESTAMPTZ | 可空 | 更新时间 |

索引建议：唯一(code, version)；(kind, status)；GIN(spec_json) 可选。

**assignments**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| assignment_id | TEXT | 主键 | asg_{ULID} |
| class_id | TEXT | 非空，外键 classes.class_id | 目标班级 |
| scenario_id | TEXT | 非空，外键 scenarios.scenario_id | 场景 |
| assigned_by | TEXT | 非空，外键 users.user_id | 布置教师 |
| title | VARCHAR(128) | 可空 | 作业标题 |
| start_at | TIMESTAMPTZ | 可空 | 开始时间 |
| due_at | TIMESTAMPTZ | 可空 | 截止时间 |
| max_attempts | INTEGER | 非空，默认 3，1-10 | 最大尝试次数 |
| weight_config_id | TEXT | 可空，外键 weight_configs.weight_config_id | 班级/作业权重覆盖 |
| status | TEXT | 非空，draft/active/closed | 状态 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：(class_id, status)；(scenario_id)；(due_at)。

**sessions**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| session_id | TEXT | 主键 | ses_{ULID} |
| student_id | TEXT | 非空，外键 users.user_id | 学生 |
| class_id | TEXT | 非空，外键 classes.class_id | 班级 |
| assignment_id | TEXT | 可空，外键 assignments.assignment_id | 来源作业 |
| scenario_id | TEXT | 非空，外键 scenarios.scenario_id | 场景 |
| scenario_version | INTEGER | 非空 | 实例化版本 |
| attempt_no | INTEGER | 非空，默认 1 | 第几次尝试 |
| status | TEXT | 非空，provisioning/active/completing/completed/aborted/failed | 会话状态 |
| started_at | TIMESTAMPTZ | 可空 | 开始时间 |
| ended_at | TIMESTAMPTZ | 可空 | 结束时间 |
| last_heartbeat_at | TIMESTAMPTZ | 可空 | 最近心跳 |
| flag_digest | TEXT | 可空 | flag 摘要，不存明文 |
| score_summary | JSONB | 可空 | 评估摘要 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：(student_id, created_at DESC)；(status)；(assignment_id)；唯一(student_id, assignment_id, attempt_no) 部分索引（assignment_id 非空时）。

**sandbox_sessions**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| sandbox_id | TEXT | 主键 | sbn_{ULID} |
| session_id | TEXT | 非空，唯一，外键 sessions.session_id | 所属会话 |
| student_id | TEXT | 非空，外键 users.user_id | 学生 |
| scenario_id | TEXT | 非空，外键 scenarios.scenario_id | 场景 |
| container_id | TEXT | 可空，唯一 | Docker 容器 ID |
| state | TEXT | 非空，provisioning/ready/running/stopping/destroyed/failed/orphaned | 生命周期状态 |
| image_ref | TEXT | 非空 | 镜像 digest |
| network_name | TEXT | 非空 | 默认 range_internal |
| endpoint_json | JSONB | 可空 | 代理端点：scheme/host/port/path |
| lease_expires_at | TIMESTAMPTZ | 可空 | 租约到期 |
| last_heartbeat_at | TIMESTAMPTZ | 可空 | 最近心跳 |
| started_at | TIMESTAMPTZ | 可空 | 启动时间 |
| destroyed_at | TIMESTAMPTZ | 可空 | 销毁时间 |
| error_code | VARCHAR(64) | 可空 | 失败原因 |
| labels_json | JSONB | 可空 | 容器 label 快照，便于对账 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：(state)；(lease_expires_at) 部分索引（未销毁状态）；(container_id)；(student_id)。

**events**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| event_id | TEXT | 主键 | evt_{ULID} |
| seq | BIGINT | 非空，唯一，BIGSERIAL 生成 | 全局递增序号，SSE 重放 |
| event_type | VARCHAR(64) | 非空 | 如 sandbox.ready、flag.captured |
| aggregate_type | VARCHAR(32) | 非空 | session/sandbox/task/report |
| aggregate_id | TEXT | 非空 | 聚合根 ID |
| session_id | TEXT | 可空，外键 sessions.session_id | 所属会话 |
| actor_id | TEXT | 可空，外键 users.user_id | 触发者 |
| visibility | TEXT | 非空，student/teacher/admin | 可见级别 |
| payload_json | JSONB | 非空 | 事件载荷；禁止含 flag 明文 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：(session_id, seq)；(event_type, created_at)；(aggregate_type, aggregate_id)；GIN(payload_json)。

**evaluations**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| evaluation_id | TEXT | 主键 | evl_{ULID} |
| session_id | TEXT | 非空，唯一，外键 sessions.session_id | 会话 |
| student_id | TEXT | 非空，外键 users.user_id | 学生 |
| evaluator_teacher_id | TEXT | 可空，外键 users.user_id | 评定教师 |
| status | TEXT | 非空，auto_draft/teacher_reviewed/confirmed/archived | 状态 |
| practical_score | NUMERIC(5,2) | 非空，0-100 | 实战分，确定性计算 |
| innovation_score | NUMERIC(5,2) | 可空，0-100 | 创新思维，教师打分 |
| teamwork_score | NUMERIC(5,2) | 可空，0-100 | 团队协作，教师打分 |
| literacy_score | NUMERIC(5,2) | 可空，0-100 | 综合素养，教师打分 |
| weighted_total | NUMERIC(5,2) | 可空，0-100 | 加权总分，三维齐全后计算 |
| weight_config_id | TEXT | 非空，外键 weight_configs.weight_config_id | 权重来源 |
| weights_snapshot | JSONB | 非空 | 评估时权重快照 |
| comment_text | TEXT | 可空 | 评语 |
| evidence_refs | JSONB | 可空 | 证据事件/步骤引用 |
| version | INTEGER | 非空，默认 1 | 复评版本 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |
| confirmed_at | TIMESTAMPTZ | 可空 | 教师确认时间 |

索引建议：(student_id, created_at DESC)；(status)；(evaluator_teacher_id)。

**weight_configs**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| weight_config_id | TEXT | 主键 | wgt_{ULID} |
| scope | TEXT | 非空，global/class/session | 配置范围 |
| class_id | TEXT | 可空，外键 classes.class_id | scope=class 时必填 |
| practical_weight | NUMERIC(5,4) | 非空，默认 0.5000，0-1 | 实战权重 |
| innovation_weight | NUMERIC(5,4) | 非空，默认 0.2000，0-1 | 创新权重 |
| teamwork_weight | NUMERIC(5,4) | 非空，默认 0.1500，0-1 | 协作权重 |
| literacy_weight | NUMERIC(5,4) | 非空，默认 0.1500，0-1 | 素养权重 |
| version | INTEGER | 非空，默认 1 | 版本 |
| is_active | BOOLEAN | 非空，默认 true | 是否生效 |
| effective_from | TIMESTAMPTZ | 可空 | 生效时间 |
| created_by | TEXT | 外键 users.user_id | 创建人 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：(scope, class_id, is_active)；唯一 global 生效版本（部分索引）；唯一(class_id, version)（scope=class 部分索引）。

**reports**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| report_id | TEXT | 主键 | rpt_{ULID} |
| session_id | TEXT | 非空，外键 sessions.session_id | 会话 |
| evaluation_id | TEXT | 非空，外键 evaluations.evaluation_id | 评估 |
| student_id | TEXT | 非空，外键 users.user_id | 学生 |
| version | INTEGER | 非空，默认 1 | 报告版本 |
| status | TEXT | 非空，draft/student_confirmed/teacher_reviewed/archived | 状态 |
| markdown_text | TEXT | 可空 | Markdown 正文 |
| sections_json | JSONB | 可空 | 章节与证据引用 |
| student_notes | TEXT | 可空 | 学生补充 |
| teacher_comment | TEXT | 可空 | 教师批注 |
| archived_at | TIMESTAMPTZ | 可空 | 归档时间 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |

索引建议：唯一(session_id, version)；(student_id, status)；(status)。

**agent_tasks**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| task_id | TEXT | 主键 | tsk_{ULID} |
| session_id | TEXT | 可空，外键 sessions.session_id | 所属会话 |
| requester_id | TEXT | 非空，外键 users.user_id | 请求方 |
| agent_kind | TEXT | 非空，profile/tutor/simulation/coder/evaluator/reporter/sandbox | 执行者 |
| task_kind | VARCHAR(32) | 非空 | 任务类型 |
| status | TEXT | 非空，queued/running/succeeded/failed/cancelled | 任务状态 |
| priority | SMALLINT | 非空，默认 5，0-9 | 优先级，小者优先 |
| attempts | INTEGER | 非空，默认 0 | 已尝试次数 |
| max_attempts | INTEGER | 非空，默认 2 | 最大重试 |
| idempotency_key | VARCHAR(128) | 非空 | 幂等键 |
| input_json | JSONB | 非空 | 任务输入 |
| output_json | JSONB | 可空 | 任务输出 |
| error_code | VARCHAR(64) | 可空 | 错误码 |
| timeout_seconds | INTEGER | 非空 | 超时 |
| created_at | TIMESTAMPTZ | 非空，默认 now() | 创建时间 |
| started_at | TIMESTAMPTZ | 可空 | 开始时间 |
| finished_at | TIMESTAMPTZ | 可空 | 结束时间 |

索引建议：唯一(requester_id, idempotency_key)；(status, priority, created_at)；(session_id, agent_kind)。

**skill_mastery**（即 mastery）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| mastery_id | TEXT | 主键 | mst_{ULID} |
| student_id | TEXT | 非空，外键 users.user_id | 学生 |
| skill_id | TEXT | 非空，外键 skills.skill_id | 技能 |
| elo | NUMERIC(7,2) | 非空，默认 1500.00 | Elo 掌握度 |
| level | TEXT | 非空，novice/beginner/intermediate/advanced/expert | 等级 |
| attempts | INTEGER | 非空，默认 0 | 尝试次数 |
| successes | INTEGER | 非空，默认 0 | 成功次数 |
| hint_assisted_count | INTEGER | 非空，默认 0 | 提示辅助次数 |
| updated_at | TIMESTAMPTZ | 非空，默认 now() | 更新时间 |

索引建议：唯一(student_id, skill_id)；(skill_id)；(student_id, elo)。

### 4.4 支撑表（紧凑字段）

**skills**：skill_id TEXT 主键（skl_）；code VARCHAR(64) 非空唯一；name VARCHAR(64) 非空；category VARCHAR(32)；description TEXT；created_at TIMESTAMPTZ。索引：唯一(code)；(category)。

**session_contexts**（黑板）：session_id TEXT 主键，外键 sessions；version INTEGER 非空（乐观锁）；data_json JSONB 非空，按键写权限校验；updated_at TIMESTAMPTZ。索引：主键；version 用于条件更新。

**messages**：message_id TEXT 主键（msg_）；session_id 非空，外键 sessions；role TEXT，student/tutor/system；kind TEXT，normal/hint/refusal/degraded；content TEXT 非空；hint_level INTEGER 可空；policy_event_id TEXT 可空，外键 policy_events；created_at TIMESTAMPTZ。索引：(session_id, created_at)。

**sim_runs**：sim_run_id TEXT 主键（sim_）；session_id 非空，外键 sessions；scenario_id 非空；seed TEXT 非空；state_json JSONB 非空；status TEXT，running/won/lost/timeout；started_at/ended_at TIMESTAMPTZ。索引：(session_id)。

**sim_steps**：step_id TEXT 主键（stp_）；sim_run_id 非空，外键 sim_runs；step_no INTEGER 非空；actor TEXT，student/npc；action_id TEXT 非空；result_json JSONB；score_delta NUMERIC(6,2)；created_at TIMESTAMPTZ。索引：唯一(sim_run_id, step_no)。

**code_artifacts**：artifact_id TEXT 主键（art_）；session_id 非空，外键 sessions；student_id 非空；purpose TEXT；language TEXT；status TEXT，draft/checked/rejected/executed/exec_failed；code_text TEXT；check_json JSONB；exec_json JSONB；parent_artifact_id TEXT 可空；created_at TIMESTAMPTZ。索引：(session_id)；(student_id)。

**learning_signals**：signal_id TEXT 主键（lsg_）；student_id 非空；session_id 可空；kind TEXT，question_topic/hint_used/sim_outcome/code_check/flag_capture；payload_json JSONB；processed BOOLEAN 默认 false；created_at TIMESTAMPTZ。索引：(student_id, processed)；(session_id)。

**policy_events**：policy_event_id TEXT 主键（plc_）；session_id 可空；student_id 非空；stage TEXT，pre/post；rule_id TEXT；decision TEXT，block/mask/allow；input_digest TEXT（不存原文）；detail_json JSONB；created_at TIMESTAMPTZ。索引：(session_id)；(student_id, created_at)。

**llm_calls**：call_id TEXT 主键（llm_）；task_id 非空，外键 agent_tasks；tier TEXT，fast/standard/strong；model TEXT；tokens_in/tokens_out INTEGER；latency_ms INTEGER；success BOOLEAN；error_code VARCHAR(64)；created_at TIMESTAMPTZ。索引：(task_id)；(model, created_at)。

### 4.5 四维权重配置在表结构中的表达

- 单一配置表 `weight_configs`；默认全局行：`scope=global`、`class_id=NULL`、`practical_weight=0.5000`、`innovation_weight=0.2000`、`teamwork_weight=0.1500`、`literacy_weight=0.1500`、`version=1`、`is_active=true`。默认值即 50/20/15/15。
- `scope` 支持三级：`global`（管理员默认）、`class`（教师按班覆盖）、`session`（单次特殊，预留）。解析顺序：session > class > global，取 active 且 effective_from 最新者。
- 评估创建时固化：`evaluations.weight_config_id` 记录来源，`evaluations.weights_snapshot` 存完整四权重 JSON。之后修改配置不影响历史成绩，保证可复现与可申诉。
- 约束：四权重均在 0–1；四者之和必须等于 1.0000；`scope=class` 时 class_id 必填；`scope=global` 时 class_id 为空；同一 scope 同一 class 仅一个 active 版本。
- 分数：实战分由确定性公式计算；三维人工分由教师打 0–100。三维未评时 `weighted_total` 为空，`auto_draft` 不展示为最终成绩；教师确认后按快照计算并固化。
- 配置权限与是否允许教师覆盖见 Q-02；表结构已预留，不需改表。

---

## 5. 沙箱与安全边界设计

### 5.1 组件与网络拓扑

| 网络 | internal | 成员 | 说明 |
|---|---|---|---|
| platform | 否 | API/Web、PostgreSQL、LLM 网关、Sandbox Manager（控制面） | 平台服务互通；仅 API 对外 |
| range_ctl | 否 | Sandbox Manager、终端代理、HTTP 代理 | 控制面；不挂靶场容器 |
| range_internal | 是 | 靶场容器、代码执行容器、代理的第二个接口 | 无默认网关，禁出网 |

- 靶场容器只接入 `range_internal`；代理同时接入 `range_ctl` 与 `range_internal`，学生流量经代理转发，不直接暴露宿主机端口。
- Docker 网络以 `internal=true` 创建；不发布端口、不使用 host 网络、不配置 `extra_hosts`。

### 5.2 Sandbox Manager 与 Docker 的交互

- 唯一持有 Docker socket 的组件是 Sandbox Manager；API、Web、智能体容器一律不挂载 `/var/run/docker.sock`。
- 使用 docker-py：`containers.create` / `start` / `stop(timeout=10)` / `remove(force=True, v=True)`；`containers.list(filters={"label": "cyberlab.managed=true"})` 做对账；`containers.get(id).exec_run` 做终端。
- 容器规格：唯一名称 `cyberlab-sbn-{ulid}`；`restart_policy=no`；`auto_remove=false`（由 Manager 控制清理与审计）；非 root 用户；`cap_drop=ALL`；`security_opt=no-new-privileges`；只读根文件系统 + `/tmp` tmpfs；CPU/内存/pids 限额；日志驱动限制大小与文件数；不挂载宿主机目录（场景只读数据以镜像内置或只读卷提供）。
- 镜像按 digest 固定；生产不在运行时从公网拉取；发布前做镜像扫描（建议）。
- label 设计（用于对账与审计）：

| label 键 | 值 | 用途 |
|---|---|---|
| cyberlab.managed | true | 识别平台托管容器 |
| cyberlab.sandbox_id | sbn_{ULID} | 关联 sandbox_sessions |
| cyberlab.session_id | ses_{ULID} | 关联会话 |
| cyberlab.student_id | usr_{ULID} | 归属校验 |
| cyberlab.scenario_id | scn_{ULID} | 场景追溯 |
| cyberlab.kind | range / code_exec | 区分靶场与代码执行 |
| cyberlab.created_at | ISO-8601 | 对账与排障 |
| cyberlab.lease_expires_at | ISO-8601 | 超租约识别 |

### 5.3 终端与 HTTP 接入

- 终端：API 签发 60s 短期票据（scope=sandbox:terminal，绑定 sandbox_id 与 student_id）；前端连 `/ws/sandboxes/{sandbox_id}/terminal`；代理校验会话归属与状态 `ready/running` 后，通过 docker-py exec 建立 TTY；同一沙箱最多 1 个终端；空闲 15 分钟断开；输入速率与单条命令长度限制；记录 terminal.open/terminal.close 事件，不持久化完整击键。
- HTTP：平台反向代理 `/range/{sandbox_id}/{path}`，校验票据与归属，按 `endpoint_json` 转发到容器 IP:port；过滤 hop-by-hop 头；限制响应体大小；不缓存；仅允许场景声明的端口。
- 默认不发布宿主机端口。若最终选择随机端口模式（Q-05），才启用端口池、宿主机防火墙与端口回收；MVP 推荐代理模式。

### 5.4 禁外联实现

- `range_internal` 为 Docker internal 网络：无默认网关，容器无法访问公网；DNS 仅解析网络内别名。
- 靶场容器不发布端口、不使用 host 网络、不配置外部 DNS、不注入代理环境变量。
- 宿主机防火墙对 range 子网做 egress drop，作为纵深防御；Docker 网络配置为主，防火墙为辅。
- 运行时不执行包安装；镜像构建阶段可联网，构建产物固定 digest；运行时只允许已发布镜像。
- 验收测试：在靶场容器内访问任意外部 IP/域名必须失败；`docker network inspect` 确认 `internal=true`；`docker ps` 确认无 published ports；从容器访问平台其他服务应被网络策略阻断（仅代理可达）。

### 5.5 异常清理与防僵尸

| 异常 | 检测方式 | 动作 | 结果 |
|---|---|---|---|
| 启动超时 | provisioning 看门狗，默认 120s | stop + remove force | sandbox=failed，写事件，通知学生重试 |
| 心跳失败 | API 心跳超过宽限（默认 90s） | 标记 session=aborted，销毁容器 | sandbox=stopping→destroyed，SSE 通知 |
| TTL 到期 | `lease_expires_at < now()` | 强制回收 | 同上；教师可查原因 |
| 平台重启 | 启动时按 label 全量对账 | 无 DB 记录容器删除；DB 活跃但容器缺失标 failed；存活容器收养并复检 | 不产生孤儿；running 任务重置 queued |
| 定时对账 | 每 60s 扫描 label 容器与 DB | 同重启对账；超租约回收 | 持续收敛 |
| 删除失败 | remove 异常 | 指数退避重试 3 次（1s/3s/9s） | 仍失败置 orphaned 并告警，管理员可强制清理 |
| 容器缺失 | DB 活跃但 Docker 查无此容器 | 置 failed，写事件，通知 | 学生可重建，保留会话记录 |

- 防僵尸要点：容器名唯一且不复用；label 全量标记；`auto_remove=false` 保证清理可控；DB 状态与 Docker 实际状态双向对账；孤儿容器只由 Sandbox Manager 清理；所有清理动作写事件。
- 重启后 running 任务按 brief §2.4 重置为 queued；沙箱记录不重置，交给对账处理。

### 5.6 配额与审计

- 每学生默认 1 个 range 沙箱 + 1 个 code_exec 沙箱；每宿主机最大并发可配；CPU/内存/pids/生命周期上限可配；TTL 默认 3600s，上限 14400s；端口池仅在端口映射模式启用。
- 审计事件：`sandbox.provisioning`、`sandbox.ready`、`sandbox.running`、`sandbox.renewed`、`sandbox.stopping`、`sandbox.destroyed`、`sandbox.failed`、`sandbox.orphaned`、`sandbox.reaped`；教师/管理员可按学生、会话、时间查询。

### 5.7 安全红线清单

1. 靶场容器一律禁外联：仅 `range_internal`，无默认网关、无 published ports、无 host 网络。
2. flag 明文不进 LLM 上下文、不进事件、不进日志、不进报告；数据库只存摘要；模型输出做 flag 样式打码。
3. Docker socket 只挂载给 Sandbox Manager；任何靶场容器、API、智能体容器不得挂载。
4. 靶场容器不得 privileged、不得 host 网络、不得挂载宿主机敏感目录；cap_drop ALL、no-new-privileges、非 root、只读根文件系统。
5. 默认不暴露宿主机端口；终端/HTTP 一律经平台代理与短期票据。
6. 镜像固定 digest、发布前扫描；生产运行时禁止从公网拉取未批准镜像。
7. 平台不自动对真实网络发起扫描或攻击；所有攻击行为只发生在隔离容器内。
8. 学生只能访问自己的会话/沙箱；教师只能访问本班；管理员操作必须审计。
9. LLM 调用最小化数据：不发送 PII、flag、hidden 分区、参考路径；DeepSeek 仅接收批准的数据。
10. PolicyGuard pre/post 必须启用；每次拦截写 policy_events；提示阶梯与冷却由服务端强制，不信任前端。
11. 代码执行只在无网临时沙箱，限 CPU/内存/时长/输出大小；不执行非白名单用途。
12. 密钥放 `.env` 或 Docker secrets，不进代码库；JWT 密钥强度足够；登录与 flag 提交限流。
13. LLM 输出视为不可信输入，不得直接触发工具执行或系统命令。
14. 报告导出做 Markdown/HTML 注入防护；CSV 导出防公式注入（以文本前缀处理）。

---

## 6. MVP 功能边界、偏差与待确认问题

### 6.1 第一版绝对不碰的功能（5 条）

1. 真实 SSO/OIDC 联调：只保留认证抽象接口与 `oidc_subject` 字段，不接学校认证。
2. 微服务拆分与 K8s 编排：单机 Docker Compose；Sandbox Manager 只面向"场景运行器适配层"，换 K8s 只换实现。
3. AWD/团队赛/真实竞赛对接/多租户多学校/移动端：架构预留，不实现。
4. PDF 导出、完整管理员控制台、HTML 报告：MVP 只做 Markdown + 最小管理员 API/页面；HTML/PDF 放 P2。
5. LangChain/LangGraph 全家桶、LLM 意图路由、对真实网络的扫描/攻击：一律不做；路由由 API 路径决定。

### 6.2 偏差与风险（与 project-brief 冲突或超出范围）

| 编号 | 类型 | 描述 | 处理建议 |
|---|---|---|---|
| D-01 | 冲突（文档层） | 仓库内 Demo 版架构文档仍存在，其 SQLite、5 智能体、不执行代码、抽象漏洞标签等假设与 brief 冲突。 | 明确标注"已作废"；实现只以 brief + 本文件为准；避免新成员误用。 |
| D-02 | 范围风险 | 新需求"真实漏洞环境"与 brief §6"靶场镜像由教师后续制作、第一版为本项目自研模拟业务"存在解释空间。 | 按"自研模拟业务系统 + 容器内真实漏洞 + 禁外联"理解；若用户指真实 CVE 镜像或外部靶场，属范围扩大，需另立需求。 |
| D-03 | 待拍板 | brief 数据库选型为【待定】；本文件按生产定位推荐 PostgreSQL 类型。 | 作为推荐默认，不视为已拍板；见 Q-01。 |
| D-04 | 范围收窄 | brief 报告导出为 Markdown/HTML；新需求只提 Markdown。 | MVP 先做 Markdown；HTML 放 P2，不删架构预留。 |
| D-05 | 语义待定 | "人工 20/15/15 可配置"与 brief"全部权重可配置"一致，但配置权限与作用域未定义。 | 表结构支持 global/class/session 三级；默认管理员全局 + 教师按班覆盖；见 Q-02。 |
| D-06 | 语义风险 | 第一版为单人四维，但"团队协作"维度在单人模式下语义不自然。 | 定义为"人机协作与过程规范"并由教师按量规打分；见 Q-03。 |
| D-07 | 解释风险 | "6 个独立智能体入口"可能被理解为 6 个微服务，与单机 Compose/MVP 冲突。 | 解释为 6 个独立模块/任务入口/API 路由，不是 6 个独立部署单元；见 Q-08。 |
| D-08 | 范围缺口 | brief 有管理员角色，但前端只列学生端/教师端；新需求也未提管理员界面。 | MVP 提供最小管理员 API 与页面；完整控制台放 P2；见 Q-06。 |
| D-09 | 安全风险 | brief 要求 flag 经容器环境变量注入；学生拥有容器 shell 时可直接读 env，降低挑战性。 | 优先只注入应用进程环境或 root 只读文件；平台只存摘要；若必须 env，接受演示风险并加输出打码。 |
| D-10 | 环境风险 | 开发机 Windows 11 + Docker Desktop，生产 Linux；internal 网络、iptables、端口行为可能存在差异。 | 演示前在 Linux Compose 做一次全量回归；异常兜底用例在 Linux 上验收。 |
| D-11 | 合规风险 | 学生对话/代码数据发送给 DeepSeek，涉及数据出境与隐私。 | 脱敏、去 PII、去 flag；确认 provider 不用于训练；校方自托管可零代码切换。 |
| D-12 | 验收风险 | brief 未提供验收指标；寒假前演示节点明确。 | 先用"闭环 + 3 类异常 + 2 场景 + 6 智能体"清单验收；正式指标待用户提供；见 Q-11。 |

### 6.3 待确认问题

| 编号 | 问题 | 影响 | 建议默认方案 |
|---|---|---|---|
| Q-01 | 数据库选 PostgreSQL 还是 SQLite 起步？ | 影响类型体系（JSONB/部分索引/并发）、迁移成本、运维复杂度。 | PostgreSQL 16 作为 Compose 内置服务；Repository 层抽象，保留 SQLite 单机演示可能。 |
| Q-02 | 四维权重由谁配置、作用域到哪一级？ | 影响管理员/教师权限、API、审计与历史成绩一致性。 | 管理员维护 global 默认 50/20/15/15；教师可按班覆盖；评估时快照，历史不回溯。 |
| Q-03 | 单人模式下"创新/协作/素养"的评分量规是什么？尤其团队协作。 | 影响公平性、申诉与教师操作成本。 | 三维均 0–100 教师打分；提供量规锚点；团队协作定义为"人机协作与过程规范"，不作真实团队分。 |
| Q-04 | 教师评定是否允许改分/复评/截止时间？ | 影响报告状态机、版本表与审计。 | 允许一次复评并留痕（rev）；评定截止默认为作业截止后 7 天，可配置。 |
| Q-05 | Web 场景 HTTP 访问用平台路径代理还是随机宿主机端口？ | 影响安全边界、代理复杂度、端口池与防火墙。 | 平台反向代理 + WebSocket 终端，默认不暴露宿主机端口；端口模式仅作备选。 |
| Q-06 | 管理员端做到什么程度？ | 影响前端工作量与 MVP 范围。 | 最小管理员 API + 简单页面：用户/角色、场景上下架、配额查看；完整控制台 P2。 |
| Q-07 | 报告是否只导出 Markdown？ | 影响导出模块与验收。 | MVP 只做 Markdown；HTML 放 P2；PDF 不做。 |
| Q-08 | 推演编排是否引入 LangGraph？ | 影响依赖、可测性与开发周期。 | 第一版不引入；用代码定义的工作流 + 自研 Dispatcher；复杂多步编排再评估。 |
| Q-09 | DeepSeek fast/standard/strong 如何映射？ | 影响成本、延迟与评语质量。 | 暂定 fast=flash、standard=flash、strong=pro；key 到手后压测确认。 |
| Q-10 | 靶场镜像来源与构建方式？ | 影响供应链安全、可复现与演示部署。 | 本地构建 + 固定 digest + 发布前扫描；生产运行时禁止公网拉取。 |
| Q-11 | 验收指标是什么？ | 影响"可演示"判定与测试范围。 | 暂用清单：完整闭环、3 类异常兜底、2 个场景、6 智能体、CSV/MD 导出；正式指标待用户提供。 |
| Q-12 | SSO 预留到什么程度？ | 影响认证抽象与用户表字段。 | 只做接口抽象与 `auth_provider/oidc_subject` 字段；不实现 OIDC 流程。 |
| Q-13 | 学生数据发送给 DeepSeek 的边界？ | 影响合规与校方接入。 | 默认脱敏、去 PII、去 flag/hidden；provider 关闭训练；校方 vLLM 可零代码切换。 |
| Q-14 | 作业尝试次数、截止与补做规则？ | 影响 sessions 唯一约束、配额与教师操作。 | 默认每作业最多 3 次；截止后教师可延期/补做；每次尝试独立 session。 |

---

> 本文件为阶段一需求收敛产物，供主对话写入 `D:\buddy\cyberlab-agents\docs\phase1-requirements.md`。所有未决项已在 §6.3 编号，未静默采纳任何与 `D:\buddy\cyberlab-agents\docs\project-brief.md` 冲突的新需求。
