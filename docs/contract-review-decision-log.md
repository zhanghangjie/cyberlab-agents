# 阶段二契约审查决议全记录（问题 → GPT 裁决 → 用户决议）

> 版本 v1.0 · 2026-12-04
> 本文是阶段二契约审查的完整决策日志，整合三个来源：①问题清单（原 `docs/phase2-review-questions.md` v1.0，已并入本文后删除）②GPT 第三方裁决（原 `docs/gpt-adjudication-report.md`，已并入本文后删除）③用户最终决议（2026-12-04 逐条拍板）。
> 决议标记：【已拍板】= 用户明确裁决；【默认采纳】= GPT 同意推荐、用户无异议；【采纳第三方替代】= 按 GPT 不同意时给出的替代方案执行；【已执行】= 已完成落地。
> 所有已定案事项将落进 `docs/phase2-architecture.md` v1.2 修订（落地状态见各条）。

---

## 0. 决议总表（54 项一览）

| 编号 | 主题 | GPT 结论 | 用户决议 | 落地状态 |
|---|---|---|---|---|
| A-01 | 场景 spec_json Schema | 同意推荐 P0 | 已拍板：新增 JSON Schema 节 + 两场景完整种子 | 待 v1.2 |
| A-02 | 实战分权重 | 不同意 P0 | 已拍板 a：flag40/对齐40/证据20；log 各 1/3；系数入 system_config 禁写死 | 待 v1.2 |
| A-03 | Elo 参数 | 不同意 P1 | 已拍板 a：K=32/对手分 difficulty_elo/×0.5/1300-1900；入 system_config | 待 v1.2 |
| A-04 | 进程模型 | 同意推荐 P0 | 已拍板模式(a)：llm_calls.task_id 可空 + 加 session_id | 待 v1.2 |
| A-05/B-01 | 容器共网 | 同意推荐 P0 | 已拍板：每会话独立 range_internal_{sandbox_id}；code_exec network=none | 待 v1.2 |
| A-06/B-02 | /range 认证与拓扑 | 同意推荐 P0 | 已拍板：web 加入 range_ctl；短期签名 Cookie（绑 sandbox_id+student_id）替代 URL token | 待 v1.2 |
| A-07 | log_analysis 接口 | 同意推荐 P0 | 已拍板：复用 sim_runs 承载提交，新增接口契约 | 待 v1.2 |
| A-08 | SM 内部 API | 同意推荐 P1 | 默认采纳：HMAC-SHA256 规范化签名 + 时间戳窗口 + secrets 注入 | 待 v1.2 |
| A-09 | 缺失类型 | 同意推荐 P1 | 已拍板：architect 补齐全部缺失 TS/Pydantic 类型 | 待 v1.2 |
| A-10 | 权重作用域 | 不同意 P1 | 已拍板 a：class>global 两层，删 session scope，assignment 权重字段暂不启用 | 待 v1.2 |
| A-11 | process_penalty | 同意推荐 P1 | 默认采纳 + 精确化（建议值只写一次；allow 不计分） | 待 v1.2 |
| A-12 | 评估重触发/aborted | 同意推荐 P1 | 已拍板 a：aborted 也跑 evaluator + missing_evidence 转教师复核；新增 retry-evaluation | 待 v1.2 |
| B-03 | 票据重放 | 同意推荐 P1 | 默认采纳：票据一次性消费 + 60s；日志脱敏 | 待 v1.2 |
| B-04 | flag HMAC 参数 | 同意推荐 P1 | 默认采纳：规范化输入含 scenario/version/student/flag_id；专用 FLAG_KEY | 待 v1.2（联动遗漏-01） |
| B-05 | DB 权限分层 | 不同意 P1 | 采纳第三方替代：按服务最小权限矩阵（migrate 独立 DDL 账号） | 待 v1.2 |
| B-06 | SM 内部 API 安全 | 同意推荐 P1 | 默认采纳（与 A-08 同一契约；高影响操作单独校验） | 待 v1.2 |
| B-07 | 账号创建流程 | 同意推荐 P1 | 默认采纳：关闭自助注册；管理员建号+教师 CSV 导入；一次性初始凭据 | 待 v1.2 |
| B-08 | JWT 有效期 | 不同意 P1 | 已拍板 a：默认 8h 可配；无 refresh 无黑名单；靠回查 status | 待 v1.2 |
| B-09 | 限流实现 | 同意推荐 P2 | 默认采纳：进程内滑动窗口（单实例），429+Retry-After | 待 v1.2 |
| C-01 | 心跳状态范围 | 同意推荐 P1 | 默认采纳：ready/running 均可续租；终态返回明确错误 | 待 v1.2 |
| C-02 | session=active 触发 | 不同意 P1 | 采纳第三方替代：保留 C-08 决议，修订 §5.6 措辞 | 待 v1.2 |
| C-03 | 心跳宽限 | 同意推荐 P1 | 默认采纳：默认 180s 可配；WS 活动帧续租 | 待 v1.2 |
| C-04 | 复评次数 | 不同意 P1 | 已拍板 a：严格一次复评，留痕 evaluation_revisions | 待 v1.2 |
| C-05 | 尝试消耗语义 | 同意推荐 P1 | 已拍板 a：完成/give_up 消耗；aborted/重建不消耗；事务分配+409 | 待 v1.2 |
| C-06 | CSV 多尝试 | 不同意 P2 | 采纳第三方替代：v1 按 session 逐行导出，无 mode=best | 待 v1.2 |
| C-07 | 自由练习 | 同意推荐 P1 | 已拍板 a：v1 assignment_id 必填 | 待 v1.2 |
| C-08 | coder 窗口 | 同意推荐 P1 | 默认采纳：仅 active；临时容器行复用 | 待 v1.2 |
| C-09 | 文件传输 | 同意推荐 P2 | 默认采纳：v1 无上传接口，镜像预装工具 | 待 v1.2 |
| C-10 | 导入学生 | 同意推荐 P1 | 默认采纳：CSV 批量导入契约，与 B-07 一致 | 待 v1.2 |
| C-11 | 查询参数 | 同意推荐（原文截断） | 默认采纳：每个列表接口补查询参数表 | 待 v1.2 |
| C-12 | policy.blocked 可见性 | 同意推荐 P1 | 默认采纳：脱敏学生可见事件；原始记录教师查 | 待 v1.2 |
| C-13 | ready→running 触发 | 同意推荐 P2 | 默认采纳：首次成功 /range 或 WS 原子幂等转换 | 待 v1.2 |
| C-14 | 冷却响应语义 | 同意推荐 P2 | 默认采纳：429+Retry-After 权威；cooldown_seconds 仅展示 | 待 v1.2 |
| C-15 | 并发会话 | 不同意 P2 | 已拍板 a：单学生活动会话上限 2（可配） | 待 v1.2 |
| C-16 | 配置生效范围 | 不同意 P1 | 采纳第三方替代：按 config_key 分语义（快照/即时/续租生效） | 待 v1.2 |
| D-01 | Demo 文档作废横幅 | 问题不成立 P2 | 已执行（材料外文件，横幅已加） | ✅ 已执行 |
| D-02 | 表计数 22→24 | 同意推荐 P2 | 已执行 | ✅ 已执行 |
| D-03 | phase1 基线 v0.2 | 同意推荐 P2 | 已执行 | ✅ 已执行 |
| D-04 | 错误码补表 | 同意推荐 P2 | 已执行 | ✅ 已执行 |
| D-05 | 事件 payload schema | 不同意 P1 | 已拍板：architect 补齐全部事件 payload 结构 | 待 v1.2 |
| D-06 | brief §2.4 标记 | 不同意 P1 | 采纳第三方替代：保持【倾向】，phase2 标注默认实现 | 待 v1.2 |
| D-07 | 字段级对照脚本 | 同意推荐 P2 | 默认采纳（与 E-01 合并为契约审计脚本） | 待 v1.2 |
| E-01 | 契约审计脚本 | 同意推荐 P2 | 默认采纳：先脚本后 agent | 待执行 |
| E-02 | builder 宪法 | 不同意 P1 | 采纳第三方替代：基线优先级排序，七子项分别落地 | 待起草 |
| E-03 | 开工门槛 | 不同意 P1 | 采纳第三方替代：分级 DoR（P0 阻断/P1 必闭/安全/语义/一致性/治理） | 待 v1.2 后 |
| E-04 | 评测方法 | 不同意 P2 | 采纳第三方替代：模型共识≠用户决策；回填加裁决元数据 | 本文即落地 |
| 遗漏-01 | flag 学生可读 | P1 | 已拍板：flag 必须文件注入（root:root 400），禁止 env；加验收测试 | 待 v1.2 |
| 遗漏-02 | 跨表归属校验 | P1 | 已拍板：创建 session 事务校验 student∈class、assignment 匹配 | 待 v1.2 |
| 遗漏-03 | /range HTTP 方法 | P1 | 已拍板：支持 GET/POST/PUT/DELETE，透传 Cookie 与 Body | 待 v1.2 |
| 遗漏-04 | missing_evidence 落库 | P1 | 已拍板：practical_score 可空 + status 加 missing_evidence + TS/Pydantic 同步 | 待 v1.2 |
| 遗漏-05 | JWT 角色失效 | P1 | 已拍板：鉴权每次从 DB 读 role，不信任 JWT 载荷 | 待 v1.2 |
| 遗漏-06 | 黑板写权限 | P1 | 已拍板：agent_kind→命名空间写权限表，写入校验 | 待 v1.2 |

---

## A. 契约空洞

### A-01 场景 spec_json 五分区没有 JSON Schema

**问题（原文）**：brief §2.3 只定义五分区可见性矩阵；M-05 有 `action_id/requires/attck_tag` 碎片字段；phase2 §2.2 只写"spec_json 为五分区规格"。没有任何文档定义各分区内部结构（public 资产名/动作目录/目标；hints 1–3 级结构；hidden 漏洞标签与检测规则；npc_script 对手规则形态；reference_paths 专家步骤格式；容器健康检查配置位置；靶场声明端口列表位置；随机化参数声明）。simulation/tutor/场景裁剪/健康检查/端口白名单五个组件都消费 spec_json，schema 不锁 = 各自发明、互相对不上。

**GPT 裁决**：同意推荐（P0）。问题成立，是多个模块共同依赖的数据契约缺失；§4.2 已要求 TCP/HTTP 探活但没定义配置来源，§5.3 要求端口限制但没定义声明位置。建议在阶段二新增场景规格 Schema（五分区 + healthcheck + 端口 + 随机化参数），web_attack/log_analysis 各给完整示例，Pydantic 严格校验，示例体现学生可见与内部数据隔离。

**用户决议**：【已拍板】在 phase2-architecture.md 新增一节，用 JSON Schema 定义 spec_json 五个分区，并给出 web_attack 和 log_analysis 的完整种子数据。

### A-02 实战分确定性公式未定义

**问题（原文）**：M-07 只有 `practical_breakdown: object, 确定性公式输入`；"确定性优先"是核心原则但公式不存在。web_attack（flag 权重？对齐权重？提示扣分？）与 log_analysis（无 flag 无容器，靠什么打分？）都未定义。evaluator 必然被幻觉，成绩无法申诉。推荐：web_attack = flag 40% + 对齐 40% + 代码/对话 20%；log_analysis = 三部分各 1/3；系数可配。

**GPT 裁决**：不同意（P0）。问题成立，但推荐权重是清单作者新增的评分规则、无材料依据；直接采纳会把第三方建议变成未确认的评分政策。替代方案：按 scenario.kind 定义公式（证据来源/有效性判定/计算/缺失处理/边界/算例），系数配置项由需求方确认，LLM 不参与实战分计算。

**用户决议**：【已拍板】选 a。Web 攻防 = flag 40% + 推演对齐 40% + 代码/对话 20%；日志分析 = 可疑源/时间线/处置建议各 1/3。**所有系数必须存入 system_config 表，方便后续调优，禁止在 Python 代码里写死。**

### A-03 Elo 掌握度更新公式未定义

**问题（原文）**：US-022/M-03 只有"按 Elo 更新技能，提示解出降权"。K 因子、比赛定义、对手分、降权系数、五级阈值全缺。推荐：K=32、对手分=场景 difficulty_elo、hint 降权 ×0.5、阈值 1300/1500/1700/1900。

**GPT 裁决**：不同意（P1）。参数确实缺失，但 K=32/0.5/阈值均为新引入参数，不是已确认默认值。替代方案：保留"Elo 风格、提示降权"原则，补算法参数表（触发事件、同会话多更新、表现映射、对手分来源、等级边界、幂等规则），具体参数待需求方确认。

**用户决议**：【已拍板】选 a。K=32，对手分为场景 difficulty_elo，有提示降权 ×0.5，五级阈值 1300/1500/1700/1900。**参数同样存入 system_config。**

### A-04 同步/异步执行模型与进程归属矛盾

**问题（原文）**：tutor 路由同步返回 TutorReply，但六智能体在 worker 容器；`llm_calls.task_id NOT NULL` 使同步路径无法记账；三通道规则对 API→智能体是否豁免未定义。推荐：(a) 智能体逻辑为纯库，api 同步调用、worker 走 Dispatcher；llm_calls.task_id 可空 + 加 session_id。

**GPT 裁决**：同意推荐（P0）。进程边界与接口行为的实质矛盾成立。建议采用模型 (a) 并补清边界四条：①逻辑为库，API 同步调单个智能体用例；②耗时任务走 worker/Dispatcher；③三通道约束智能体之间与跨进程交换，不禁止 API 调单个智能体；④llm_calls.task_id 可空 + session_id 关联，预算按 session 聚合。

**用户决议**：【已拍板】同意模式 (a)。tutor 等同步交互走 API 进程，复杂耗时任务（如评估、代码审查）走 worker 任务队列。llm_calls.task_id 改为可空，增加 session_id。

### A-05 容器共网 = 学生互攻（B-01 同）

**问题（原文）**：所有学生的靶场容器与 code_exec 容器共用一个 range_internal；Docker internal 只禁出网不禁互访；学生 A 的 code_exec 可直接访问学生 B 的靶场容器绕过鉴权；与 M-06"无网沙箱"自相矛盾。推荐：每会话一个独立 internal 网络，code_exec network=none。

**GPT 裁决**：同意推荐（P0）。材料中可直接确认的安全缺陷；"无网沙箱"与"挂 range_internal"不能同时按字面成立。建议每会话独立 internal 网络、代理按会话接入、销毁时回收网络并纳入对账清理；code_exec 改 network=none 或完全隔离网络，执行完即销毁。

**用户决议**：【已拍板】立刻修正。必须为每个会话分配独立的 `range_internal_{sandbox_id}` 网络。代码执行容器（code_exec）使用 network=none。

### A-06 /range 代理认证未定义 + 拓扑不可达（B-02 同）

**问题（原文）**：两个子问题：(1) 浏览器顶级导航带不了 Bearer 头，票据机制未定义；靶场 Web 应用内部相对链接/子资源/Cookie 是否改写未定义；(2) web/api 在 platform、range_proxy 在 range_ctl+range_internal，无物理路径可达。推荐：web 加入 range_ctl 双网络，nginx 直反代 range_proxy；/range 用短期签名会话 Cookie；镜像构建约定固定子路径。

**GPT 裁决**：同意推荐（P0）。两个缺口均成立。建议：web 同时加入 platform 和 range_ctl，Nginx 直反代 /range；短期签名会话 Cookie 绑定 sandbox_id+student_id；MVP 不做通用 HTML 重写、镜像规范约定 APP_BASE；明确 Cookie 路径/SameSite/安全属性/失效规则。

**用户决议**：【已拍板】立刻修正。将 web 容器加入 range_ctl 网络。使用短期签名 Cookie（绑定 sandbox_id 和 student_id）替代 URL 传 Token。

### A-07 log_analysis 核心交互无契约

**问题（原文）**：US-010 要求提交可疑源/时间线/处置建议，但路由表无提交接口；StartSessionResponse 未定义（无容器无任务时 202 返回什么）；随机化种子存哪未定义。推荐：把日志分析建模为一个 sim_run（seed 天然承载随机化），新增提交/查看接口。

**GPT 裁决**：同意推荐（P0）。问题成立；"表里有 seed 字段"不等于已定义业务契约。建议复用 sim_run 作运行记录，定义数据集标识/随机化 seed/提交内容/证据结构；新增 POST/GET 接口并锁定 Pydantic/TS 模型；是否复用 sim_steps 保存提交一并写清。

**用户决议**：【已拍板】复用 sim_runs 来承载日志分析的提交，新增对应的接口契约。

### A-08 Sandbox Manager 内部 API 传输契约未定义

**问题（原文）**：时序图只有"内部 HMAC 调用"；端点清单、HMAC 方案、密钥分发全缺。推荐：补 SMB 内部 API 章节（provision/renew/destroy/reconcile/exec-bridge/terminal-attach），HMAC-SHA256 over method+path+canonical-body+ts（30s 窗口），Compose secrets 注入。

