# ⚠️ 已作废 (DEPRECATED)

> **【已作废 / SUPERSEDED】本文契约已作废，不得作为任何代码生成的依据。** 当前唯一权威基线为：`docs/project-brief.md`（v0.2）、`docs/phase1-requirements.md`（v1.0）、`docs/phase2-architecture.md`（v1.1）。本文仅保留作历史参考（ID 前缀命名沿用）。作废决议来源：`docs/project-brief.md` §2.5 与 `docs/phase1-requirements.md` D-01。

---

# 网安攻防智能体平台（Demo 版）：项目架构与 API 接口契约

版本 v0.1 · 2026-12-03 · 状态：待确认。确认后冻结；此后所有代码生成只以本文为准，任何偏离必须先修订本文并升版本号。

**目录**：0 文档约定 · 1 目标、边界与技术决策 · 2 系统架构与调度中心 · 3 数据库 Schema · 4 数据类型契约（TypeScript） · 5 REST API 契约 · 6 目录结构 · 7 确定性算法、开发约束与验收

## 0. 文档约定

- 规范用语：「必须」「禁止」「应」含义同 RFC 2119。
- 命名：JSON 字段与数据库列用 snake\_case；TS 类型用 PascalCase；枚举值用小写 snake\_case 字符串。
- ID：`{前缀}_{ULID}`，由应用层生成，数据库只存 TEXT。前缀：usr 用户、skl 技能、scn 场景、ses 会话、msg 消息、tsk 任务、sim 推演、stp 步骤、art 代码产物、evl 评估、rev 教师评语、plc 策略事件、llm 模型调用。
- 时间：UTC ISO-8601 字符串，如 `2026-12-03T08:30:00Z`。
- 单一事实来源：§4 的 TS 类型即 `contracts/types.ts`。后端 Pydantic 模型必须与其字段一一对应，并导出 `contracts/openapi.yaml`；CI 中的契约测试发现不一致即失败。
- 未在本文出现的字段、接口、枚举值，一律禁止实现。

## 1. 目标、边界与技术决策

### 1.1 目标

Demo 在一台笔记本上演示完整闭环：学生选择虚拟攻防场景 → 在工作台里与五个智能体协同（答疑、推演、代码辅助、被评估、更新画像）→ 看到状态流转与评估结果；教师可查看学生、评分并复评。重点展示：多智能体调度逻辑、状态管理、前端可视化。

### 1.2 明确不做（边界）

- 禁止连接任何真实网络，不发起真实扫描或攻击。「环境」只是内存与数据库中的规则状态机。
- 场景只使用抽象漏洞标签（如 weak\_credentials）。禁止出现真实 CVE、利用代码或可复用的攻击载荷。
- 程序编写智能体只生成并做静态检查，不执行代码；用途限定为：日志解析、检测规则、加固配置、推演辅助脚本、分析脚本。
- 不做 SSO、多租户、移动端；角色只有 student 与 teacher，使用种子用户登录。

### 1.3 技术决策

| 决策点 | 选择 | 理由 |
| --- | --- | --- |
| 多智能体框架 | 原生 asyncio + 自研 Dispatcher，不用 LangChain | Demo 要求可测、可复现、依赖少；模型调用经 LLMGateway 抽象，将来可替换 |
| 后端 | Python 3.12 · FastAPI · Pydantic v2 · aiosqlite | 类型即契约，异步一致 |
| 数据库 | SQLite（WAL，外键开启） | 零部署；单写者，靠队列与乐观版本号保证一致 |
| 前端 | React 18 · TypeScript · Vite · React Router · TanStack Query · Zustand · Tailwind · Recharts | 主流、可快速出可视化 |
| 实时通道 | SSE（单向）+ Last-Event-ID 重放 | 比 WebSocket 简单，足够推送任务与推演事件 |
| 模型 | provider=mock（默认，离线确定性）或 anthropic；tier：fast / standard / strong 分别映射 claude-haiku-5-5 / claude-sonnet-5-5 / claude-opus-5-5，均可配置 | 没有密钥也能完整演示；按角色分层控制成本 |
| 鉴权 | JWT（HS256），种子用户 | Demo 够用 |
| 核心原则 | 确定性优先：规则引擎、评分、掌握度由代码计算；LLM 只做叙述、解释、代码草稿 | 结果可复现、可申诉、可测试 |