**GPT 裁决**：同意推荐（P1）。仅有时序图箭头不构成可实现的传输契约。建议：定义端点/请求响应/错误码/幂等语义；HMAC-SHA256 + 规范化签名输入 + 时间戳窗口 + 防重放 + secrets 注入；destroy/exec-bridge/terminal-attach 不得接受未认证调用；30s 窗口可作为建议参数，但先写签名契约。

**用户决议**：【默认采纳】按 GPT 方案执行（30s 窗口作为建议参数写入）。

### A-09 路由表引用约 10 个类型未定义

**问题（原文）**：§3.3 引用 StartSessionResponse、MemberAddRequest、ClassCreateRequest 等约 10 个类型，§3.4/§3.5 只有 6 个模型。契约测试"TS ↔ OpenAPI ↔ Pydantic 一致性"无法成立。推荐：逐条补齐 + 脚本化校验。

**GPT 裁决**：同意推荐（P1），并纠错一处：ClassDashboardView 已在 §3.4 定义，我的举例不准确；其余缺口成立。建议逐条对照路由表补齐类型（含分页查询参数、错误响应），增加脚本检查。

**用户决议**：【已拍板】让 architect 补齐路由中引用的所有缺失 TS/Pydantic 类型定义。

### A-10 权重解析顺序不可执行 + assignment 级遗漏

**问题（原文）**：phase1 §4.5 写 session>class>global，但 scope=session 无 session_id 外键、sessions 无 weight_config_id——不可执行；assignments.weight_config_id 存在但不在解析顺序里。推荐：删 session scope，改 assignment>class>global。

**GPT 裁决**：不同意（P1）。assignment 级覆盖是新增业务规则，Q-02 已确认的只有 global+class 两级。替代方案：v1 只执行 class>global，删除 session scope；assignments.weight_config_id 不解释为 assignment 级覆盖（明确 v1 是否删除或仅允许引用符合 global/class 规则的配置）。

**用户决议**：【已拍板】选 a。v1 严格只做 class > global 两层，删除 session 作用域，assignments 表里的权重字段暂不启用。

### A-11 process_penalty 语义模糊

**问题（原文）**：process_penalty 列存建议值还是生效值？教师调整入口？统计范围（pre/post 的 block/mask？allow？）未定义。推荐：建议值只写一次不可改；生效值写入 teamwork_score；统计本 session 全部 policy_events。

**GPT 裁决**：同意推荐（P1），并精确化：①process_penalty 只自动计算时写入、不因教师调整覆盖；②teamwork_score 存教师确认后的最终分；③每次改分写 revisions；④统计范围限定本 session 的 policy_events，allow 不计分，pre/post 的 block/mask 计数规则写清，tutor 拒答不重复计数。

**用户决议**：【默认采纳】按 GPT 精确化版本执行。

### A-12 评估重触发与 aborted 评分路径缺失

**问题（原文）**：US-007 要求评估重试耗尽后可重新触发，但无重触发路由；aborted 会话无评估/复核路径。推荐：新增 retry-evaluation 接口（幂等）；aborted 也跑 evaluator，证据缺失标 missing_evidence 转教师。

**GPT 裁决**：同意推荐（P1）。建议：新增 POST /sessions/{id}/retry-evaluation（幂等、复用 evaluation 行、保留事件）；aborted 进评估管线但缺失证据标 missing_evidence 转教师复核；不得把缺失算 0 分、不得让 LLM 补证据；missing_evidence 要落库/API/前端，否则二次缺口。

**用户决议**：【已拍板】选 a。aborted 也自动跑 evaluator，标记 missing_evidence 并转教师复核。绝不能因为断线就把数据烂在半空。

---

## B. 安全边界问题

### B-01 跨学生容器互访（= A-05，见上）

### B-02 /range 顶级导航认证（= A-06，见上）

### B-03 终端票据可重放

**问题（原文）**：60s 短期票据未定义是否一次性；票据在 WS URL query 中会进 access log；窗口内可重放。推荐：一次性使用 + 60s 双保险。

**GPT 裁决**：同意推荐（P1）。建议：票据首次成功校验时原子性消费；绑定 sandbox_id/student_id/scope/exp；Nginx、Web、代理访问日志对票据参数脱敏。

**用户决议**：【默认采纳】按 GPT 方案执行。

### B-04 flag 生成参数未定义

**问题（原文）**：HMAC 输入未规范化；secret 泄露后 flag 可伪造；"每题"与 sessions.flag_digest 单列矛盾。推荐：HMAC-SHA256(FLAG_KEY, f"{scenario_id}:{scenario_version}:{student_id}:{flag_id}")，FLAG_KEY 在 .env。

**GPT 裁决**：同意推荐（P1）。建议：锁定规范化输入（至少 scenario_id/scenario_version/student_id/flag_id）；专用 FLAG_KEY 不与 JWT 混用；多 flag 时摘要字段按 flag_id 结构化（JSONB）或明确单 flag 约束；明文不落 DB/事件/日志。

**用户决议**：【默认采纳】按 GPT 方案执行；与遗漏-01 联动（flag 注入方式见遗漏-01 决议）。

### B-05 数据库权限未分层

**问题（原文）**：所有服务共用一个 postgres 账号，任一服务被攻破 = 全库可读写。推荐：按服务分 DB 角色。

**GPT 裁决**：不同意（P1）。方向成立，但"API 只读"与 api 的写路由（建会话/消息/报告等）冲突。替代方案（按模块实际操作细化）：llm_gateway 仅 llm_calls；sandbox_manager 仅沙箱台账+必要事件+配置；api 按路由所需业务表最小读写；worker 受控业务表权限；migrate 独立 DDL 账号。权限表与服务功能一起定义。

**用户决议**：【采纳第三方替代】按 GPT 细化矩阵执行。

### B-06 Sandbox Manager 内部 API 鉴权（= A-08 安全面，见上；高影响操作 destroy/force-reap/exec-bridge 单独校验调用权限）

### B-07 学生账号创建流程未定义

**问题（原文）**：US-011"建班并导入学生"的导入方式、账号来源、初始密码分发全缺；是否存在公开注册未说明。推荐：关闭自助注册；管理员建号；教师 CSV 导入自动建号；一次性初始密码。

**GPT 裁决**：同意推荐（P1）。建议：v1 关闭公开自助注册；管理员创建用户；教师仅本班授权导入；初始凭据随机生成、不落明文、一次性领取；防重复学号与错误覆盖；"首次登录强制改密"的交互方式需在账号创建契约中补充。

**用户决议**：【默认采纳】按 GPT 方案执行。

### B-08 JWT 参数未定

**问题（原文）**：expires_in 默认值、jti 黑名单、无 refresh 的体验均未定。推荐：默认 8h 可配；v1 无 refresh 无黑名单。

**GPT 裁决**：不同意（P1）。8h 无材料依据；jti 已写入但"永远不需要撤销"不能仅凭回查 status 推断。替代方案：expires_in 可配置参数，定义 TOKEN_EXPIRED 行为与重新登录流程；refresh 与 jti 撤销列为待决策项。

**用户决议**：【已拍板】选 a。默认 8 小时可配，v1 不引入 Refresh Token，不建黑名单。依靠每请求回查 status 阻断。

### B-09 限流实现位置未定

**问题（原文）**：进程内内存还是 DB/Redis？推荐：v1 进程内滑动窗口（单实例正确），文档写明多实例需集中式存储。

**GPT 裁决**：同意推荐（P2）。v1 API 进程内滑动窗口符合单实例部署范围；统一 429+Retry-After；不得擅自引入 Redis。

**用户决议**：【默认采纳】按 GPT 方案执行。

---

## C. 语义二义性

### C-01 心跳在 ready 状态是否有效

**问题（原文）**：路由表 heartbeat 错误含 409 SANDBOX_NOT_READY；时序图 4.2 允许 ready/running 续租。推荐：允许 ready/running；SANDBOX_NOT_READY 仅指 provisioning/stopping。

**GPT 裁决**：同意推荐（P1），补充：终态 destroyed/failed/orphaned 应返回明确终态错误，不与普通未就绪混为一谈；同步更新路由错误表和状态机测试。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-02 session=active 触发条件

**问题（原文）**：§5.6 联动表"沙箱健康 → active"与状态机"ready→running: 建立终端/HTTP"含糊。我原推荐"沙箱 ready 即 session=active"。

**GPT 裁决**：不同意（P1），纠正：我的推荐与已拍板的 C-08 决议冲突（C-08 明确"沙箱 ready 且终端/HTTP 建立后 session=active"）。替代方案：保留 C-08，修订 §5.6 含糊措辞，拆成两个状态事件（ready 未连接 → session 仍 provisioning；首次建立终端/HTTP → sandbox running + session active；日志场景直接 active）；Dashboard 分别展示 session 与 sandbox 状态。

**用户决议**：【采纳第三方替代】保留 C-08 决议，修订 §5.6 措辞。（我撤回原推荐）

### C-03 心跳宽限对浏览器节流是否够

**问题（原文）**：90s 宽限对后台标签页定时器节流余量小；终端活跃不等于页面心跳正常。推荐：宽限 180s 可配；WS 活跃帧也续租。

**GPT 裁决**：同意推荐（P1），补充：WS 有效活动帧可作续租信号但必须绑定已认证终端连接、不接受任意无效 ping 无限续租；服务端仍以 lease_expires_at 为最终回收依据。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-04 "一次复评"是硬限制吗

**问题（原文）**：Q-04"允许一次复评留痕"；evaluation_revisions 表无次数限制。我原推荐不限次数。

**GPT 裁决**：不同意（P1）。"每次变更都有审计记录"不能解释为"复评次数不限"；放宽已确认政策需更新需求基线。替代方案：保留一次复评限制，接口/服务层定义什么算一次、谁有权发起；若需求方要改不限次必须先更新 brief。

**用户决议**：【已拍板】选 a。严格遵循 Q-04，只允许 1 次复评并记录在 evaluation_revisions。避免过度设计。

### C-05 尝试次数消耗语义

**问题（原文）**：give_up/aborted/failed 重建分别算不算一次？并发双击谁拿 attempt_no=N？推荐：完成/give_up 消耗；aborted 不消耗；failed 重建不消耗（C-16）；唯一索引冲突 409。

**GPT 裁决**：同意推荐（P1）。与 C-16 重建决议一致；attempt_no 在事务中分配，唯一索引防并发重复，冲突返回可识别 409，前端重新查询而非自行递增。

**用户决议**：【已拍板】选 a。正常完成和主动 give_up 消耗次数；沙箱崩溃重建和断线 aborted 不消耗。

### C-06 CSV 多尝试呈现

**问题（原文）**：同一作业 3 次尝试 = 3 行还是取最好/最新？我原推荐全部行 + mode=best 可选。

**GPT 裁决**：不同意（P2）。材料没有规定"最佳/最新"合并；合并会丢失已确认的独立尝试记录。替代方案：v1 默认按 session 逐行导出，每次尝试独立成行；mode=best 留后续需求，未确认前不增加。

**用户决议**：【采纳第三方替代】v1 按 session 逐行导出，无 mode=best。（我撤回原推荐）

### C-07 免费会话（assignment_id=null）v1 是否允许

**问题（原文）**：路由允许 assignment_id 可空，但需求只描述作业驱动流程。推荐：v1 不允许（必填），v2 放开。

**GPT 裁决**：同意推荐（P1）。建议：v1 设 assignment_id 必填，服务端校验作业状态、学生属班、场景与作业一致；TS/Pydantic/DB/OpenAPI 一致。

**用户决议**：【已拍板】选 a。v1 必须绑定 assignment_id。不要让未测试的无主会话污染评估管道。

### C-08 coder 的可用窗口与 code_exec 行复用

**问题（原文）**：coder 无会话状态约束；code_exec 行唯一与"临时沙箱"关系未定义。推荐：仅 active；每次执行新建容器、行复用。

**GPT 裁决**：同意推荐（P1）。补充：必须明确临时容器生命周期、执行中取消、失败清理和事件记录；code_exec 网络隔离按 A-05 落地。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-09 学生如何把代码/工具带进靶场容器

**问题（原文）**：无文件上传接口；coder 产物执行完即销毁。推荐：v1 镜像预装工具，上传 P2 预留。

**GPT 裁决**：同意推荐（P2）。v1 不新增上传接口，镜像预装场景所需工具；不能在 v1 代码里临时发明未定义接口。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-10 教师导入学生流程

**问题（原文）**：MemberAddRequest 未定义——按 username？student_no？不存在是否自动建号？推荐：CSV 导入（学号/姓名）自动建号+一次性初始密码。

**GPT 裁决**：同意推荐（P1）。建议：明确 CSV 字段、重复学号处理、已存在用户处理、重复成员处理、失败行返回格式；与 B-07 一致；教师仅能操作本班。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-11 列表接口查询参数未定义

**问题（原文）**：GET /sessions、/reports、/evaluations、/events、grades.csv 等只有"查询 → Page<T>"。推荐：每个列表接口补查询参数表。

**GPT 裁决**：同意推荐（原文后半截断，结论明确）。建议为列表接口补查询参数表（字段/类型/默认值/可组合性）。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-12 policy.blocked 学生可见性

**问题（原文）**：学生能否收到自己被拦截的事件？推荐：可见（教学透明），payload 不含规则细节。

**GPT 裁决**：同意推荐（P1）。学生可见自己被拦截的事实，但只能通过脱敏的学生可见事件展示；payload 不含原始输入/规则详情/hidden/判定细节；原始 policy_events 由教师通过班级接口查。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-13 HTTP 场景下 ready→running 触发点

**问题（原文）**：第一次 /range 访问算不算"建立会话"？推荐：首次 /range 或 WS 连接即 running。

**GPT 裁决**：同意推荐（P2），补充：首次**成功**的 /range 请求或终端 WS 连接触发；服务端原子执行并幂等；鉴权失败/端口白名单失败/代理连接失败不算；C-02 的 session=active 时点仍按 C-08。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-14 hint 冷却响应语义

**问题（原文）**：429 HINT_COOLDOWN（+Retry-After）与 TutorReply.cooldown_seconds 两套语义并存。推荐：以 429+Retry-After 为准。

**GPT 裁决**：同意推荐（P2）。429+Retry-After 为冷却拒绝的权威响应；cooldown_seconds 仅成功响应展示字段，不替代 HTTP 错误、不与 Retry-After 冲突。

**用户决议**：【默认采纳】按 GPT 方案执行。

### C-15 学生可同时开几个会话

**问题（原文）**：配额只限沙箱数。我原推荐 1web+1log、多 log 不限。

**GPT 裁决**：不同意（P2）。"log 会话无限并发"不是已确认规则——日志场景虽无容器，仍产生 session/事件/分析记录/评估证据。替代方案：区分"并发沙箱配额"与"并发 session 配额"；log 会话不擅自定无限也不擅自定固定数；明确同一作业的尝试分配与并发创建规则。

**用户决议**：【已拍板】选 a。单学生活动会话上限 2。虽然日志分析不吃容器，但会消耗 DB 和状态机并发。

### C-16 配置热加载生效范围

**问题（原文）**：改 TTL/配额影响已运行沙箱吗？我原推荐只影响新 provision。

**GPT 裁决**：不同意（P1）。system_config 不只存沙箱参数（还有 token 预算等），不能一律延迟生效。替代方案（按配置类别）：①沙箱创建使用的镜像/网络/限额/初始 TTL = 实例创建快照；②token 预算/LLM 路由 = 请求级即时生效；③已运行沙箱的 TTL/配额变更 = 明确立即重算/下次续租/下次 provision 三选一；为每个 config_key 定义生效范围与时机。

**用户决议**：【采纳第三方替代】按 GPT 方案执行；③选择"下次续租生效"。

---

## D. 文档一致性与卫生问题

### D-01 Demo 文档未标作废

**问题（原文）**：根目录 Demo 文档第 3 行仍写"此后所有代码生成只以本文为准"，D-01 决议要求标注作废未执行。

**GPT 裁决**：问题不成立（P2）——该文件不在本次四份材料内，无法核验；就材料而言，brief §2.5 与 phase1 §0.1 已声明其契约作废。

**用户决议**：【已拍板】立刻在根目录 Demo 版文档头部加上 `# ⚠️ 已作废 (DEPRECATED)` 横幅。**✅ 已执行**（2026-12-04，横幅已按此格式落盘）。

### D-02 表计数 22→24

**问题（原文）**：§2.4 第 9 条"校验 22 张表"，实际 24 张。

**GPT 裁决**：同意推荐（P2）。**✅ 已执行**（已改 24，并加"新增表必须同步更新计数"规则）。

### D-03 phase1 头部基线版本 v0.1

**GPT 裁决**：同意推荐（P2）。**✅ 已执行**（已改 v0.2 已定稿，两处）。

### D-04 错误码 AUTH_PROVIDER_UNSUPPORTED 缺表

**GPT 裁决**：同意推荐（P2）。**✅ 已执行**（已补入 §3.2 错误码表 401 行）。

### D-05 事件 payload schema 不全

**问题（原文）**：EventType 枚举约 40 个类型，"关键 payload"表只列部分。我原推荐"未列出的以 EventView 为准"。

**GPT 裁决**：不同意（P1）。EventView 的 payload_json 只是 Record<string, unknown>，不构成完整契约。替代方案：按 EventType 枚举逐项定义 payload schema（字段/类型/可空性/业务语义、session_id 与 visibility、敏感信息限制、事件消费者、版本兼容规则），覆盖 task.*/evaluation.*/report.*/session.*/sandbox.*/policy.* 等。

**用户决议**：【已拍板】让 architect 补齐所有事件（Event）的 Payload 结构。

### D-06 brief §2.4 任务生命周期标记

**问题（原文）**：§2.4 标【倾向】未拍板，但 phase2 已按它落地。我原推荐改标【已确认】。

**GPT 裁决**：不同意（P1）。阶段二自行采用某项倾向不代表需求方已确认。替代方案：保留【倾向】标记；phase2 明确这些任务参数是"当前采用的默认实现方案"而非已确认需求基线；如需固定为长期约束，由需求方确认后升版本更新 brief。

**用户决议**：【采纳第三方替代】按 GPT 方案执行。

### D-07 phase1 支撑表与 phase2 SQL 字段级对照

**GPT 裁决**：同意推荐（P2）。建议：只读校验脚本对两文件做表名/列名/类型/空值/外键/索引/CHECK 结构差异检查；对已拍板的物理模型调整保留显式例外或决议映射。

**用户决议**：【默认采纳】与 E-01 合并为契约审计脚本。

---

## E. 流程与子智能体（builder 宪法）建议

### E-01 契约审计：先脚本后 agent

**GPT 裁决**：同意推荐（P2）。脚本检查：路由引用类型是否定义、SQL 表数、错误码登记、M-01~M-08 与 TS/Pydantic 对齐；脚本不得自行修改规范或猜测缺失字段；contract-auditor 作第二层。

**用户决议**：【默认采纳】按 GPT 方案执行。

### E-02 builder 宪法要点

**问题（原文）**：我起草七条：四份文档为事实基准、只写 backend/frontend、禁止实现文档外字段、矛盾只上报、禁文档外依赖、禁 AGPL/GPL、分批交付自查表。

**GPT 裁决**：不同意（P1），七子项分别裁决：
1. **不同意**"四份文档同等基准"——明确优先级：brief【已确认】=唯一需求基线 > phase2=技术契约 > phase1=核验用户故事 > 审查清单=仅裁决记录（未批准推荐不得进代码）；
2. 基本同意只写 backend/frontend、不自行改 docs（缺口创建问题记录，由维护者按版本流程改）；
3. 部分同意"禁止实现文档外字段"——禁止的是擅自新增对外接口/业务字段/状态/用户可见行为，不禁止必要的内部实现细节；
4. 同意矛盾只上报（附冲突位置、受影响接口/表/测试）；
5. 同意禁文档外依赖，但需依赖审查；
6. 同意禁 AGPL/GPL（作为代码审查规则）；
7. 同意分批提交附自查表（用户故事/路由/模型/迁移/测试）。

**用户决议**：【采纳第三方替代】builder 宪法按"需求基线优先级 + 代码范围限制 + 禁止自行增加业务契约 + 缺口上报机制 + 依赖审查 + 许可证审查 + 分批交付自检"落地。

### E-03 阶段三开工门槛

**问题（原文）**：我原定 A-01~A-12 闭合 + B 类确认 + D 清零 + 脚本通过。

**GPT 裁决**：不同意（P1）。未把 C 类列入门槛、未区分 P0/P1/P2。替代方案（分级 DoR）：P0 全部关闭阻断开工；P1 必须闭合（安全边界/状态流转/评分/主链路）；安全检查必须通过（容器隔离/代理认证/票据/flag/DB 权限/账号创建）；影响 API 行为与状态的 C 类必须定案；D 类修订完成 + E-01 脚本通过；涉及 brief【已确认】的修改先经用户确认并更新版本。

**用户决议**：【采纳第三方替代】按分级 DoR 执行。

### E-04 第三方评测方法

**问题（原文）**：我原建议"多模型一致同意的直接拍板"。

**GPT 裁决**：不同意（P2），第 5 条纠偏：模型输出只是评审证据，不能代替需求方决策；brief【已确认】事项不能由模型意见推翻。替代方案：多模型一致只形成"优先处理的共识建议"；涉及需求变更/已确认规则/评分参数/新业务行为的内容，仍由需求方确认。回填时新增裁决人/日期/结论/适用章节/待更新文档/版本字段。

**用户决议**：【采纳第三方替代】本文（contract-review-decision-log.md）即按此治理落地——所有业务规则类条目均经用户逐条拍板。

---

## 遗漏问题（GPT 盲审补充，全部已拍板）

### 遗漏-01 学生可读容器内 flag 明文

**GPT 建议**：优先将 flag 注入应用进程环境或使用仅服务进程可读的只读文件；增加"学生通过环境变量枚举、文件遍历不能直接读取 flag"的测试。（P1）

**用户决议**：【已拍板·强化】Flag **必须通过读文件获取**：靶场镜像内 Web 应用读文件取 flag，文件权限 root:root 400，应用以非 root 运行并通过 sudo 或特设进程读取（MVP 可简化为镜像构建时生成 flag 文件、只有应用进程能读）。**绝对不能让学生通过 env 命令直接看到。** 注：此决议将 C-17 的"优先"升级为硬性要求，v1.2 同步修订 C-17 文字。

### 遗漏-02 跨表归属一致性约束

**GPT 建议**：创建 session 的事务中验证：学生属于 assignment 班级；session 的 class_id/scenario_id 与 assignment 一致；assignment 状态允许开始且次数未超限；教师读取/评估/报告查询遵守同一归属链。（P1）

**用户决议**：【已拍板】采纳。在 API 层（创建 Session 时）增加严格的事务校验（student → class 和 assignment → class、scenario 必须匹配）。

### 遗漏-03 /range 请求方法与转发行为

**GPT 建议**：将 /range 明确为 HTTP 反向代理入口，定义允许转发的方法、路径处理、请求体限制、Cookie、重定向、响应头过滤和超时策略；所有请求经代理认证及端口白名单。（P1）

**用户决议**：【已拍板】采纳。必须支持完整的 HTTP 方法（GET/POST/PUT/DELETE），并透传 Cookie 和 Body。

### 遗漏-04 missing_evidence 无法落库表达

**GPT 建议**：区分真实 0 分与无法计算；增加缺失证据标志及具体缺失项；允许实战分无法计算时保持未定状态；同步补 DB/Pydantic/TS/前端。（P1）

**用户决议**：【已拍板】采纳。修改 evaluations 表：允许 practical_score 为空（NULL）；status 枚举增加 missing_evidence；Pydantic 和 TS 接口同步修改。

### 遗漏-05 改角色后旧 JWT 不失效

**GPT 建议**：每次授权判断使用数据库当前角色，或通过权限版本号使旧 JWT 失效；增加"教师降级为学生后旧 token 不能访问教师接口"的测试。（P1）

**用户决议**：【已拍板】采纳。鉴权中间件每次必须从 DB 读取 role，不信任 JWT 载荷里的 role（反正已经回查 status 了，多读一个字段成本极低）。

### 遗漏-06 黑板写权限矩阵缺失

**GPT 建议**：增加黑板字段/命名空间权限表：字段归属、允许写入的 agent_kind、可读范围、覆盖规则、版本冲突处理、事件记录；写入时服务端校验当前执行主体。（P1）

**用户决议**：【已拍板】采纳。必须定义各个智能体只能写黑板（session_contexts.data_json）里属于自己命名空间的 key，写入时校验 agent_kind。

---

## GPT 最终审查结论（原文）

### 暂不建议全面开工

阶段二目前最需要解决的不是技术选型，而是基础契约尚未闭合。

**第一优先级 P0**：A-01 场景 Schema、A-02 实战评分公式、A-04 智能体进程模型、A-05/B-01 容器隔离、A-06/B-02 HTTP 靶场代理认证及网络拓扑、A-07 日志分析接口。

**第二优先级 P1**：Elo 参数、Sandbox Manager 内部 API、路由类型完整性、权重作用域、扣分和评估重触发、身份与数据库权限、flag 安全、session 状态及配置生效范围。

**第三优先级 P2**：分页参数、CSV 口径、文档计数和版本引用、自动化契约审计及 Builder 工作流程。

**最重要的结论**：不要把第三方评审的"推荐默认值"直接当成用户已经确认的需求。尤其是评分比例、Elo 参数、复评次数、作业权重覆盖层级、JWT 生命周期和并发策略，应先取得需求方确认，再更新正式文档，最后进入代码实现。

> 后记：上述结论已按此执行——全部业务规则类条目已于 2026-12-04 由用户逐条拍板（见本文各条"用户决议"）。

---

## 下一步落地清单（待执行）

1. `docs/phase2-architecture.md` 升 v1.2：A-01 场景 Schema + 种子、A-02/A-03 公式与参数、A-04 进程模型、A-05 每会话网络、A-06 代理契约、A-07 日志分析接口、A-08 内部 API、A-09 补类型、A-10 权重两级、A-11 扣分语义、A-12 重触发与 missing_evidence、B-03~B-09、C-01~C-16、D-05 事件 payload schema、D-06 标注、遗漏-01~06 全部落地；
2. 契约审计脚本（E-01/D-07）：路由类型引用 / SQL 表计数 / 错误码登记 / M-01~M-08 字段对照；
3. builder 子智能体宪法起草（按 E-02 七子项裁决）；
4. 分级 DoR 检查通过后，发令阶段三开工。


---

## R 系列决议（2026-12-05 用户裁决，登记人：主 Claude）