## 2. 系统架构与调度中心

### 2.1 分层

```
 Browser (React SPA)
   ChatPanel | SimulationBoard | CodePanel | EvalCard | AgentTimeline
        | REST (JSON)                       ^ SSE (events)
        v                                   |
 +------------------------ FastAPI ----------------------------+
 | API Layer: auth - validation - rate limit - error mapping    |
 +--------------------------------------------------------------+
 | Orchestrator                                                 |
 |  Router -> WorkflowEngine -> Dispatcher (queue + workers)    |
 |  ContextBuilder - PolicyGuard - EventBus - AgentRegistry     |
 +---------+--------+------------+-------+----------------------+
 | profile | tutor  | simulation | coder | evaluator            |
 +---------+--------+------------+-------+----------------------+
 | LLMGateway (mock | anthropic)  -  Repositories (aiosqlite)   |
 +------------------------------+-------------------------------+
                                v
                        SQLite (WAL)
```

### 2.2 智能体通信原则

1. 智能体之间禁止直接 import 或调用；
2. 只允许三种数据通道：**任务的输入/输出**（`agent_tasks`）、**黑板**（`session_context`，按会话共享的版本化 JSON）、**事件**（`events`）；
3. 每个智能体对黑板的写权限由 §2.7 的表规定，调度中心在写入时强制校验；
4. 每个智能体只能读取场景规格中自己有权的分区（§2.6）。

```
 agent A --写--> agent_tasks.output / session_context / events --读--> agent B
 (A 与 B 之间没有任何直接调用)
```

### 2.3 调度中心组件

| 组件 | 职责 |
| --- | --- |
| Router | 把 API 请求映射到工作流入口。意图由 API 路径决定，Demo 不做 LLM 意图分类（保证确定性） |
| Dispatcher | 持有 `asyncio.PriorityQueue` 和 4 个 worker；按 priority（小者优先）+ created\_at 取任务；负责超时、重试、取消、幂等；同一 `(session_id, agent)` 的任务串行，不同智能体可并行 |
| WorkflowEngine | 用代码定义的有向步骤（非 LLM 规划）；每步产生子任务并传递结果 |
| ContextBuilder | 为每次智能体运行组装只读的 `AgentContext` 快照，并按 §2.6 矩阵裁剪 |
| PolicyGuard | pre 钩子：拦截索要答案、越界用途；post 钩子：过滤泄露隐藏信息的输出；拦截记录写 `policy_events` |
| EventBus | 进程内发布订阅。所有事件**先写 `events` 表再广播**；SSE 订阅它 |
| AgentRegistry | 注册 5 个智能体：名称、入口类、默认 tier、默认超时 |
| LLMGateway | 统一模型调用、流式输出、降级与用量记录（§2.8） |

### 2.4 任务生命周期

```
 queued --取出--> running --成功--> succeeded
    ^               |  \-失败且 attempts < max_attempts--> 退避 1s/3s --> queued
    |               \--失败且次数用尽------------------------> failed
    \-- cancel（仅 queued/running）-----------------------> cancelled
```

- 默认超时（秒）：tutor 30、simulation.narrate 20、coder 45、evaluator 60、profile 30。`max_attempts` 默认 2。
- 幂等：带 `Idempotency-Key` 的创建类请求，同一 `(student_id, key)` 只会产生一个任务，重复请求返回原任务。
- 取消：running 任务收到取消信号后，在下一个 await 点退出，状态置 `cancelled`。

### 2.5 四条工作流

**W1 对话答疑（student 发消息）**

1. API 校验会话为 active，写 `messages(role=student)`，创建任务 `tutor/answer`，返回 202；
2. Dispatcher 取任务，ContextBuilder 组装 `TutorContext`（公开场景信息、学生可见推演状态、已解锁提示、`profile_digest`、最近 12 条消息与滚动摘要）；
3. PolicyGuard.pre：命中「索要答案/越界」则不调用模型，直接生成 `kind=refusal` 的回复，`tutor_states.refusal_count+1`；
4. TutorAgent 调用 LLM（standard，流式）→ PolicyGuard.post 过滤 → 写 `messages(role=tutor)`；
5. 发布 `message.delta`（流式片段，不落库）与 `message.created`（落库）；写 `learning_signals(kind=question_topic)`。