| 编号 | 主题 | 决议 | 状态 |
|---|---|---|---|
| R-001 | G-02 SANDBOX_LOST | 删除 phase2 §3.2 的 409 SANDBOX_LOST，保留 410；architect 核对 §5.6/§5.7/phase1 M-02/时序图有无依赖 409 语义，一并列入补丁草案 | 待 architect 补丁草案 → 用户审阅 → 写入 phase2 v1.3.2 |
| R-002 | G-05 依赖锁定 | 全量 `==` 精确锁定（含传递依赖），Python 3.12 干净环境 pip freeze 生成；不引入 pip-tools/uv；requirements-dev 的 `-r` 写法先由 governance §3 明确是否允许（否则改内联）；CI Actions 固定官方 tag 对应 commit SHA（checkout v4=11d5960a326750d5838078e36cf38b85af677262、setup-python v5=a26af69be951a213d495a4c3e4e4022e16d87065，出处：GitHub API refs/tags），PR 描述附出处待用户复核；锁文件生成环境统一 Python 3.12，禁用 3.14 | **已闭环（2026-12-05）**：锁文件与 governance §3 已落盘；Actions SHA 出处用户复核通过 |
| R-003 | G-08/G-09（C-06 9 条） | 不得为变绿改审计规则。先分两类：**(甲) 文档缺陷**（ApiError 嵌套形态、各处可空性不一致）——以 Pydantic 为唯一 schema 源（phase2 §1.3），architect 逐条对照 DDL/US 判定并出补丁草案；**(乙) 解析器等价规则**（datetime↔ISO-8601 UTC string、Any↔unknown、Literal 键 dict↔Record）——必须有 phase2 条文依据，成立后 audit-maintainer 在 audit/ 分支提交并附正反夹具，经用户批准合入 | 待 architect 分类与依据 |
| R-004 | G-03 响应视图展开 | 提升为 W1 开工前必决。倾向：后端以显式 Pydantic 响应模型为准（extra=forbid），OpenAPI 产物由代码生成并提交，前端类型由其生成并锁定（生成工具按依赖申请流程单独报批）；architect 出方案草案并说明对 C-04/C-07/C-08 影响 | **已执行**：phase2 v1.4 已落盘（§3.5 补齐 59 个显式模型至 101 类 + §5.18 OpenAPI/前端类型锁定）；C-06 实测 PASS（94 对）；G-03 闭环 |
| R-005 | G-04/G-07 | 并入 phase2 v1.3.2 补丁批次 | 待 architect |
| R-006 | 流程-1 release 常红 | PR 与 main 使用 dev 模式；release 仅 tag 触发；governance 写明"演示前 release 门槛：所有 P0 项的 NI 清零" | CI 已改（tag 触发 release + SHA 固定）；governance 文本待 architect |
| R-007 | 流程-2 提交拆分 | bootstrap 顺序 audit/ → docs/ → ops/；因分支保护未启用，由用户本地分三次提交推送，每次只含一类路径；主 Claude 提供提交清单与自检命令；分支保护配置完成后主 Claude 设计"负向验证"（错误前缀分支越界 PR 应被 path-guard 拦截） | **已完成（2026-12-07）**：3 个负向临时 PR（builder→docs #4、docs→scripts #5、feat→docker #6）path-guard 均 FAIL；正向对照（docs→docs #7）PASS；临时 PR 已关闭、分支已删除；结果见 PROGRESS T-005 |
| 流程-3 | 分支保护手动配置 | 由用户手动完成（governance §6.3 11 步），完成后回报 | **已完成（2026-12-05 用户回报配置通过）** |
| R-008 | T-001 Q2 迁移测试库隔离（会商缺口升级） | 方案 A：采纳 builder 方案立即执行（唯一临时库、随机后缀、`TEMPLATE template0`、finally DROP、只 DROP 本进程创建、凭据不进日志；`cyberlab_migrate` 不得授 CREATEDB），并已在 phase2 §2.4 增补第 10 条固化 | **已执行**：§2.4.10 已落盘（v1.4）；T-001 任务包已含该机制 |
| R-009 | T-001 Q1 附随：90% 分域覆盖率门禁启用时点（W0 无 security/agents/domain 包） | 方案 A：W0 仅启用后端整体 line ≥80%；分域 90% 自 W1 对应包落地起按 governance §6.2 默认生效，不再单独审批 | **已执行**：governance §6.2 已写入启用时点条文 |
| R-010 | T-001 执行链：pytest-cov 登记 / CI --cov 接线 | pytest-cov 为 D-01 已批准依赖：①phase2 §1.3 登记（已落盘 v1.4）；②audit 脚本 ALLOWED_DEPS/TRANSITIVE_ALLOW 登记 pytest-cov/coverage（已落盘，随本批 audit 变更）；③CI 覆盖率门禁由 `backend/pytest.ini` addopts 承载（builder 可写 backend/**），`.github/workflows` 无需改动，ops 无动作 | **已执行**：①②已落盘；③随 T-001 由 builder 实现 pytest.ini |
| R-011 | DEP-001 greenlet（T-001 执行中发现的 R-002 锁缺口） | 方案 A：批准 greenlet==3.5.6（MIT，SQLAlchemy asyncio 必需传递依赖）入 `backend/requirements.txt`；audit-maintainer 在 TRANSITIVE_ALLOW 登记；不升版 phase2（传递依赖非选型）；B（同步驱动）与 C（CI 预装镜像）均违反 async engine 契约/锁完整性，否决 | **已执行**：审计白名单登记 + 锁行补齐；干净 3.12 容器复验 7 passed / 98.74%；C-27 48 依赖 PASS；DEP-001 关闭 |
| R-012 | W1 P0-1 错误码缺口 | 批准方案 A + 附条件：①新增 401 `INVALID_CREDENTIALS`（登录凭据错误；不存在账号也做假 Argon2 校验抹平时序）、422 `INVALID_PASSWORD`（新密码不合规）、422 `INVALID_CONFIG_VALUE`（配置值非法）；②登录凭据错误一律 401 不区分账号不存在/禁用，403 `USER_DISABLED` 仅在凭据校验通过后返回；已签发令牌后续请求按每请求 DB 回查（phase2:24）处理；③回写 US-001；错误码以 §3.2 为唯一登记源（现状无 TS/Pydantic 枚举载体，`ApiErrorBody.code` 为 string，phase2:1557），同步 §3.3 路由引用；重跑 C-12/C-14 贴 SUMMARY；④补丁 diff 经用户确认后落盘；落盘前 change-password 422 分支保持 BLOCKED | **已批准（2026-12-06）**，待 architect 补丁 diff 确认 |
| R-013 | W1 P1-2 effect_scope 逐键映射 | 批准方案 A + 附条件：①§5.13 由"示例"改为 41 行规范表（config_key\|effect_scope\|生效说明\|来源），来源用章节引用（行号仅落盘快照，避免漂移）；两处冲突键单列冲突登记；②`sandbox.lease_ttl_seconds` 裁为 `snapshot`、`session.max_active_per_student` 裁为 `immediate` 并注"存量不追溯"，不扩枚举；③键集须与 system_config 种子（§2.3.2 41 键）完全一致；C-19 目前仅比对 §2.3.2 与 0002 迁移（contract_audit.py:831-869），扩展 C-19 校验 §5.13 表另立 audit 任务、diff 经用户批准；④补丁 diff 经用户确认后落盘；落盘前 W2 admin PUT 与 `system.config_updated` 保持 BLOCKED，W1 读路径继续 | **已批准（2026-12-06）**，待 architect 补丁 diff 确认 |
| R-014 | W1 P1-3 GRANT 迁移 + C-18 口径 | 批准方案 A + 附条件：①0003_grants 覆盖 §2.6 全部表，逐表单条 GRANT（C-18 可解析）、`GRANT USAGE ON SCHEMA public`、`REVOKE ALL ON SCHEMA public FROM PUBLIC`；若有序列一并授权；②测试夹具以管理连接建 5 角色，业务读写用真实服务角色连接，不得以超管/migrate DSN 宣称"可运行"；补负向权限测试（api 角色不能 DDL、矩阵外写操作被拒）；③C-18"少授权"检测另立 audit/ 分支任务，须带正反自测夹具（缺一条 GRANT 须 FAIL），diff 经用户批准后合入；④该任务完成前 C-18 PASS 只能表述为"仅证明无多授权"，不得宣称权限矩阵完整 | **已批准（2026-12-06）**，待 architect 补丁 diff 确认 |

| R-015 | W6 前端依赖预批准 | 批准前端依赖名单（不含版本）：React 18、TypeScript、Vite、TanStack Query、Zustand、Tailwind、Recharts、@xterm/xterm、openapi-typescript、Vitest、@testing-library/react、jsdom；Playwright 暂不批准。实施约束：逐包按 governance §3.2 提交 DEPENDENCY_REQUEST（精确版本、不用 `^`、许可证），提交 lockfile，CI 用 `npm ci`，包管理器固定 npm、不引入新工具；版本尽量选发布满两周以上。建议 W4 前完成逐包申请，不晚于 W5 末。phase2 §1.3 前端测试栈增补由 architect 后续升版。 | 已批准（2026-12-07） |
| R-016 | Python 版本统一 | 测试、审计、锁文件生成一律 Python 3.12；3.14 不得用于这三类用途；本机用 `py -3.12` 创建 `.venv`（已装 3.12.10）。phase2 §1.3 措辞改为“Python 3.12（镜像/测试/审计/锁文件统一）”，状态列由“倾向”改为“已确认”，依据 R-002 与本条；并入下一次 phase2 升版批次，不单独升版。验收：`py -3.12 --version`；3.12 下审计 self-test exit 0、dev 13/0/15 exit 0；后端测试 7 passed、覆盖率 98.74%。 | **已批准（2026-12-07）**，phase2 措辞 diff 仍待并入下一次升版批次 |
| R-017 | T07 W 语义与 events 收窄（方案 A） | 批准方案 A + 附条件：①四 W 格真实流程已核：terminal_tickets×api 仅建票（一次性消费由 sandbox_manager UPDATE consumed_at，phase2:830）、learning_signals×api 仅写入（processed 由 worker 更新，phase2:594）、policy_events×gateway 仅留痕（phase2:518）；evaluation_revisions×api 需 SELECT（复评计数 phase2:646/§3.3:1318）+ INSERT，无 UPDATE；故 4 W 格均无需 W 角色 UPDATE，evaluation_revisions×api 改 R+W；②events 现 RW 无 R/D 决策编号（源自 phase2:850 矩阵；phase2:445 不可变事件流）；拟收窄为 api R+W、worker W、sandbox_manager W、llm_gateway -，不授 UPDATE/DELETE（无清理任务与负责角色），逐角色理由见 diff 待用户确认；③§2.6 增图例：R=SELECT、W=INSERT、R+W=SELECT+INSERT、RW=SELECT+INSERT+UPDATE+DELETE；T07 增数据驱动测试从矩阵解析期望权限并与 information_schema 逐格比对（多授/少授、含序列）；④T07 正向+负向测试、真实服务角色、migrate 可跑 Alembic、含 downgrade；⑤phase2 v1.6 diff 先审阅，与 R-016 同批，修正示意 SQL、任务包 L53/L225、夹具 DSN 分离、42 个 REVOKE 口径；C-18 在 A02 前仅表述“无多授权”。 | 已批准（2026-12-07）；phase2 v1.6 diff 已批准，随 docs PR 落盘 |
| R-018 | 技能路由与允许池 | 批准技能路由段落入 CLAUDE.md：默认不调用；任务包须列允许技能，池外禁用；优先级 brief v0.3、phase2、governance > CLAUDE.md > 任务包 > skill，并覆盖 superpowers:using-superpowers 自动调用；冲突报 BLOCKED（SKILL_CONFLICT）并回四步协议 B→C；初始允许池 superpowers:verification-before-completion、superpowers:systematic-debugging、agent-skills:test-driven-development（禁用 superpowers 同名副本）、agent-skills:security-auditor（代理，只读）；第三方 skill 视同依赖，固定 commit、审查后启用、禁止自动更新，版本与审查结论记入本日志；提交格式按 governance §6.6 | 已批准（2026-12-07） |
| R-019 | T07 治理冲突处置 + 夹具护栏 + 拆分 | **部分取代 R-017 中“测试运行期读取 docs/phase2 §2.6”的机制；R-017 其余内容不变。** ①数据驱动矩阵比对迁至 `tests/contract/`（audit/* 独立任务；正反自测夹具：缺授权/多授权均 FAIL，覆盖序列）；`backend/tests/test_grants.py` 保留显式期望集正/负向测试，不读 docs。②tests/contract 的 DB 来自 PostgreSQL：现有 tests/contract 无 DB 夹具/CI job；建议新增 `contract-db-tests` job（postgres:16 service）或复用 backend-tests job，需 ops PR 改 `.github/`；审计脚本 `contract_audit.py` 保持纯静态、不依赖 DB，C-18 不变。③夹具护栏六条：`current_database()` 实际库名必须 `_test` 结尾；host 仅 `localhost/127.0.0.1/::1/postgres`；`pg_database` 仅允许 template0/1/postgres+配置测试库；无覆盖开关；测试专用随机口令；纯函数供三种负向测试。④T07a→T07b→tests/contract 串行，不并发写盘；每项 code-reviewer 复审，PR 用户手动合并。⑤C-18 在 tests/contract 比对任务完成前只表述“仅证明无多授权”。 | 已批准（2026-12-07），执行中（T07a PR #16） |
| R-020 | T05 前置裁决（username/改密列/隔离/范围） | ①username 大小写：批准 A 精确匹配（大小写敏感）；依据 §2.2 `ux_users_username`；下一次 phase2 升版补契约文字；登录失败统一 401（R-012），不因大小写不同；用户创建入口（T09 CLI 与 W2 建号）字符集约束经查 US-017/§2.2 **无规则**，列 P1 待裁决，不自定。②password_changed_at：批准 A 不新增列；`update_password_hash` 只改 `password_hash` 与可选 `must_change_password`；T02 Preflight 若确需再按 P1 上报。③隔离：批准 A 沿用 `migrated_database` 临时库，T05 不改 conftest；`finally DROP`；测试异常可清理，SIGKILL 残留需手工 DROP 并说明。④T05 范围仅 users/system_config；EventsRepository 归 T03（T03 推迟 W2 则一并推迟）；估算 240–300 行，80%（320）自检，超 400 停下拆分。⑤c–h 认可：add 仅对 `ux_users_username` 的 IntegrityError 转 `DuplicateUsernameError`，其他约束不误报并补测试；C-26 仍 NI，W1 不得宣称导入边界通过；仓储不 commit，请求级会话与提交/回滚归 T01，T02/T04 引用。 | 已批准（2026-12-08）；P1 用户名字符集待裁决 |
| R-021 | username 纯数字规则（取代 R-020 username 变体） | **部分取代 R-020 的 username 变体部分；R-020 其余（改密列/隔离/范围）不变。** ①username 一律纯数字字符串，长度 1–15、非空，正则 `^[0-9]{1,15}$`；学生学号、教师工号、管理员账号同规则；全链路按字符串处理，保留前导零，禁止转整数/数值归一化、trim、Unicode 归一化；`0231001`≠`231001`。②格式非法：创建入口 400 `VALIDATION_ERROR`；重名 409 `USER_EXISTS`；登录非法格式按账号不存在（dummy Argon2 + 统一 401 `INVALID_CREDENTIALS`），403 `USER_DISABLED` 仅在用户名与密码均正确后。③删除 A/B 变体、advisory lock、应用层 `lower()` 查重与“DB 本身不保证”注记；不改 DDL，`VARCHAR(64)`/唯一索引保持；DB CHECK/函数索引仅 P3 备选。④前端 text input + `inputMode=numeric`（禁 `type=number`），pattern 来自 OpenAPI；失败登录日志中的学号/用户名按 governance §5.3.5 脱敏/哈希。⑤夹具/种子/测试账号一律数字字符串；T09 管理员用户名由 CLI 参数传入，不得写死 `admin`，密码不得走 CLI；CSV 保留前导零、允许 BOM、`E+` 科学计数法报错。 | 已批准（2026-12-08）；phase2 v1.7 与 W1 任务包已落盘（docs PR 待合并） |
| R-022 | builder.md 读取范围收窄 | 默认只读 governance §1.1、§2.4、§3.2、§5、§6.6、§7 + 任务包指定 phase2 章节；Preflight 必须附读取清单（文件/章节/行号范围）；确需其他章节须在 Preflight 说明理由并由主 Agent 批准，不得自行扩读；任务包另有规定从其规定（T01 不适用收窄）。走 ops PR #24。 | 已批准（2026-12-08）；ops PR 待合并 |
| R-023 | T01 预研裁决 | ①JWT 密钥环境变量 ≥32 字节，启动校验，缺失/过短/示例占位值拒绝启动；②仅 HS256，解码显式 `algorithms`；③无刷新/撤销，登出=客户端丢弃；改密后旧令牌至 exp 有效为已接受残余风险；④Argon2 用 argon2-cffi 默认参数并写模块常量，dummy 哈希同参数；时序测试改为结构性测试；⑤T01 >600 行先拆 T00a；⑥auth.* 统一经 ConfigService，T01 不得直接读 SystemConfigRepository；⑦失败登录日志 PII 脱敏；⑧任务顺序 T05→T04→T01→T06→T02，T01 Preflight 排在 T04 完成后。 | 已批准（2026-12-08）；T04 Preflight 已完成，T04 Execute 进行中；T01 待 T04 后 |
| R-024 | T04 Preflight 裁决（接入/失败语义/接口/类型/LISTEN） | 用户 2026-12-08 裁决，跳过会商为例外（Q1/Q2 文档沉默，属设计取舍，不构成先例）。①Q1 接入点：T04 允许路径增加 `backend/src/cyberlab/main_api.py`，仅限最小 lifespan 改动（≤30 行）：创建 ConfigService，`await start()`，存入 `app.state.config_service`，关闭时 `await stop()`；必须可注入（`create_app` 或等价方式，测试可注入替身/跳过），现有 `test_healthz` 等无 DB 测试保持通过；生产代码不得出现可关闭配置加载的环境变量开关；T01/T03 后续不得重写既有结构；任务包 L110 禁止清单同步更新。②Q2 失败语义：启动期任一 41 键缺失或类型与 spec 不符→抛 `ConfigError` 中止启动，错误只含键名与期望类型、不含值；运行期热加载发现缺失/类型不符→保留上一份有效快照，仅记录键名的错误日志，不崩溃、不部分应用；刷新对整份快照原子替换；新增 `test_reload_invalid_keeps_last_good`。③Q4 接口：`async start()`、`async stop()`；同步 `get_int/get_float/get_bool/get_str/get_json(key)` 读内存快照；`snapshot() -> Mapping[str, Any]` 只读不可变副本；未知键 `ConfigKeyError`、类型不符 `ConfigTypeError`（内部异常，不入 ApiError 码表）；`bool` 不得被 `get_int/get_float` 接受，`get_float` 接受 int/float，`get_int` 不接受带小数的 float；返回值不可变（json 深拷贝或冻结）；effect_scope 由消费方负责，ConfigService 只提供当前值。④Q5：`common/config` 以常量 `CONFIG_SPEC`（键→期望类型）由 §2.3.2 字面量推导，不改值；测试从 0002 种子模块读取并断言键集合完全一致、每值类型相符（读迁移代码不读 docs，符合 governance §1.3.4）；取值范围属 W2 PUT 校验，记入 docs 待修清单。⑤Q6 LISTEN：独立 asyncpg 连接，不占请求连接池；启动顺序 LISTEN→读当前最大 seq 游标→加载配置；通知或 1s 轮询任一触发，查询 `seq > 游标` 且 `type='system.config_updated'`，存在则全量重载并推进游标；断线自动重连（退避），每次重连后先全量重载；停止时取消后台任务并关闭连接，测试验证无遗留任务。⑥Q3：按 R-023⑧ 执行；任务包 L28/L108 陈旧文字记入 docs 待修清单。⑦其他：新增测试后 diff 预算仍 ≤350，280 行自检，超出停下拆分；存量字母 username 夹具本任务零改动，T01 起新增夹具一律数字字符串，迁移记入待办不阻塞。 | 已批准（2026-12-08）；T04 Execute 已授权；phase2 语义并入下一升版批次 |
| R-025 | T04 预算拆分、C-24 回归与流程修订 | 用户 2026-12-08 裁决：①预算批准 A 拆分，不采用 B/C。T04a：CONFIG_SPEC + 启动校验 + getter/snapshot + start/stop 单次加载 + main_api 接线（≤30 行）+ 5 个单元测试 + C-24 修复；目标 ≤300，硬上限 350。T04b：LISTEN + 游标 + 1s 轮询 + 退避重连 + `test_reload_invalid_keeps_last_good` + 3 个集成测试 + 断线重连测试；预计约 250 行。②不要重写：保留 `builder/w1-t04-config-service` 分支至 T04b 合并；T04a/T04b 各自从 main 新建分支，用 `git checkout <该分支> -- <文件>` 取回需要的文件后裁剪。③顺序 T04a→T04b→A03→T01 Preflight，串行，不并发写盘；T04a 合并后、T04b 合并前 PROGRESS 须注明“ConfigService 尚无热加载，不得宣称完成”。④C-24：T04a 恢复 `/healthz` 装饰器注册使 C-24 PASS，不得为变绿修改审计脚本；查明 builder 改用 `add_api_route` 的原因（app 实例在文件末尾创建，模块级 `@app.get` 无法绑定；工厂内 `application.get(...)(healthz)` 可行但审计不识别；T04a 改为先 `app = create_app()` 再 `@app.get`）。新增审计任务 A03（audit/ 分支，T01 Preflight 前完成）：路由解析器支持 `add_api_route`、`APIRouter`（含 prefix）、`include_router`；必须带正反自测夹具，包括“未登记路由必须报出”；A03 未完成前 C-01/C-02/C-24 无法可靠判定；T04a 审计预期 14 PASS / 0 FAIL / 14 NI，C-24 PASS。⑤流程修订（写入 CLAUDE.md ops 草案）：a 裁决新增范围，builder 在 Execute 前重新估算 diff，超预算先拆分，不得先写后拆；b 80% 自检改为过程控制，每完成一个文件运行 `git diff --stat`，累计达到预算 80% 立即停下报告，Preflight 须给出按文件行数估算，总和超预算先拆分；c 记录教训 T07 886/600、T04 577/350，自检均未在 80% 处触发。⑥T04 实际用量：Preflight 99,717 tokens / 41 tools / 175.2s；Execute 185,427 / 94 / 770.6s；reviewer 待补。 | 已批准（2026-12-08）；T04a 执行中 |
| R-026 | T04b 推迟、T04c 加固与成本核查 | 用户 2026-12-08 裁决：①合并 #26→#27→#29；#28 单独审阅；CLAUDE.md 65 行（<100，无需精简）。②T04b 推迟 W2，必须排在 W2 admin PUT/system.config_updated 发射任务之前；W1 内 PROGRESS 标注“ConfigService 尚无热加载，W1 内配置变更需重启”，不得宣称完成；任务包相关文字攒入 docs 待修清单。③新增 T04c（串行，A03 前）：a 启动期 DB 出现 CONFIG_SPEC 之外的键→抛 ConfigError（漂移检测，信息仅含键名）；运行期行为留 T04b（忽略并记日志）；b start() 部分失败时清理连接/后台任务（try/finally），补测试；c config_value_matches 私有化，测试同步；d main_api 文档与实现一致；e GAP-01 `test_lifespan_injection` 从 T01 提前到 T04c。允许 common/config/**、main_api.py（净增 ≤15 行）、对应测试；diff ≤120，80%=96 行过程自检；适用机械任务合并 Preflight/Execute；仍须 code-reviewer；未知立即 BLOCKED。④顺序 T04c→A03→T01 Preflight（含会商）→T01→T06→T02→T09；A01/A02 另排；串行，不并发写盘。⑤成本：a T04a 213,386 tokens/19 tools 因同一 builder 会话累积上下文（含废弃 577 行实现），本轮未 checkout 大文件；今后废弃分支只取片段、新任务用新会话；b builder/reviewer 均 deepseek-flash[1m]（无 model: 覆盖，继承 CLAUDE_CODE_SUBAGENT_MODEL）；c W1 剩余估算：T04c 120–180k、A03 150–200k、T01 500–650k、T06 250–300k、T02 280–350k、T09 150–200k、A01/A02 200–300k、OPS-W1-01 100–150k，合计约 1.75–2.33M（子代理），含主 Agent 约 2.2–3.0M；d PROGRESS 按波次累计。⑥GAP-01 随 T04c；存量字母 username 夹具迁移待办；T01 起新增夹具数字字符串。 | 已批准（2026-12-08）；T04c 已合并（#31） |
| R-027 | T04d 判定、成本口径与 A03 细化 | 用户 2026-12-08 裁决：①`_connect` 编解码失败泄漏为连接对象未关闭，不是凭据/配置值泄漏：asyncpg `set_type_codec` 仅抛 `UnsupportedClientFeatureError`/`InterfaceError`，文本含 `schema.typename` 或固定内部提示；`asyncpg.connect` 失败文本可能含 host/user/db 与服务器错误，不含密码；代码不记录 DSN。W1 可达（`ConfigService.start()` 默认使用 `_connect`）。不新增 T04d；GAP-T04c-02 列 T04b 必修，PROGRESS 标注“T04b 前存在已知残余（连接对象泄漏，不含凭据/配置值）”。②每 diff 行 tokens：T04a 442,621/290=1,526；T04c 167,654/95=1,765；机械合并仅限小、机械、无 P0/P1 任务，不得据 62% 外推。③A03 细化：audit/ 分支、audit-maintainer 执行、builder 不得执行；解析器支持装饰器、`add_api_route`、`APIRouter(prefix=…)`、`include_router(prefix=…)`、多层前缀与路径参数；无法解析的注册方式（mount/add_route 等）必须显式 NOT_IMPLEMENTED/FAIL 并注明位置；正反自测含已登记识别、未登记报出、前缀拼错、多层拼接；不得放宽现有检查或改期望值；不新增依赖；先估算、80% 过程控制、超预算先拆；PR 附自测输出、审计前后对比、C-01/C-02/C-24 预测；用户审阅后手动合并。④顺序 T04d（不需）→ A03 → T01 Preflight（含会商）→ T01 → T06 → T02 → T09；A01/A02 另排；T04b 已在 W2，须排在 W2 admin PUT 之前。 | 已批准（2026-12-08）；A03 执行中 |
| R-028 | A03 重切分、分阶段硬停、模型与权限 | 用户 2026-12-08 裁决：①A03 选 D1 重切分：A03a（硬上限 350，目标 ≤335）：核心 AST 扫描（装饰器/add_api_route/APIRouter(prefix)/include_router/多层前缀/路径参数/不可解析显式报告）+ C-01 集成 + C-24 重接线 + 夹具；C-24 必须在 T01 合并前完成；若装不下，C-24 优先，C-01 次要夹具移 A03b。A03b：跨模块 import（C-26）与 WS 路由检测，推迟到“第一个 agents 代码或第一个 WS 路由合并之前”，写入任务包依赖。②保留 429 行完整实现于 `audit/r027-route-parser-full`（bf7b250），A03b 合并前不删除；A03a 从 main 新建分支，从完整版取 hunk 拆出，拆完重跑自测确认独立成立。③夹具锁定：代码存在而 §3.3 未登记的路由，C-01 必须 FAIL 且 FAIL 优先于 NI。④不得放宽既有判定；audit-maintainer 执行，code-reviewer 复审；PR 附自测与审计前后对比（预期 14/0/14，C-24 PASS）；用户手动合并。⑤C-02 语义（前端调用 vs §3.3 文档路径）与代码路由无关，记 docs 待修清单，不在 A03 修改。⑥过程控制：子代理无法中途打断，改为分阶段调用：任务包为每阶段定义行数上限；每次只调用一个阶段；主 Agent 用 `git diff --stat` 校验后再调下一阶段；子代理不得跨阶段。所有任务（含 audit/ops/docs）任务包须附按文件行数估算，总和超预算先拆。⑦评估 Claude Code 钩子等机械拦截手段，出 ops 提案与 diff，不自行启用；写入 CLAUDE.md 草案（ops/）。⑧模型：主 Agent 当前 deepseek-flash[1m]；builder/code-reviewer 均 deepseek-flash[1m]（继承 CLAUDE_CODE_SUBAGENT_MODEL）；提出按任务指定模型方案（T01 及安全内核的 reviewer 使用不同且更强的模型），ops PR 审阅。⑨权限：核实子代理读 `.env`/密钥/真实凭据的权限缺口，提出 deny 规则方案（ops/）；同时确认仓库与夹具无真实凭据/真实学号。⑩tokens 与 PROGRESS 按主 Agent/子代理分开列并注明模型；W1 估算重列。⑪顺序 A03a → T01 Preflight（含会商）→ T01 → T06 → T02 → T09；A03b、A01/A02 另排；T04b 已在 W2。 | 已批准（2026-12-08）；A03a 已提交 PR #35；A03b 推迟 |
| R-029 | W1 会话收尾与 T01 前置批准 | 用户 2026-12-08 批准：①#28/#34/#32/#33/#35 已合并；CLAUDE.md 分阶段规则、`security-code-reviewer`（opus→`deepseek-v4-pro[1m]`）与 `permissions.deny` 已在 main；②T01 Preflight + 会商 ≤150k tokens、工具约 ≤30，80% 停下；会商只召 architect + security-code-reviewer（requirements-analyst 仅 US 歧义），只读、只找证据、不产生新决策；沉默/冲突/不确定/引用不一致即升级用户；Execute 前会商记录须经用户转外部专家评审；③T01 约束 1–10 与 Preflight 输出要求已写入任务包 T01 小节（引用 R-012/R-021/R-023/R-024/R-026/R-028，不重开讨论）；④A03b 触发条件为首个跨模块 `include_router`、agents 代码或 WS 路由之前（最早者）；T04b 推迟 W2 且先于 W2 admin PUT；⑤成本偏差已知并接受，继续既定顺序；⑥T01 及安全内核审查必须使用 security-code-reviewer，普通 code-reviewer 不得替代；⑦保留 WIP/备份分支至 T04b/A03b 合并。 | 已批准（2026-12-08）；T01 Preflight 待新会话 |
| R-030 | T01 会商裁决、T00a 拆分与 main_api 授权 | 用户 2026-12-08 裁决：①Q1（P0）：批准 `main_api.py` 最小改动——仅 auth router 挂载、R-029 约束 9 的 lifespan 追加、T00a `add_exception_handler` 注册（净增 ≤5 行）、保持 `test_lifespan_injection` 通过，其他不得改；A03b 仅豁免 T01 本次挂载，触发条件改为第二个 router、第一个 agents 代码或第一个 WS 路由（最早者），T01 新增 import 方向由 security-code-reviewer 人工核对。②Q2（P1）：以 phase2:2722 为准，任务包:316 修正；T01 测试只测 `/auth/me` 放行、其他现有路由 403；守卫 allow-list 单测含 `/auth/change-password`；change-password 完整路由测试留 T02。③Q3（P1）：失败登录用户名只记 `<redacted>`，不哈希（1–15 位纯数字熵低，HMAC 属新设计）；可记 request id、来源 IP、失败原因码；测试断言原用户名不出现且含 `<redacted>`；phase2:2840 悬空的 §5.3.5 引用由 architect v1.8 修正。④Q4（P1）：契约沉默，按用户裁决——仅在密码校验通过且 `status=active` 后更新 `last_login_at`，与登录事务同事务提交；密码错误、403 `USER_DISABLED`、`/auth/me` 均不更新；commit/rollback 落点 `api/deps.py`，异常 rollback、成功 commit，失败路径不得提交半写状态。⑤T00a：批准拆分并独立先做，main_api 仅 `add_exception_handler` 注册净增 ≤5 行，安全审查核对。⑥预算：155,542 tokens / 53 tools 接受为一次性超限，不构成先例；T00a/T01 各阶段重新计预算。⑦落盘：主 Agent docs PR 改 R-030、任务包、HANDOFF、PROGRESS；phase2:2840 与 Q4 规则由 architect 升 v1.8；phase2:2722 不改；两份 PR 合并前不进入 Execute。 | 已批准（2026-12-08）；docs PR 落盘中，phase2 v1.8 待 architect |
| R-031 | T00a 安全审查裁决（C-01） | 用户 2026-12-08 裁决：①minor 2：T00a `_request_id` 仅接受 `^[0-9a-f]{32}$`，非法/缺失/非字符串回退 `uuid.uuid4().hex`；补正/负测试；其他 T00a 范围不动。②major：Starlette `ServerErrorMiddleware` 发完 500 后重抛，uvicorn 记录完整 traceback，可能含异常消息/PII；转 OPS-W1-02（uvicorn/Starlette 异常日志脱敏），走 ops/ 分支 + security-code-reviewer 复审，必须在 T01 Execute 前合并关闭。③T01 前置：HTTPException / RequestValidationError 统一 handler（404/422 信封）；422 不得回显密码等原始 input；`details` 白名单/约定，禁止原样透传；日志断言测试；`create_app` 的 debug 守卫。④T00a PR 保持 open，不合并；OPS-W1-02 关闭 major 后才合并 T00a，然后才进入 T01。⑤T00a PR 引用 R-031。 | 已批准（2026-12-08）；T00a PR 待开，OPS-W1-02 待立 |
| R-032 | T01 前置拆分与 main_api 授权（R-031 落地） | 用户 2026-12-08 裁决（A）：①T01 拆 T01a（R-031 五项前置）→ T01b（login→`/auth/me` 主体）；T01a 目标 ≤150 行、硬上限 200；T01b 沿用 T01 diff ≤600。②T01a 允许 `api/middleware/**`、`main_api.py`（把 T00a 两行 `add_exception_handler` 重构为一行 `install_error_handlers(application)`，净 −1；`FastAPI(..., debug=False)` 同行 0 增）、`tests/unit/test_api_errors.py`/`test_error_handlers.py`；T01b 仅 auth router import+include（+2）。T00a+T01a+T01b main_api 净增合计 ≤5。③R-031 五项前置写入 T01a：HTTPException / RequestValidationError → ApiError（404/422 信封）；422 不回显密码等原始 input；details 白名单 `field/reason/retry_after`，值限 str/int/bool/None，禁止嵌套/原始输入；日志断言；`create_app` 的 debug=False 守卫。④顺序 T01a 合并后才做 T01b；本轮确认覆盖 T01b Execute，不再重复确认。 | 已批准（2026-12-08）；docs PR 待合并；T01a 待 Execute |
| R-033 | T06 接线授权与可信代理契约 | 用户 2026-12-09 裁决（A）：①一次性扩 T06 允许 `api/v1/auth.py`，仅 import + 在 login 的 DB/Argon2 前调用限流器，≤6 行，不得改登录业务逻辑。②代理契约：API 只读 `X-Real-IP`，忽略 `X-Forwarded-For`；Nginx（web）必须覆写 `X-Real-IP: $remote_addr`，API 不对外发布；缺失/非法头按 `unknown` 单桶，不退回客户端可控头；Nginx 实际配置为部署前 ops 前置；phase2 代理/信任边界入下一升版批次。③Q3 维持 429 `RATE_LIMITED` + `Retry-After`，经 errors.py 透传，不加新错误码。④T06 diff ≤260 一次性（估算 251），不构成先例；80% 停点报告一次，主 Agent 校验后继续。⑤T06 合并后 T02，T09 最后；T01c 小修排 T02 前。 | 已批准（2026-12-09）；T06 Execute 进行中 |
| R-034 | T01/T06/T01c 安全评审收口与 T02/T06b 授权（D1–D5） | 用户 2026-12-09 打包授权：①（D1）批准 T01d：F1 两处改 `Depends(get_db_session, scope="function")`（`api/v1/auth.py:37`、`api/deps.py:41`），补 commit 抛错时 500 且响应无 `access_token` 测试；F10 补 8 类负向测试（错误签名、篡改 payload、缺 exp/sub/role、空 sub、role 非字符串、已删除用户、缺 Authorization、坏密钥 lifespan）；允许 `api/deps.py`、`api/v1/auth.py`（仅依赖写法）、`tests/unit/test_auth_jwt.py`、`tests/integration/test_auth_api.py`，不动 main_api/middleware/其他路由；预算 ≤150（Preflight 估算 82，80% 停点 120）；security-code-reviewer 无 blocker/major 后才开 T02。②（D2，部分取代 R-023③ 的残余风险接受）Q4 选 A：JWT 增 `pwd` claim = HMAC-SHA256(CYBERLAB_JWT_KEY, password_hash) 前 16 hex；local 用户每请求与 DB `password_hash` 比较，缺失/不匹配返回 401 `UNAUTHENTICATED`，不新增错误码；OIDC 用户 `password_hash` 为空则跳过；T02 改密成功后旧 token 立即失效，`PasswordChangeResponse` 不发新 token，客户端重新登录；architect 先升 phase2 §0.1 claims/§5.14 再进 T02 代码。③（D3）选 A：T02 先做；T06b 排 T02 后、T09/学生部署前，内容：Argon2 线程池 + 有界 Semaphore、per-IP 聚合桶、per-IP key 上限替代全局 fail-closed、sweep 每窗口最多一次、补恢复测试；涉 phase2 限流语义，architect 升版后才进 T06b 代码；F4 不在代码轮解决，ops 须交付 Nginx 配置（`proxy_set_header X-Real-IP $remote_addr`）、补 `docker/api.Dockerfile` 与 `docker/web.Dockerfile`、冒烟测试断言限流日志 IP 非 `unknown`、API 无宿主机端口且不对外发布。④（D4）选 (i)：change-password 限流 key `("change-password", user_id)`（用户全局），复用 `rate_limit.login_per_minute`/`window_seconds`（5/60），不新增配置键；在旧密码 Argon2 校验前限流；补 429 `RATE_LIMITED`+`Retry-After`、旧密码错误、换 IP 不能绕过测试；允许文件增 `api/middleware/rate_limit.py`；T02 预算 ≤300，增补后 Preflight 重估，超 300 拆 T02a/T02b，不得先写后拆。⑤（D5）F5→T09/CSV 导入前必修；F9→部署检查清单（`openssl rand -base64 48`）；F14→下一个新路由前；F6/F7/F8/F12 后续小修；F11→W2 配置写入前；F13 登记残余风险；T01 PASS 不变，T06 维持 CONDITIONAL，未列项不得计入验收。⑥执行顺序：A docs（T01d 任务包、本条、PROGRESS 补 T06/T01c）→ B T01d → C T02（phase2 升版后）→ D T06b → E F4 gate 关闭前 auth 不得部署学生环境。⑦（2026-12-09，T02 Preflight P0-1 追加批准）T02 允许修改 `backend/tests/unit/test_auth_jwt.py`、`backend/tests/integration/test_auth_api.py`，仅限 `pwd` claim 相关（claims 集合 4→5、8 处 `create_access_token` 调用补 `password_hash`、同步断言）；不得删除/弱化既有测试或改审计期望（契约变更，非放宽验收）；另批准 P2-1 空 `password_hash` 改密 401 `INVALID_CREDENTIALS`、P2-2 有效下限 max(8, `auth.password_min_length`)/上限 128；T02 预算 290/300、80% 停点 240，执行 T02 已授权。 | 已批准（2026-12-09）；T01d #51、phase2 v1.9 #53、T02 任务包 #54 已合并 |
| R-035 | T06b 前置、限流常量与 T02 偏差例外 | 用户 2026-12-09 裁决：①批准 T06b 前置：architect 升 phase2 v1.10 §5.11（F2 Argon2 线程池 + 有界 Semaphore、per-IP 聚合桶在 (username, ip) 之前；F3 per-IP key 上限替代全局 fail-closed、sweep 每窗口最多一次、窗口滚动恢复；F12 IP 规范化去 zone/IPv4-mapped；F4 仍为部署 gate，T06 维持 CONDITIONAL；F13 登记残余风险不改计数口径）。②常量：`LOGIN_AGGREGATE_PER_IP_PER_WINDOW=60`、`RATE_LIMIT_MAX_KEYS_PER_IP=64`、`ARGON2_MAX_CONCURRENCY=4`；达 key 上限只拒该 IP 新 key，不淘汰活跃桶；均为模块常量，不新增配置键（41 键不变）。③T06b 允许 `api/v1/auth.py`、`domain/auth/password.py`、`api/middleware/rate_limit.py` 与对应 unit/integration/contract 测试；禁改登录语义、错误码、JWT、DB、配置键、Nginx/Dockerfile；预算 300（估算 294）、80% 停点 240；实际 >300 或超估算 10% 先拆 T06b1（F2）/T06b2（F3+F12）。④T02 越过 80% 停点（240）交付 299/300 记为一次性例外，不构成先例；T06b 到 240 必须停下报告。⑤docs PR 合并后才进 T06b Preflight；T06b 完成后停止，不自动进 T09；F4 关闭前不得把 T06 写成 PASS。 | 已批准（2026-12-09）；docs PR 落盘中 |
| R-036 | T09 bootstrap 预算与实现细则 | 用户 2026-12-09 裁决：①T09 预算由 ≤150 调整为 ≤180（Preflight 估算 170），80% 停点 144，不拆 T09a/T09b；超 180 或超估算 10% 先停下拆分。②密码 env 变量名 `CYBERLAB_BOOTSTRAP_ADMIN_PASSWORD`，仅 CLI 读取，不进 ConfigService，不在 `.env.example` 写值；来源优先级 env > 交互 `getpass` > 非 TTY stdin；不得经 argv。③`display_name` 默认等于 username，不新增 CLI 参数。④用户名已存在一律输出 `USER_EXISTS` 并非零退出（不区分原角色），不覆盖。⑤允许 `create_admin.py` 内最小实现 `usr_<26 位 Crockford Base32 ULID>`，不新增依赖/工具文件/`__init__.py`；可加 `test_user_id_format`。⑥DB 角色 `cyberlab_api` + `SessionFactory`，不得用 `cyberlab_migrate`；复用 `domain/auth/password.hash_password`；`role=admin`、`must_change_password=true`。⑦允许文件仍仅 `create_admin.py` 与 `test_create_admin_tool.py`。 | 已批准（2026-12-09）；docs PR 落盘中 |
| R-037 | A01/A02 审计增强与 audit-maintainer 一次性映射 | 用户 2026-12-09 裁决：①`audit-maintainer` 未注册为可派子代理，授权 general-purpose 子代理按该角色执行 A01/A02 的一次性映射，不构成长期映射。②A01：C-19 增 `set(§5.13) == set(§2.3.2)`，缺键/多键均 FAIL；自测 match/mismatch/only-missing/only-extra。③A02：C-18 逐单元格权限集比对（R/W/R+W/RW/-/DDL），缺失/多余/未知角色（含 PUBLIC）/未知表/不可解析均 FAIL；severity 按 governance §5.6/§8.3——仅纯缺授权 P1，其余 P0。④允许文件仅 `scripts/contract_audit.py`、`backend/tests/contract/**`；预算 180、80% 停点 144；实际 133。⑤残余：`#` 注释未剔除、FAIL file:line 为拼接 mig_text 全局行号、矩阵 25 行强制未做，留下一 audit 任务。⑥执行后先由 code-reviewer 审查，不派 security-code-reviewer（无安全边界变化）。 | 已批准（2026-12-09）；PR #64 已合并 |
| R-038 | OPS-W1-01 整改授权与 F4 状态 | 用户 2026-12-09 裁决：①首轮审查打回（code-reviewer 3 major：M1 `/range/`、`/ws/` 上游错误；M2 access_log 泄露 ticket；M3 角色口令注入仅在 smoke；security 1 major：S1 worker 未接 entrypoint/ROLE）。选方案 1：预算放宽至 330、80% 停点 264；超 330 或超估算 10% 停下再拆。②整改范围：M1 `/range/` 与 `/ws/` 均指 `range_proxy:8080`（变量/resolver，未启动不阻塞 Nginx）；M2 脱敏 log_format 或关闭 WS/range access_log，保留方法/URI/状态码，smoke 断言无 ticket；M3 新增一次性 `docker/ops-init-roles.sh`（secrets→5 角色 ALTER ROLE，`umask 077`、口令不走 argv、不打印），migrate/api 依赖其完成；S1 worker/sandbox_manager/range_proxy/llm_gateway 进 W3 profile 或明确失败，默认 W1 仅 postgres/roles/migrate/api/web，不得回退 localhost DSN 重启，不越界补业务代码。③指定 minor：`.gitattributes` LF、`.dockerignore` 排除 tests/缓存/secrets、smoke `umask 077` 与口令不走 argv、直连 8000 失败、Nginx 透传 Host、SSE 关 `proxy_buffering`；digest 钉死留后续 ops 任务。④验证：重跑 build/up（默认 W1）、`/healthz`、经 web 登录限流 `ip!=unknown`、轮换 X-Real-IP 仍 429、直连 api 失败、日志无 ticket；真实退出码。⑤code-reviewer + security-code-reviewer 复审，blocker/major 清零才合并。⑥F4 可在合并+证据验收+R-038+残余注明后关闭；T06 仍 CONDITIONAL，auth 不得部署，直到用户明确授权；不进入 W2。 | 已批准（2026-12-09）；docs PR 落盘中 |
| R-039 | W0/W1 冻结、W4 backlog 与 W1 收尾 | 用户 2026-12-09 裁决：①W0/W1 冻结：今后仅允许追加式变更（新增迁移/事件类型/路由/测试/配置键）；不得删除或重写已有契约、表、路由、测试语义；新需求若需修改已有 W0/W1 语义，停止上报，走 phase2 升版与用户裁决。②管理员“所有学员行动轨迹/攻击路线/真实攻击溯源”暂不实现，登记为 W4 后 backlog；不写 phase2、不写接口、不加事件字段、不改前端；后续实现只追加，不删减 W0/W1。③W1 收尾残余：A04 审计 2 minor（`#` 注释未剔除、file:line 拼接行号）、T09 TTY/stdin/异常无密码测试缺口、OPS `error_log crit` 可观测性、镜像 digest 未钉、w3 worker entrypoint/ROLE 接线、api uvicorn access log 查询参数、Host 透传。④T06 仍 CONDITIONAL，不得写 PASS；auth 不得部署。⑤W1 打 tag `w1-complete`；HANDOFF/PROGRESS 更新；不进入 W2。 | 已批准（2026-12-09）；docs PR 落盘中 |
| R-040 | W3-SEC-PRE 草案接收与会话收尾 | 用户 2026-12-09 裁决：①**已批准（docs-only）**：接收桌面 `CyberLab_W3_SECURITY_HANDOFF.md`（v0.1 draft），压缩为 `docs/tasks/W3-SEC-PRE-task-package.md`（220 行）；不实现、不改 phase2/W0/W1、不授权代码。②**待批准**：源文件第 7 节 10 项（运行时选型、校园网授权/条款、管理员可见范围、命令记录级别/留存、轨迹与告警留存/导出/删除、真实攻击定义、并发目标/硬件、IDS/流量审计、W3/W4 分界、是否转正式任务包/phase2 升版）。③**已确认残余**：W1 残余见 R-039（A04、T09 测试缺口、OPS `error_log crit`/digest/w3 接线、F4 拓扑限定、T06 CONDITIONAL）；W4 backlog（行动轨迹/攻击路线/溯源）仍不实现。④收尾：删除根目录过期 Demo 架构/API 草案 md；HANDOFF 重写；T06 不写 PASS；未进入 W2。 | 已批准（2026-12-09）；docs PR 落盘中 |
| R-041 | Codex AGENTS.md 准备与两文件同步规则 | 用户 2026-12-09 指令：①新增根目录 `AGENTS.md`（≤100 行）：A 从 CLAUDE.md 逐字复制工具无关共用规则；B 映射 Codex——子代理 = 用户手动开启的独立会话、当前会话不可自行调用，hooks/.claude/settings.json/斜杠命令不适用，依赖这些机制时停止并报告 BLOCKED；C 角色指令保留在 `.claude/agents/*.md`，按普通 Markdown 读正文、忽略头部配置字段，不复制、不建 `.codex/`。②同步规则：修改共用规则时 AGENTS.md 与 CLAUDE.md 必须在同一 PR 同步修改；本次仅 AGENTS.md 落盘，CLAUDE.md 对应行由用户决定是否另开 PR。③不改代码/契约/tag，不读写 `~/.codex` 及个人配置；ops 分支单独 PR，用户审阅后手动合并。影响文件：`AGENTS.md`（新增）、本日志。 | 待批准（2026-12-09）；PR 待用户审阅合并 |
| R-042 | Codex 仓库角色与实际调用 | 用户批准保留 `.codex/agents/` 全部角色定义，替代 R-041 的 Codex 专用限制。已通过运行时的子代理启动工具 `collaboration.spawn_agent`，使用 `agent_type=code-reviewer` 启动独立角色，返回 `/root/role_validation`。任务仅为核验注入的角色正文，子代理未读文件或执行审查，返回的「依赖授权」条目及「发现列表」标题与 `.codex/agents/code-reviewer.toml` 第 34、45 行一致。协调会话须如实记录实际角色、标识、任务和结果，所需角色无法实际启动时报告 BLOCKED。影响文件：`AGENTS.md` B/C、本日志、六个仓库角色 TOML。 | 用户已批准；只读调用验证通过；文档 PR 待合并 |
| R-043 | W1-T02b 并发改密修复 | 用户批准追加按已验证密码哈希进行条件更新的仓储方法，保留原方法。更新失败复用 401 `INVALID_CREDENTIALS`，补并发和过期哈希的负向测试。影响文件、预算和门禁见 `docs/tasks/W1-T02b-task-package.md`。文档 PR 合并后方可启动 builder；W2 继续暂停。追加裁决（2026-12-09，用户批准）：完整后端门禁发现旧单测替身缺少新方法。一次性允许在 backend/tests/unit/test_change_password.py 的 _Repo 中追加 update_password_hash_if_current，返回 True，保留成功数量和 Argon2 并发上限断言。预计增 5 行，累计约 92 行，96 行停点和 120 行上限不变。 | 用户已批准方案及测试替身例外 |
| R-044 | W2 入口、任务顺序与 P0 裁决草案 | W2 入口须同时满足任务包与 R-044 的文档 PR 已合并、T04b Preflight 已获用户批准；文档批准并合并后才启动只读 Preflight，Execute 另待授权。顺序 T04b → T03 → admin/users → classes → CSV → weights/quotas；T04b 先于 admin 配置 PUT 与 `system.config_updated` 发射，T03 业务事务内先写 `events`、提交后通知。事件游标 A（写端排序）或 B（可恢复迟提交的重放）、T03 上限 400→500、通用配置 GET/PUT 是否列为 W2 末尾阶段，以及 41 键、用户管理审计、权重选版与 quotas 写入细则均待用户裁决。依据 R-024/R-026/R-028/R-039 与 phase2 §3.7/§5.4/§5.13。影响文件：[W2 任务包及 P0 裁决包](tasks/W2-task-package.md)、本日志、PROGRESS；phase2 另待批准升版。W0/W1 只追加，T06 仍 `CONDITIONAL`，auth 不部署。 | 草案（2026-12-10）；裁决人：用户；待批准 |

> **R-044 追加裁决（2026-12-10，用户批准 P0-1）**：选择 A，由写入端保证事件取号与提交顺序。保留 `events.seq`、`seq > cursor` 和整数 `Last-Event-ID` 的 `seq` 含义，保留回滚空洞。此条更新 W2 任务包 §4 中 P0-1 的待选状态。
>
> **全量写入者切换**：盘点 API、worker、sandbox manager 及任何实际写入 `events` 的脚本、迁移和运维入口。所有写入路径须在首次取号或插入前获取同一事务级锁，持有至提交或回滚，禁止预取、绕行或混跑未受约束的写入者。切换前确认旧写入者停止接流且在途事务已结束，或验证已有等效约束覆盖。业务事务内先落库、提交后通知，通知作为唤醒，查询与轮询以数据库为准。
>
> **验收条件**：用独立连接阻塞低 `seq` 写入者的提交，证明第二写入者在锁释放前无法取号并提交，释放后两条事件可依序读取。覆盖回滚空洞、无回滚通知、提交后通知遗漏或乱序、1 秒轮询补读、重启重连、旧整数 `Last-Event-ID` 续读和 SSE 可见性过滤，验证 T04b 热加载不会漏掉已提交的配置更新。记录各写入角色的覆盖证据及串行锁等待对吞吐、尾延迟的影响。
>
> **门槛**：P0-1 方案已选定，仍待 phase2 固化及相关任务范围与验收预算核准。PR #79 保持 Draft，T04b Preflight 和 Execute 尚未获准，R-044 其余事项仍待裁决。

> **R-044 追加裁决（2026-12-10，用户批准 P0-2）**：选择 A，先补齐并提交审批 41 键的 JSON 类型、取值范围及边界、键内约束和跨键约束。保留现有种子值与生效语义，沿用非法值返回 `422 INVALID_CONFIG_VALUE` 且不落库的契约。此条更新 W2 任务包 §4 中 P0-2 的待选状态。
>
> **范围与门槛**：通用 `GET /admin/system-config` 和 `PUT /admin/system-config/{config_key}` 是否纳入 W2 仍由 P0-6 裁决；批准先补齐规范不等于批准接口排期或实现。完整键表待拟定、审阅和另行固化，当前提交仅记录裁决。

> **R-044 追加裁决（2026-12-10，用户批准 P0-3）**：选择 A，复用 EventBus 和 `events`，追加用户创建、禁用及改角色的审计事件。业务变更与审计记录在同一数据库事务内落库，任一写入失败则一起回滚且不通知，提交后才通知。事件写入遵循 P0-1 的统一顺序保证。此条更新 W2 任务包 §4 中 P0-3 的待选状态。
>
> **读取与敏感信息**：审计事件采用管理员可见性，服务端按已授权读取范围过滤，教师、学生和未认证主体不得读取，也不得通过 SSE 或通用事件查询绕过。事件字段采用最小允许清单，排除初始或现用密码、密码哈希、token、密钥、原始请求体和与审计无关的个人数据。具体事件类型、字段和读取入口待 phase2 另行固化；验收须覆盖三类成功变更、失败回滚无通知、非管理员读取拒绝及敏感字段不落库。

> **R-044 追加裁决（2026-12-10，用户批准 P0-4）**：选择 A，按读取时点选取已生效且对该次读取可见的版本。班级存在符合条件的权重时优先使用班级权重，否则回退全局。既有 `evaluations.weights_snapshot` 原样保留，后续选版不回写既有评估。此条更新 W2 任务包 §4 中 P0-4 的待选状态。
>
> **拟固化的选版口径**：`effective_from=null` 表示立即生效，以该版本 `created_at` 为排序用的生效时间，提交可见后才可被选中。同一作用域内优先选择不晚于读取时点的最新生效时间，同一生效时间按 `version` 降序，再以 `created_at`、`weight_config_id` 降序确定唯一结果。一次选版固定同一读取时点和数据库快照，对班级与全局候选使用同一快照；并发提交仅在后续可见它的快照参与选版。该口径与现行 `is_active` 的衔接待 phase2 另行固化，须保留每个作用域至多一条 `active` 的约束。验收覆盖未来版本生效前后、空值、同时间并列、并发提交和历史快照不变。

> **R-044 追加裁决（2026-12-10，用户批准 P0-5）**：选择 A。`PUT /admin/quotas` 对多键整批校验，并在同一事务内写入。任一相关键的版本自读取后发生变化，整批返回 `409`；值违反校验规则时返回 `422`。任一写入失败则整批回滚，回滚不通知，成功写入仅在提交后通知。此条更新 W2 任务包 §4 中 P0-5 的待选状态。
>
> **共享版本校验与验收**：quotas PUT 与通用配置 PUT 必须共用受影响键的版本校验和更新规则，任一入口成功改动相关键后，另一入口基于旧版本提交须被拒绝。版本的读取、传递、比较与更新规则，以及通知粒度待 phase2 另行固化。验收覆盖并发重叠键冲突、两入口互相使旧版本失效、非法值整批无写入、事务回滚无部分落库且无通知。通用配置 GET/PUT 是否纳入 W2 仍待 P0-6 裁决。
> - **R-044 追加裁决（2026-12-10，用户批准 P0-6）**：选择 A，通用 `GET /admin/system-config` 与 `PUT /admin/system-config/{config_key}` 纳入 W2 末尾独立阶段，位于 weights/quotas 之后。执行前须完成 T04b 与 T03，并固化 P0-2 的 41 键校验表和 P0-5 的共享版本规则。此条更新 W2 任务包 §4 中 P0-6 的待选状态。P0-1 至 P0-6 已选定，契约仍待固化，后续预算裁决：用户批准 T03 选 A，总上限由 400 提高至 500 行，80% 停点 400 行；阶段 A 上限/停点 275/220 行，阶段 B 225/180 行。388 行是草案估算，P0-1 契约固化后须重估并核对停点。PR #79 保持 Draft；文档合并及 T04b Preflight 批准的 W2 入口门槛继续适用，Execute 另待授权。

> **R-029 已确认残余风险（已接受，非新决策）**：ConfigService 尚无热加载，W1 内配置变更需重启（T04b W2 必修）；`_connect` 在 `set_type_codec` 失败时连接对象泄漏（不含凭据/配置值，T04b 必修）；改密后旧 JWT 至 exp 前仍有效（B-08 已接受；该改密场景已由 R-034 D2 取代）；C-01 因 §3.3 有 83 条未实现路由仍 NI；C-02 因无前端为 NI；A03a 的 4 个 minor 解析边界留 A03b。

> **T-001 会商闭环与遗留项处置（2026-12-05 用户批准"以上全部确认"）**：Q1 关闭（覆盖率门禁随测试文件落地同步启用，不得延迟 W1）；Q2 升级裁决后按方案 A 执行（R-008）；遗留-1 自测计数口径按实测 39 单元（38 run_case + 1 全局断言）回填，不补第 39 个 run_case 夹具；遗留-2/3（C-04 WS/range 归一化、C-08 生成物顶层类型策略）确认 W3 生成器落地前以 `audit/*` PR 完成，不阻塞 W0/W1；遗留-4 §8.6 对象数 619→678 已加注，正式重算另立 audit 任务。

> 裁决原文见主对话 2026-12-05；执行顺序约束：涉及契约的必须先出补丁草案（diff 形式）经用户审阅确认后才写入 phase2；写入之前不得据此写任何业务代码。

> **执行状态更新（2026-12-05 晚，审议通过后）**：
> - R-002：锁文件已生成（backend/requirements.txt 33 行全量 ==、requirements-dev.txt = -r + 12 行 dev-only，Python 3.12.16 容器、pip check 通过）；CI Actions SHA 已固定；C-27 已 PASS（45 依赖合规且全量锁定）。待用户复核 SHA 出处（PR 描述附）。
> - R-003(乙)：audit 脚本已实现 datetime↔ISO-8601 UTC string 与 Any↔unknown/dict[str,Any]↔Record 等价规则（正反 11 夹具），自测 39/39 通过。
> - R-006：CI 已改（PR/main dev、v* tag release）。
> - 待 architect 落盘：phase2 v1.3.2（R-001/R-003 甲/R-005）与 governance v1.3（R-002/R-006/D6）。

> **R 批次闭环确认（2026-12-05 晚）**：phase2 v1.3.2 已落盘（R-001 去重、R-003 甲类 6 条、R-005 参数名、§4.6 台账码注释）；governance v1.3 已落盘（R-002/R-006/D6/§8.6 计数）；audit 脚本 v2.2（乙类规则 + 39 自测夹具 + 传递依赖登记）；锁文件生成完成。**实测：`--self-test` 39/39 exit 0；`--mode dev` 12 PASS / 0 FAIL / 16 NI，exit 0**。C-06 按 D6 口径为 NI（G-03，待 R-004 补齐响应模型后转 PASS）；16 项 NI 均为骨架期待项。G-02/G-05/G-08/G-09 闭环；G-03 待 R-004；Actions SHA 待用户复核。

> **R-004 闭环确认（2026-12-05 晚）**：architect 完成 R-004 方案设计但受工具限制无法写盘（300KB 文件仅 Write 无 Edit）；主 Claude 持既有授权（v1.3.2 先例）用 Edit 落盘：phase2 升 v1.4（§0.4 变更摘要、§3.5 新增 59 个显式模型合计 101 类、§3.5 尾注、§5.18 OpenAPI 生成与前端类型锁定、版本引用更新）、governance 升 v1.4（§3.3/§6.1/§6.2/§6.6/§8.3/§8.5/§8.6/§8.8/§9 回填）。**实测：`--self-test` exit 0（39 单元：38 run_case + 1 全局断言）；`--mode dev` 13 PASS / 0 FAIL / 15 NI，exit 0；C-06 PASS（94 对模型字段一致）**。G-03 闭环；C-04 待 W3 openapi.json、C-07 待 backend 模型、C-08 待 schema.gen.ts，三者仍 NI，不得宣称 PASS；release 门槛未达。防幻觉校验发现的 4 项遗留已经用户批准处置（见上"T-001 会商闭环与遗留项处置"）。

> **R-002/流程-3 闭环确认（2026-12-05 用户回报）**：流程-3 分支保护手动配置（governance §6.3 11 步）已完成并通过；R-002 的 CI Actions 固定 SHA 出处（checkout v4 / setup-python v5，GitHub API refs/tags）经用户复核通过。R-002 全项闭环；R-007 负向验证设计已出（见主对话），待执行。

> **W1 契约缺口裁决（2026-12-06 用户批准 R-012/R-013/R-014）**：三项均按方案 A 批准，附条件详见上表。执行约束：①architect 先出 phase2 v1.5 补丁 **diff** 供用户确认，确认前不得落盘、不得据此写业务代码；②落盘后重跑 `contract_audit.py --self-test` 与 `--mode dev`，C-12/C-14 须贴 SUMMARY；③R-013 的 §5.13 41 键表与 §2.3.2 种子键集完全一致，C-19 扩展（校验 §5.13 表）另立 audit 任务；④R-014 的 C-18"少授权"检测另立 audit 任务，完成前 C-18 PASS 仅表述为"无多授权"；⑤W1 任务包最终范围：auth 三路由（login 含进程内滑动窗口限流 5/min/用户名+IP、429 必须 Retry-After）+ ConfigService 读路径（含 LISTEN 热加载）+ repositories + events（types/store/bus）+ 0003_grants；admin/system-config GET/PUT 与 ConfigService update/emit 后置 W2（P1-1 会商结论，用户未反对）。主 Claude 提醒已记录：错误码无 TS/Pydantic 枚举载体，以 §3.2 为唯一登记源；§5.13 来源列用章节引用而非行号。

> **R-012/R-013/R-014 落盘确认（2026-12-06）**：用户确认补丁 diff 及四项处置（①按 diff 落盘；②phase1:4 版本引用同步为 v1.5；③错误码以 §3.2 为唯一登记源，`ApiErrorBody.code` 保持 string；④C-19 扩展与 C-18"少授权"两个 audit 任务于落盘后立）。phase2 升 v1.5（§0 头部、§0.5 变更摘要、§2.3.3、§2.6、§3.2、§3.3、§3.5 尾注、§5.13、§5.18、文末基线声明），phase1 US-001 与头部版本引用回写。**实测：`--self-test` exit 0（39 单元）；`--mode dev` 13 PASS / 0 FAIL / 15 NI，exit 0；C-12 PASS（30 错误码）、C-14 PASS（58 错误码）、C-19 PASS（41 键双向一致）**。C-18 仍 NI（`NO_GRANT_MIGRATION`），须 W1 交付 0003_grants；C-04/C-07/C-08 仍 NI（W3 产物）。

> **R-044 P0-1 补充裁决（2026-12-10，用户已批准）**：T03 A2-1 的共享写入入口在取号前校验登记的必填载荷字段和已提供的非空值类型。可空字段可省略或显式为 null。可见性仅拒绝将 `policy.masked` 保存为 `student`。依据 phase2 §2.5、§3.7–§3.8，固化于 phase2 v1.14；影响 PR #86 的写入校验和集成测试。本次修复获准跨过 A2 144 行和阶段 A 220 行停点，A2 180 行硬上限及其余预算保持，A2-2 另待授权。

> **R-044 P0-1 预算与验收补充裁决（2026-12-10，用户已批准）**：以 `289944b` 为基线，A2-1 已用 178 行，A2-2 单列 60 行上限、48 行停点，拆为 a 提交后通知与 b 故障验收。两段分别核对差分，合计估算 44–47 行，计入 T03 的累计 500 行上限和 400 行停点。最小验收覆盖提交后实际通知、业务回滚或提交未知时不通知且不自动重放，以及通知提交未确认返回 `missed` 且持久记录各一份。两段共用同一 Draft PR，迭代仅跑定向用例与差分检查，最终提交由 CI 跑一轮全量门禁。详见 [W2 任务包 §2–§3](tasks/W2-task-package.md)。文档 PR 由用户手动合并，Execute 另待授权。

> **R-044 追加裁决（2026-12-10，用户批准 T03 B-01 至 B-04 均选 A）**：班级事件仅按 `events.session_id → sessions.class_id` 归属，空会话排除。教师限当前任教班，管理员可订阅任一现存班，查询均限定所订阅班级；学生退班后仍可读取本人既有 session。流内每批在同一短事务的一致快照中复核当前账号、凭据、数据库角色和订阅范围，并查询可见事件；发现禁用、凭据失效、角色变化或失去范围权限即结束当前流，重连按现有规则重新鉴权。无头时在授权后、首个 200 前读取已提交全局 `MAX(seq)`，空表取 0。游标只接受单个 1–19 位 ASCII 十进制值，范围 0 至 9223372036854775807，允许前导零；合法超前值继续按 `seq > cursor` 续读，重复头或非法值返回 400 `INVALID_LAST_EVENT_ID`。
>
> **落盘及执行状态**：phase2 v1.15 §3.2、§3.3、§3.7、§5.4 固化上述规则，保留真实库授权、撤权、水位、边界、漏或乱序通知及断线续读验收。B 225/180 与 T03 500/400 保持；T03 已用 307 行，余额 193 行不足以覆盖 B 的 273–325 行估算。Execute 继续 BLOCKED。文档 PR 由用户手动合并。

> **R-044 W2 顺序与预算追加裁决（2026-12-11，用户批准）**：T03 B 暂缓，83–92 行内部子段搁置。文档 PR 合并后仅 classes → CSV 按序开放独立只读 Preflight，其他任务顺序及 Execute 授权照旧。通用配置仍位于 W2 末尾，须完成 T04b 和完整 T03，并固化 P0-2 的 41 键校验表与 P0-5 的共享版本规则。
>
> T03 总上限 650 行，80% 停点 520 行。已用 307 行，余 343 行，距总停点 213 行。B 阶段仍为 225/180，完整估算 273–325 行，Execute 继续 BLOCKED。后续按 B1 范围、批次授权和游标水位（拟 132–158 行），B2 实时流、挂载及完整验收（拟 141–167 行）拆分并重估。保留 phase2 v1.15 全部验收。任一 PR 新增加删除最多 250 行，分 PR 后任务和阶段差分继续累计。低风险或生成物的放宽另行裁决。
>
> 迭代以定向检查为主，复用同一提交的测试与审查结论，完整验收由最终提交跑一轮全量门禁，各 PR 保留必要的合并门禁和安全、契约审查。

> **R-044 Classes 追加裁决（2026-12-11，用户已批准）**：C-01 至 C-04 选 A，C-05 选 B，C-06 至 C-09 选 A。受限角色访问外班或未知班统一 403，管理员查未知班及已授权班内未知成员 404。role_view 以数据库角色为准，错配或非法值 400。学生退班后从班级列表移除并失去班级详情权限，仍可读取本人既有 session。成员整批原子添加，复加保留首次加入时间，重复移除维持 204，归档班拒绝成员写入。
>
> Classes 暂缓持久同键重放。四条写路由通过鉴权和授权后，携任一 `Idempotency-Key` 返回 400 且无写入。PATCH 缺省保留，`term: null` 清空，`name/status: null` 拒绝。POST/PATCH 的非空 `term` 至多 32 个字符。管理员写入与 `class.admin_mutation` 审计同事务并同批启用，提交确认后通知，读取遵守管理员可见性规则。phase2 v1.16 记录完整规则和验收。
>
> W2 任务包记录读取、教师写入、管理员写入与审计三段，估算 192、207、120–134 行，各 PR 上限 250 行，累计估算 519–533 行。现行 325/260 仍适用，累计预算另议，Execute 保持 BLOCKED。新增许可限班级审计需要的事件注册、写入约束及事件计数测试，提交钩子如需扩展路径另批。

> **R-044 Classes 补充裁决（2026-12-11，用户已批准）**：Classes-01 选 A，建班 `term` 可省略或显式为 `null`，两种请求均写入 SQL NULL，响应为 `null`。非空值最多 32 个 Unicode 码点。TypeScript、Pydantic 与运行时 OpenAPI 的可选和可空约束以 phase2 v1.17 为准。
>
> Classes 累计上限 675 行，停点 540 行，单 PR 上限 250 行。保留读取、教师写入、管理员写入与事务审计同批启用的三段，预计累计 519–533 行。保留全部验收与已登记路径条件。文档由用户手动合并，Execute 另待授权。

> **R-044 Classes PR2 补充裁决（2026-12-12，用户已批准）**：B01 至 B04 均选 A。授权与幂等头检查后，归档班移除成员优先返回 409 CONFLICT，活跃班未知成员返回 404 NOT_FOUND。PATCH name 允许 1–128 个 Unicode 码点，省略保留，空串、超长和 null 返回 400 VALIDATION_ERROR。新建班级使用 cls_{ULID}，建班返回 201，批量添加成员恒返回 200。phase2 v1.18 记录规则与验收。
>
> PR 2a/2b 分立，逐文件复估分别为 137 / 149 行，计入 PR 1 实际 250 行后累计为 387 / 536 行。PR 3 原估 120–134 行，预计再增 4 行即触及累计 540 停点，按实际复核并另批续行。沿用单 PR 250 行、累计 675/540。保留全部验收，管理员写入及事务审计在 PR 3 同批启用。文档 PR 由用户手动合并，Execute 另待授权。

> **R-044 Classes 累计预算追加裁决（2026-12-12，用户已批准）**：以 `246cc2e` 为基线，已合并 461 行。累计硬上限 750 行，过程停点 600 行，单 PR 上限 250 行。到点核对实际差分、PR 3 余量与必要验收，确认仍能在上限内完成后按本次授权续行。共享写路由和管理员同事务审计仍在 PR 3 同批启用。PR 2b 和 PR 3 验收后集中交付手动合并。
>
> 低风险读路由、保持行为的重构和测试补充采用 Builder 与 Review。常规 API 细节沿用既有契约，影响客户端行为的实质歧义直接提交用户决定。沙箱隔离、鉴权、审计、跨班隔离和幂等写入按现有会商及必要验收执行。迭代只跑定向检查，复用相同提交的结果，最终提交跑必要全量门禁。目标为完成时间与 token 消耗各降低约 30%。

> **R-044 CSV 补充（2026-12-12，主会话依用户授权决定，待合并）** 依据 US-011、C-10 和一次性凭据约束，采用 phase2 v1.19 的班级授权、拒绝幂等头、实际成员变更审计及身份冲突行失败规则，不缓存密码或覆盖账号。原 209 行估算遗漏仓储与解析单测，追加这两项许可，改为解析 119 行与入库 207 行，累计 375/300，单 PR ≤250，验收见 W2 任务包。
>
> 常规契约细节和流程由主会话依授权处理，文档预算可适度上调并记录。涉及鉴权、审计、跨班隔离、幂等写入和沙箱仍保留专项核验。沿用人工合并。

> **R-044 W2 交付追加（用户批准）** #106 合入后恢复 T03 B1/B2，替代原阶段暂缓与 225/180，沿用 T03 650/520、单 PR 250。新增账号与配置恢复、E01 五条业务流程、E02 稳定性验收，按 W2 任务包末节执行。恢复接口先固化后实现。沿用治理 v1.5 默认表与人工合并。

> R-044 B2 审查补充（主会话依用户授权调整）：批间检查无法限制阻塞发送。为覆盖整个发送时限、取消清理及真实应用生命周期，T03 由 650/520 调至 675/540，B1 实际 162，B2 上限 206，单 PR 仍限 250。

> **R-044 US-017（主会话依用户授权，brief v0.4、phase2 v1.20）** 用户写入拒绝幂等头，锁后复核，实际变更与 user.admin_mutation 同事务，提交确认后通知。凭据只返回一次，禁止自重置与 OIDC 重置，保留禁用状态。以用户行串行化教师建班和改角色，防止相互撤权及并发改密覆盖。新增审计、并发和恢复验收拆为 U1–U4，预算见 W2 末节。

> R-044 U3 补充：恢复归档班前锁定并复核教师角色，冲突 409 无写。补并发验收后管理预算 550/440，单 PR 不变。

上接 R-044 P0-4（主会话按授权固化，phase2 v1.21）。按读取时点选版，存储 active 标识最新录入，读取按生效时间和版本确定，避免定时切换。新增管理员权重审计和并发验收，W2 任务包 WT1/WT2 累计 500/400。

> R-044 追加（2026-12-13 用户授权主会话）。固定切分导致反复对齐，改用治理末节 250 复核、500 上限及依赖批次一次对齐。W2 任务包补配置复杂度和闭环验收，HANDOFF 补 W3 迁移。配置写入未授权。

> R-044 配置写入解禁。用户要求按已提交的 41 键方案推进，v1.22 采用共享版本、管理员旧值归档和数据库来源限制。用户专项授权独立审计 PR 仅扩展版本验收，保留 0003 全部检查并为 0004 加同等验收。涉及 tests/contract/conftest.py 预计 22 行、test_matrix_db.py 预计 6 行，上限 60，停点 48。

> R-044 W 复估。根据 v1.22 §3.8.5 增加种子摘要与精确 JSON 编码，主会话按预算授权调整 W 为 480/384，保留单 PR 500 及验收门槛。

## R-045 · W3 会话尝试号并发分配（2026-12-14）

- 问题与证据。phase2 v1.22:939 的 MAX 聚合不能直接附带 FOR UPDATE，见 [PostgreSQL 16 锁定条款](https://www.postgresql.org/docs/16/sql-select.html#SQL-FOR-UPDATE-SHARE)。只锁既有尝试行无法覆盖首次创建，按作业加锁也无法保护跨作业的学生总配额。
- 决定。复用 C-15 已规定的学生级事务锁，先取锁，后以新语句复核活动数与尝试限制并按学生和作业分配尝试号，持锁至事务结束。保留唯一索引、409 冲突回滚、429 配额拒绝与原消耗规则。
- 影响。仅 docs/phase2-architecture.md v1.22.1 与本记录，估增删 22+6 行，预算 50，40 停。审查同作业首次并发、跨作业最后一席及冲突回滚。无迁移、无新增接口、不改变 R-040 状态。
- 裁决人及状态。用户授权常规技术自主决定，Codex 主会话按治理 §2.6 确认，architect 固化。随契约 PR 合入生效，业务实现及并发实测另验。

## R-046 · W3 业务与安全边界（2026-12-14）

用户批准 [W3 规划](tasks/W3-plan.md) 中 R-040 的五组建议。基线 42ede78，R-045 已合入。按原草案 §7 编号记录。
- 10、9。先做教师布置、学生准入与真实配额。授权 00–04、07–09 及 05/06 既有回收与脱敏的契约设计。跨用户紧停保留上线风险，轨迹、教师新入口及实时告警后置。
- 1。只做运行时 ADR，暂不接受 runc 共享内核用于学生环境，不预选其他运行时。T06 仍 CONDITIONAL，auth 不部署，拓扑变化重验 F4。
- 2、6、8。隔离合成环境，禁止接入真实目标。不启用 IDS 或流量采集。平台内、外部与未知来源分开处理，不自动处罚。
- 3、4、5。管理员权限不扩大，不采命令、击键或请求内容，不开放轨迹导出。学校未确定授权、留存和删除前不启动新增采集。
- 7。50 仅为参考负载，容量承诺待指定硬件、负载和实测。保留现有配额语义。
- 影响 W3 任务包、运行时 ADR 及后续 phase2。批准范围不等于批准草案的表、事件、路由、键或部署。常规技术与预算由主会话决定，CI 后批量交用户手合。

## R-047 · 作业、场景与日志会话准入（2026-12-14）

裁决人及依据。用户本人手动合并决策专用 [#133](https://github.com/zhanghangjie/cyberlab-agents/pull/133)，904d339。采纳 [D1–D4](tasks/W3-admission-decision.md) 全部建议，替代该提案的待定状态。R-046 的隔离与部署限制不变。

| 问题 | 决定与理由 |
|---|---|
| D1 首次布置与草稿披露 | 教师可选全部已发布场景，本班作业全状态可读。学生仅正常班有效成员在开放期读激活作业与已发布场景公开部分。禁止借详情或筛选绕过。管理员无作业列表资格 |
| D2 次数冲突 | 遵守 brief Q-14，新建与修改上限 3，默认 3。保留旧物理约束，异常旧值先报告，不自动改数据。允许草稿、激活、关闭与延期重开 |
| D3 写入追溯 | 授权后拒绝作业幂等头，避免错误重放。变更与最小管理员审计共同提交，提交后通知 |
| D4 请求重试与占额 | 采用按学生唯一的持久请求摘要，避免重复分配。授权后同键同作业回读，异作业冲突。尝试失败释放、编号不复用。日志直接激活，仅发启动事件 |

影响 phase2 v1.23、W3 准入任务包及后续实现和独立迁移。未迁移前不启用依赖新列的入口。

## R-048 · W3 专项验收（2026-12-14）

用户本人手动合并 [#136](https://github.com/zhanghangjie/cyberlab-agents/pull/136)，865e9d5。[专项授权](tasks/W3-admission-audit-scope.md) 生效。#137 合入 e7b6441，按 v1.23 实施。仅本次指定 Codex 主会话维护 C-16 与两个契约测试文件，不改变角色注册和其他保护边界。
- D3 按保留原 52 项集合与配置修订、另验新增事件的方式扩展。builder 只在批准的业务与测试范围写入。
- D4 先独立审计 PR，再独立迁移与 ORM，最后独立同步物理基线。保留 0003、0004 的权限及历史验证，0005 增量须在真实 PostgreSQL 验证。不得因组合树验证完成就提前开放入口。
- 不采用直接上调事件总数、放宽迁移版本或让业务 PR 自改审计脚本的方案。影响范围及审查要求以专项授权清单为限。

## R-049 · 日志会话分期开放（2026-12-14）

用户本人手动合并 [#144](https://github.com/zhanghangjie/cyberlab-agents/pull/144)，c9b1bbb。采纳 [D5 建议](tasks/W3-session-rollout-decision.md)。B4、0005 已分别合入 c653fc2、f0c01d6。基线 77fffdc。

- 问题与决定。日志分析无需容器，与 Web 共用创建入口。选择先在隔离合成测试环境接通日志创建。Web 新建待沙箱验收，不用模拟成功或启动失败替代。
- 已授权请求先查重。同键异作业 409，同键同作业重验权限与关联后仅回读原会话当前视图。分期重放不选择历史任务，保留可空响应字段。Web 未命中时先于次数和配额检查返回 503 SCENARIO_UNAVAILABLE，不写入、不通知、不调度、不自动重试。
- 影响 phase2 v1.24、会话准入与 HTTP 负测。沿用 R-046 的隔离和部署限制。恢复真实 Web 创建仍需既有隔离、兼容、回收及独立审查证据。

## R-050 · 教师核实学生会话（2026-12-14）

用户本人手动合并 [#149](https://github.com/zhanghangjie/cyberlab-agents/pull/149)，aab133c，采纳 [D6](tasks/W3-session-list-decision.md)。#148 已合入 a4213ab。

- 列表按当前任教班核实历史，含归档与退班，换任即重验。仅看活跃成员会遗漏既有记录。学生只读本人，管理员全量。
- 教师显式无权或未知班级、作业同拒。学生编号只过滤授权结果，避免探测全局学生。按创建时间而非可空启动时间筛选，以会话编号打破同刻并列。
- 影响 phase2 v1.25、GET /sessions 与权限分页验收。维持 R-046、R-049，不批准部署或扩大采集。

## R-051 · 合成日志练习（2026-12-14）

用户本人手合 [#154](https://github.com/zhanghangjie/cyberlab-agents/pull/154)，4b00ca3，批准 [D7](tasks/W3-log-use-decision.md)。按 phase2 v1.26 固定历史合成资产与种子，按当前授权读取和提交。保留最新稿以限制留存，旧序号不得覆盖。缺资产拒绝，不回退当前版本。未授权上线、评分或提前释放名额。

## R-052 · 减少决策与存档 PR（2026-12-14）

用户明确授权按需求先调整契约和规则再汇报，保留人工合并。主会话采用治理 v1.6 §2.6，在已批准范围内按同一业务能力组织提交，不单独提交每项决策和存档 PR。同步 AGENTS.md 与 CLAUDE.md。仍按角色隔离写入和独立核验，不将授权扩展到新增权限、采集、部署或修改审计标准。

## R-053 · 实验评估接入首批（2026-12-14）

用户要求优先接入实验评估。主会话依 R-052 与 brief §8、S-04 选择先验证确定性实战分。由 architect 在 phase2 v1.26.1 固化匹配、舍入和缺失处理，沿用原有配置与算例。拒绝把缺失记零或在评价完成前释放名额。此阶段只读，不授予新权限。

## R-054 · 隔离日志练习的结束与自动评价（2026-12-14）

用户授权自动评分、持久化与完成后释放配额。主会话依 R-052 采用 phase2 v1.27 的日志分期。沿用 E1 权限、配置与评分口径，完成事务写评价及事件并释放名额，缺证据保留空分转教师。失败保留 completing。过程扣分超过物理上限 20 拒评，禁止静默修改分数。只交付自动草稿和缺证据状态，不代教师确认。Web、部署与新采集仍未授权。

## R-055 · W3 自动合并（2026-12-14）

用户明确允许自动合并，取代逐次手合。治理 v1.6.1 §2.6 及 AGENTS.md、CLAUDE.md 同步生效。本次治理及已授权 W3 PR 逐个验收并绑定提交，避免误合未审变更。保留原审批、安全门禁与路径分离，未授权部署或更改仓库保护。

## R-056 · 教师核实前的日志评价详情（2026-12-14）

主会话依 R-052 及用户授权，按 phase2 v1.28 §3.3.10 固化两条 GET。沿用日志历史范围，核对现任教师和关联，受限角色未知与无权同拒。仅投影已有安全字段，异常不补造。禁止返回内部证据或将自动分视为确认分。验收见 W3-admission-task-package，初评和报告仍待接入。

## R-057 · 隔离日志练习的报告生成（2026-12-14）

用户授权学生报告确认及后续教师补分、最终确认。主会话按 R-052 选择既有生成入口，覆盖已完成的旧会话。计分与缺证据两类均可生成，由 Dispatcher 独立调度，失败不回滚评价。仅纯证据模板，不新增采集或数据库权限，不代学生签字。phase2 v1.29 和 W3 任务包分期验收。

## R-058 · 只读报告与学生本人确认（2026-12-14）

依用户授权及 R-052，主会话采用 phase2 v1.30 的只读历史权限与当前写权限分离规则。仅学生本人可确认完整、未确认的报告，确认不改证据或版本。拒绝代理签字、错绑和重复确认。教师初评另行验收。

## R-059 · 教师初评、补分与最终确认（2026-12-14）

依用户授权和 R-052，主会话按 phase2 v1.31 限当前本班教师在学生确认后初评。缺分必补，已有分含零禁止覆盖。采用固定评语、原权重及一次舍入。确认与唯一修订、事件同事务，重读校验旧报告。拒绝误把草稿算作成绩，未开放再评、归档、自由文本及新权限。

## R-060 · W3 安全前置验收设计（2026-12-14）

主会话依据 R-046、R-052 选择在 phase2 v1.32 明确既有隔离、受控入口、单沙箱回收、脱敏及容量验收条件。沿用 W3-00 暂缓选型，拒绝用开发机配置或日志业务通过替代隔离实证。详见 [验收决策包](tasks/W3-runtime-acceptance-decision.md)。

状态为契约设计。目标环境、候选运行时实测、容量承诺、风险接受与部署未批准。未授权扩大管理员权限、跨用户紧停、新增采集或真实外联。

## R-061 · 隔离验证的离线范围（2026-12-14）

用户选择先做测试夹具设计与离线验证。按 [W3 验收决策包](tasks/W3-runtime-acceptance-decision.md) 和 phase2 v1.32 §5.8.1，仅允许合成样本验证验收逻辑，不在目标机启动容器，不接入真实网络，不改变宿主策略、业务、依赖或审计标准。实际隔离、资源回收和容量仍未验收。

## R-062 · HTTP 可信激活与沙箱恢复（2026-12-14）

用户裁决，已批准写入 phase2 v1.33 与[离线验收任务包](tasks/W3-runtime-acceptance-decision.md)。依据 brief 第 194 行的中止后评估要求与 phase2 v1.32 §3.10、C-13 及 §5.8.1。

- P0-1 原有角色均不能原子提交两表转换。用户选择代理到沙箱管理器的专用认证通道和仅限状态转换的数据库函数。代理无数据库权限，禁止通过扩大表级写权解决。未满足实施条件时保持关闭。
- P0-2 原地复活可能覆盖中止会话的评价。用户选择保留中止会话、原评价和编号，核实清理后重新准入，创建关联的新会话及实例。旧尝试不扣次数，新会话正常计次。排除原地复活和永久禁用重建。
- R-052 范围内细化租约、实例代次、崩溃对账及退占条件。R-061 仍限离线合成记录。未授权实际授予权限、迁移、启动运行时、修改宿主策略、外联或部署。

## R-063 · 运行状态持久化与故障恢复设计（2026-12-14）

主会话依治理 §2.6、R-052 和用户对 R-062 后续设计的授权，采纳 phase2 v1.34 与[离线任务包](tasks/W3-runtime-acceptance-decision.md)的约束。基线 v1.33 §3.10.1、§5.7.1–2 未确定存储键、失败交接和时间冲突的归因。

- 以实例代次和操作意图区分在途操作及历史，旧执行者超时或数据库锁释放均不能证明其已失去操作能力。先判已生效的期限，仅在同阶段双超时优先 ttl。
- 保持激活函数的最小职责及代理零数据库权限。分开记录丢失与中止，由已有会话写权的角色复核后接续原会话评估，拒绝扩大沙箱管理器写权。清理后只准入唯一直接后继。
- 仅固化契约、迁移顺序和 R-061 离线判据。实际建表、迁移、授权、运行时验证与部署仍未批准，未增加行为采集。
- 复审补充。丢失评估任务显式采用优先级 5、初始尝试 0、最多 2 次和 30 秒超时，参照日志评估参数。分开核对中止交接和评价完成，失败或取消不自动复活，不增加补评权限。

## R-064 · 首访与恢复的专项离线验收（2026-12-14）

用户授权继续推进。主会话依 R-061～063、phase2 v1.34 §3.10.1 与 §5.7.2 采用[专项任务包](tasks/W3-runtime-acceptance-decision.md)，分开检验激活与迁移回退、丢失交接与关联重建。异键在途仅限制冒认与重复入队，不新增中止时点要求。并发不预设赢家，核实唯一后继、原评价和配额。

本次仅验证离线合成证据，不据此授权实际迁移、扩权、采集、接入学生或运行靶场。

## R-065 · 丢失评估任务的领取计数（2026-12-14）

主会话按治理 §2.6 和 R-052 细化 R-063 的“最多 2 次”。依 phase2 v1.34 §5.5 的两次重试与 §2.2 的 0–3 次约束，选定首次领取加最多两次重试。每次领取原子递增，重启不清零。排除第四次领取和零次领取即运行成功。仅适用于 §5.7.2 的丢失评估任务。

phase2 v1.35 及 R-064 B 同步核验状态与计数。丢失前的评价按原分数契约保留。未批准新增补评权限、任务执行或数据库变更。

## R-066 · 沙箱实施前准备与隔离验证身份（2026-12-14）

用户批准仅在设计中增加独立的验证身份，普通管理器不得登记成功证据，实际授权另批。依据 phase2 v1.35 §3.10.1 与 0003_grants.py 第 97–101 行，旧角色能直写台账、票据及事件，收窄单个函数权限无法证明可信。排除同一普通登录身份自证及代理直连数据库。

- 主会话依 R-052 细化 phase2 v1.36 的目标物理映射、旧授权收敛、同事务登记消费与隔离边界。最小权限须按有效权限和实际控制权验收。旧路径或引擎可代行验证时保持关闭。
- [准备包](tasks/W3-sandbox-infrastructure-preparation.md) 将单 VM 作为合成验证候选，按 R-061 仅离线核对。未批准创建角色、分配密钥、授权、执行迁移、变更宿主策略、真实试验、运行时选型、学生接入或部署。

## W4 · 历史事件查询决策摘录（R-117–122）
仅追加本功能所需裁决，沿用原编号，保留既有正文。范围和验收见[任务包](tasks/W4-event-evidence.md)。
- R-117 用户批准 D01-A、D02-A，复用事件流与现有权限，采用版本化 GET /events，phase2 v1.67。禁止新采集、扩权及回写旧事件。
- R-118 用户批准单次精度差分复核。精度问题已关闭。因测试夹具重设集群角色口令，要求各套独占。
- R-119 用户批准一次本地实库验收。六项调用进入 passed，后端 exit 1，三次失败归属未证。契约未运行，窗口关闭。
- R-120 用户批准本地修复模块重载后的异常引用及取证，离线复现及双审通过，保留 R-119 失败记录。
- R-121 用户另批新窗口。组合实库和契约通过，清理核实，窗口关闭。R-122 批准正式交付准备，不继承旧执行、合并或 CI 权限。

## R-132–134 · W4 历史和实时流消费边界（本地裁决节录）
用户批准在原协议内澄清精度、失权和续读，按治理 §2.6 先固化 phase2 v1.68 §3.7。保留冻结的公开类型、数据库及服务端语义。
离线样例、教学零分核验和续读参数回读分别在本地审查，按独立差分交付。参见[任务包](tasks/W4-event-continuity.md)。不放行真实客户端、生产写方或部署。