**W1b 请求提示**：`POST /sessions/{id}/hints` → 创建 `tutor/hint` 任务。冷却时间内返回 429 `HINT_COOLDOWN`；已无更多提示返回 409 `HINT_EXHAUSTED`；成功则 `hint_level+1`，回复内容以场景预设的该级提示为准，LLM 只允许改写措辞。

**W2 推演一步（student 提交动作）**

1. API 校验会话 active、`action_id` 存在且属于学生所选阵营；
2. 获取会话级锁；SimulationAgent 同步执行一步（不经队列）：加载 `sim_runs.state_json` → 规则引擎校验 `requires` → 应用 `effects` → 用 `seed` 派生的伪随机数判定是否被发现 → 写日志与分数 → NPC 按 `npc_script` 走对方一步 → 判定胜负或超时；
3. 同一事务内写 `sim_steps`、更新 `sim_runs`、黑板 `student_view`，并插入一条已成功的 `agent_tasks(kind=step)` 记录（供时间线与观测统一展示）；
4. 发布 `sim.stepped`，响应直接返回 `SimStepResult`；
5. 异步创建 `simulation/narrate` 任务（tier=fast）：LLM 只读本步的结构化结果并写旁白，失败则用模板旁白；写 `learning_signals(kind=sim_outcome)`。

**W3 代码辅助（student 发起）**

1. PolicyGuard.pre：`purpose` 必须在白名单内，指令文本做越界关键词扫描；不通过则写 `policy_events`，返回 422 `POLICY_BLOCKED`；
2. 创建 `coder/generate` 任务；ContextBuilder 提供公开场景信息、推演摘要、父版本代码（如有）；
3. LLM 生成草稿（standard）→ **CodeChecker 确定性检查**（语法解析、导入白名单、体积上限，见 §7.3）；
4. 写 `code_artifacts`，状态为 `checked` 或 `rejected`（附检查报告）；发布 `code.created`；写 `learning_signals(kind=code_check)`。

**W4 结束与评估（student 点击完成）**

1. API 将会话置 `completing`，创建 `evaluator/evaluate` 任务；
2. EvaluatorAgent：读事件、推演步骤、代码产物、消息统计与 `reference_paths` → 确定性计算各维度分数 → LLM 写评语（strong）→ 写 `evaluations`；
3. 成功后创建子任务 `profile/refresh`（`parent_task_id` 指向评估任务）：ProfileAgent 处理未处理的 `learning_signals` 与本次 `session_result` → 更新 Elo 掌握度 → 重算 level / 强弱项 → LLM 写摘要（fast）；
4. 会话置 `completed` 并写 `ended_at`；发布 `evaluation.ready`、`profile.updated`、`session.status`；
5. 若评估任务重试后仍失败，会话保持 `completing`；再次调用 `POST /sessions/{id}/complete` 会重新入队（该接口幂等）。

### 2.6 场景规格分区与访问矩阵

`scenarios.spec_json` 分为五个分区。ContextBuilder 与 API 序列化层**必须**按下表裁剪，这是防止智能体或前端泄露答案的结构性保证。

| 分区 | 内容 | 学生 API | tutor | simulation | coder | evaluator | 教师 API |
| --- | --- | --- | --- | --- | --- | --- | --- |
| public | 资产名称与类型、己方动作目录、己方目标 | 可见 | 可见 | 可见 | 可见 | 可见 | 可见 |
| hidden | 资产真实漏洞标签、检测规则 | 不可见 | 不可见 | 可见 | 不可见 | 可见 | 可见 |
| hints | 1 至 3 级分级提示 | 仅已解锁级别（经 hints 接口） | 仅已解锁级别 | 不可见 | 不可见 | 不可见 | 可见 |
| npc\_script | 对手 NPC 的出招规则 | 不可见 | 不可见 | 可见 | 不可见 | 不可见 | 可见 |
| reference\_paths | 专家参考动作序列 | 不可见 | 不可见 | 不可见 | 不可见 | 可见 | 可见 |

### 2.7 各智能体契约

| 智能体 | 触发 | 读取 | 写入（表 / 黑板键） | 确定性部分 | LLM 部分 | 降级 |
| --- | --- | --- | --- | --- | --- | --- |
| profile 学情画像 | W4；`profile.refresh` | learning\_signals、skill\_mastery、evaluations | learner\_profiles、skill\_mastery、learning\_signals.processed；黑板 `profile_digest` | Elo 更新、level 阈值、强弱项、推荐排序 | 摘要文字（fast） | 模板摘要 |
| tutor 对话伴学 | W1、W1b | TutorContext、`profile_digest`、messages | messages、tutor\_states；黑板 `tutor` | 提示阶梯、冷却、拒答规则 | 回复（standard） | 返回已解锁提示原文或引导性问句 |
| simulation 攻防推演 | W2 | 场景全量 spec（仅引擎内部）、sim\_runs | sim\_runs、sim\_steps；黑板 `student_view` | 规则引擎、NPC、胜负、计分、可见性过滤 | 旁白（fast） | 模板旁白 |
| coder 程序编写 | W3 | public 分区、推演摘要、父版本代码 | code\_artifacts、coder\_states；黑板 `code` | 用途白名单、静态检查 | 代码草稿（standard） | 任务失败，返回 `TASK_FAILED` |
| evaluator 实验评估 | W4 | events、sim\_steps、code\_artifacts、messages 统计、reference\_paths、rubric | evaluations；黑板 `evaluation` | 全部分数公式（§7.2） | 评语（strong） | 模板评语 |

黑板 `session_context.data_json` 的固定结构与写权限（写其他键将被调度中心拒绝）：

```ts
interface SessionContextData {
  schema_version: 1;
  student_view: { side: 'attack' | 'defense'; tick: number; status: SimStatus };   // 写：simulation
  tutor: { hint_level: number; confusion_topics: string[] };                     // 写：tutor
  code: { artifact_count: number; last_check_ok: boolean | null };              // 写：coder
  profile_digest: { level: string; weak_skills: string[]; strong_skills: string[] }; // 写：profile
  evaluation: { evaluation_id: string | null; overall: number | null };         // 写：evaluator
}
```

### 2.8 LLMGateway 契约

```ts
interface LLMRequest {
  tier: 'fast' | 'standard' | 'strong';
  system: string;
  messages: { role: 'user' | 'assistant'; content: string }[];
  max_tokens: number;
  json_schema?: object;      // 需要结构化输出时提供
  stream?: boolean;
  task_id?: string;          // 用于关联 llm_calls
}
interface LLMResponse { text: string; model: string; tokens_in: number; tokens_out: number; latency_ms: number }
```

- `mock` provider：按 `(agent, kind)` 返回固定模板文本，完全确定；流式时每 8 个字符一块。
- 超时 30 秒，失败重试 1 次；仍失败抛 `LLM_UNAVAILABLE`，由智能体走**降级路径**（不应让任务失败，coder 除外）。
- 每次调用写一行 `llm_calls`（模型、token、耗时、是否成功）。

### 2.9 并发与一致性

- SQLite 启用 `journal_mode=WAL`、`foreign_keys=ON`、`busy_timeout=5000`；所有写入通过单一写连接或串行写队列。
- 黑板更新使用乐观版本号：`UPDATE ... WHERE version = ?`，冲突则重试最多 3 次。
- 同一会话的推演步骤使用会话级 `asyncio.Lock` 串行；`client_seq` 用于去重重复提交。
- 服务重启时：状态为 `running` 的任务一律重置为 `queued`（attempts 不变）。

### 2.10 安全边界汇总

1. 场景只有抽象标签与规则，没有真实攻击细节；
2. 学生与 tutor 永远读不到 hidden、npc\_script、reference\_paths；
3. 提示由阶梯、冷却和已解锁级别共同约束，模型不能越级；
4. coder 只能生成白名单用途的代码，且从不执行；
5. PolicyGuard 的每次拦截都留痕于 `policy_events`，教师端可查看。
