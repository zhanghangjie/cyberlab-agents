# 网安攻防智能体平台 — Coding Agent 开发宪法与契约审计方案

> 版本 v1.6.4 · 2026-12-21 · 状态：**生效**（阶段三开工治理基线；W0 审计基线收口 **13 PASS / 0 FAIL / 15 NI，exit 0**；R-004 显式响应模型与 OpenAPI/前端类型锁定已落盘 phase2 v1.4，G-03 关闭）
>
> 适用：builder、architect、requirements-analyst、code-reviewer、main Claude、经授权 audit-maintainer。本文不替代需求/架构契约，只规定“谁能改什么、按什么优先级实现、如何证明、失败如何上报”。修改须升版并经用户确认；builder 只读。
>
> **v1.3 变更摘要（2026-12-05 R 系列决议落地）**：R-002 依赖锁定方案（§3.3 改述、新增 §3.3.1 锁生成流程、§3.4 新增检查行、§3.5 Actions 固定 commit SHA 并登记复核要求）；R-006 release 门禁（§6.2 contract-audit 改为 PR/main dev + tag release、新增 §6.2.1 演示前 release 门槛）；D6 C-06 判定口径修正（R-003 甲类修复后 details 清零，但 G-03 响应视图未展开仍判 NI，R-004 后 PASS）；§8.6 错误码计数按 phase2 v1.3.2 R-001 修正为 **55 条登记 / 55 唯一码**（619 总数不变）；§8.5/§8.8 的乙类等价规则夹具待 `audit/*` PR 合入后再同步。**未修改 brief/phase2 契约内容，未删除检查、未降低严重度**。
>
> **v1.4 变更摘要（2026-12-05 R-004 落盘）**：phase2 升 v1.4（§3.5 显式响应模型补齐至 101 类、新增 §5.18 OpenAPI 生成与前端类型锁定、§1.3 登记 pytest-cov（D-01）、§2.4 新增第 10 条迁移测试库隔离（R-008））；C-06 由 NI 转 **PASS（94 对模型字段一致）**，G-03 关闭；dev 实测 **13 PASS / 0 FAIL / 15 NI，exit 0**，§6.1 exit 0 门禁达成（release 门槛仍未达，§6.2.1）；§6.2 新增 `contract-artifact-drift`（W3 后启用）与分域 90% 启用时点（R-009）；§8.3 C-04/C-07/C-08 语义按 §5.18 更新并如实标注实现差距；§8.5 自测回填为 **39 个用例单元（38 个 `run_case` 夹具 + 1 组全局不变量断言）**；§8.6 加注 R-004 后 Pydantic 类 42→101（619 为 R-004 前口径）；§8.8 按 v1.4 实测重写并记录 FAIL 清零；§9 G-01~G-09 全部闭环。**未修改 brief 与 phase2 其他契约内容，未删除检查、未降低严重度**。
>
> **v1.2 变更摘要（2026-12-05 code-reviewer 第三轮审查 F10）**：仅同步 `scripts/contract_audit.py` v2.1 的自测规模与 `--mode dev` 实测状态，回填 §8.3/§8.5/§8.8；修正 C-09 为 NI、C-06 明细为 9 条并新增 G-09；按“存在性/名称级”诚实标注 C-01/C-08/C-21/C-25/C-26 的未实现部分；补充 §9.1 F14 提交拆分。**未修改 brief/phase2 任何契约，未删除检查、未降低严重度**。

| 项目 | v1.1 状态 | v1.2 同步（2026-12-05 复测） |
|---|---|---|
| 自测规模 | 18 个自测用例单元（17 个 `run_case` 夹具 + 1 组全局不变量断言） | **28 个自测用例单元（27 个 `run_case` 夹具 + 1 组全局不变量断言）**；`--self-test` exit 0 |
| dev 实测 | 10 PASS / 4 FAIL / 14 NI，exit 2 | **9 PASS / 4 FAIL / 15 NI，exit 2** |
| PASS 集 | C-03/C-09/C-10/C-11/C-16/C-17/C-19/C-20/C-24/C-28 | **C-03/C-10/C-11/C-16/C-17/C-19/C-20/C-24/C-28** |
| FAIL 集 | C-06/C-12/C-14/C-27 | C-06/C-12/C-14/C-27（不变） |
| C-09 | PASS（3 个无 TS 对应域仅记录为未覆盖） | **NI**：`ENUM_DOMAINS_UNCOVERED(3)：ck_messages_kind、ck_sim_runs_status、ck_learning_signals_kind` |
| C-06 | FAIL：`ApiError` 形态不一致（G-08） | **FAIL：9 条字段级不一致**（G-08 + G-09 的 8 条） |
| 检查实现标注 | 多行写“已实现”覆盖全规则 | C-01/C-08/C-21/C-25/C-26 改为“部分实现”，登记规则未落码部分如实标 NI |
| 修复落码 | — | C-02 参数化路径；C-27 `-r`/dev 文件/Actions 白名单+SHA；C-25 gateway 相对路径豁免；C-26 P1 聚合+相对导入；C-10 类型行 |
| F14 | — | 工作区变更集跨 `scripts/`/`.github/`/`docs/`，按 §9.1 拆分 `audit/*`、`ops/*`、docs 授权 PR |
| 报告口径 | — | 主 Claude 交付报告以 JSON 明细为准；审计覆盖率按被检查契约条数计（§8.4/§8.6） |

> **v1.1 变更摘要（2026-12-05 code-reviewer 独立审查修复轮，历史）**：v1.0 由 architect 创建；v1.1 完成 L1 工具权限诚实化、619 契约对象计数、G-01/G-06 闭环、G-08 登记、CI Actions 授权登记、C-10 清单起草。本文 v1.1 未修改 brief/phase2 任何契约；其“10 PASS / 4 FAIL / 14 NI”和“18 个自测用例单元”已被 v1.2 复测覆盖，以 §8.3/§8.5/§8.8 为准。

## 0. 基线、术语与执行层

### 0.1 唯一事实基线

| 优先级 | 文件 | 版本 | 角色 | 允许 | 禁止 |
|---|---|---|---|---|---|
| 1 | `docs/project-brief.md` | v0.3 已定稿 | 唯一需求基线 | 【已确认】不可推翻 | 用“推荐”推翻 |
| 2 | `docs/phase2-architecture.md` | v1.3.2 契约固化版 | 技术实施契约 | DDL/路由/TS/Pydantic/事件/算法/权限唯一依据 | 自行增删字段/状态/路由/事件/错误码/配置键 |
| 3 | `docs/phase1-requirements.md` | v1.1 | 历史追溯 | 核验 US、M-01~M-08、验收语义 | 作为新增业务规则/字段依据；与 phase2 冲突时以 phase2 为准 |
| 4 | `docs/contract-review-decision-log.md` | v1.0 | 裁决记录 | 查证决议编号与范围 | 未拍板“推荐”进代码；已拍板未落 phase2 按缺口 BLOCKED |

冲突规则：brief 与 phase2 冲突 -> brief 优先 + BLOCKED；phase2 与 phase1 冲突 -> phase2 优先；裁决记录与 phase2 冲突 -> phase2 优先，已拍板未落地视为缺口。执行期间升版：停止当前批次、重读受影响章节、记录新基线，禁止混版。

### 0.2 术语与三态

| 术语 | 定义 |
|---|---|
| 契约对象 | 一条路由操作、一个错误码、一个事件、一张表、一个 DB 权限单元、一个配置键、一个 TS 声明、一个 Pydantic 类、一个 SM 端点、一个 WS 帧变体、一个列表接口、一个 M 模块、一个 spec 分区、一个状态、一条安全红线、一张时序图。 |
| PASS | 检查实际执行，对象全部存在且与文档一致。 |
| FAIL | 发现可定位违规：代码有文档无、代码与文档不一致、文档内部矛盾、无法解析且无人工审查记录。必须输出 `文件:行号`、检查 ID、预期值、实际值、契约来源。 |
| NOT_IMPLEMENTED | 文档有契约、代码/前端/迁移/配置尚不存在。必须输出原因码与缺失路径；**绝不计为 PASS**。 |
| BLOCKED | 契约冲突/歧义/状态不一致/API 未定义/依赖未批准，受影响范围立即停止并上报；不是 FAIL，也不是“先做再补”。 |

### 0.3 五层执行：不得只靠提示词

| 层 | 机制 | 防什么 |
|---|---|---|
| L1 工具权限 | builder 系统提示词白名单与禁写清单（§1.1）；独立 builder 会话可选的会话级 `permissions` 示例见 §1.5。**Claude Code 当前权限为会话级，不能按子代理生效** | 误写受保护路径、危险命令（由提示词 + PR/CI 记录约束） |
| L2 仓库保护 | CODEOWNERS、分支保护、禁止 force push | 直推 main、绕过审查、篡改脚本 |
| L3 CI | path-guard、契约审计、自测、测试、密钥扫描、导入边界 | 本地跳 hook、伪造测试、改审计基准 |
| L4 审查 | PR 模板、交付三件套、reviewer 清单 | 对照缺失、测试未跑、缺口隐藏 |
| L5 审计 | 定期核对脚本/治理/权限；仅授权角色可改 | 治理漂移、脚本弱化 |

铁律：提示词不是权限。Claude Code 的 `permissions` 是会话级配置，无法对单个子代理做路径级强制；凡不能由工具强制的限制，必须由 L2/L3 至少两层兜底。禁止再宣称“越权调用被拒”一类未实际具备的能力。

## 1. 文件修改权限

### 1.1 builder 默认拒绝 + 白名单

允许写：

```text
backend/**                 # 后端业务、迁移、仓储、backend/config/**
frontend/**                # 前端业务、组件、API 客户端
tests/unit/**  tests/integration/**  tests/e2e/**
```

只读、严禁 Write/Edit，也不得用 Bash 重定向/`sed -i`/脚本间接修改：

```text
docs/**  scripts/**  .github/**  .claude/**  docker/**  config/**
tests/contract/**  tests/fixtures/golden/**  tests/acceptance/**
```

`backend/config/**` 属后端实现，可写；根级 `config/**` 属平台受控配置，不可写，二者不得混用。

### 1.2 角色权限矩阵

| 角色 | backend | frontend | tests(u/i/e) | backend/config | docker | config | scripts | docs | .github | .claude |
|---|---|---|---|---|---|---|---|---|---|---|
| builder | RW | RW | RW | RW | R | R | R | R | R | R |
| architect | R | R | R | R | R | R | R | W（仅授权文档） | R | R |
| requirements-analyst | R | R | R | R | R | R | R | R | R | R |
| code-reviewer | R | R | R | R | R | R | R | R | R | R |
| main Claude | R | R | R | R | W（授权） | W（授权） | R | W（授权） | W（授权） | W（授权） |
| audit-maintainer | R | R | R（仅 contract） | R | R | R | RW（仅 contract_audit.py） | R | R | R |

说明：`tests/contract/manual_review_list.md` 属 `tests/contract/**`，由 audit-maintainer 起草属本轮用户授权的审计脚本完善范围；最终批准以用户验收为准（§1.6 第 2、5 条）。除该文件外，audit-maintainer 仍不得修改其他测试。

### 1.3 builder 测试文件边界

1. 可新增/修改 `tests/unit|integration|e2e`、`backend/tests`、`frontend/tests`。
2. 不得修改 `tests/contract/**`、`tests/fixtures/golden/**`、`tests/acceptance/**`；基线错误按 §2.4 上报。
3. 不得删除或跳过失败测试“变绿”。临时跳过须有 issue、原因、恢复条件、main Claude 批准；未批准跳过 CI 计失败。
4. 断言不得读取 `docs/` 自我证明；契约测试读文档须走审计/契约测试专用路径。

### 1.4 落实方式

| 控制 | 落地 | 证据 |
|---|---|---|
| L1 builder 提示词 | builder.md 逐字写入 §1.1 白名单/禁写清单；每次交付由 main Claude 审查路径 | `builder.md` §文件修改权限；交付三件套与 PR 记录 |
| L1 会话级配置（可选） | 仅在**独立 builder 会话**中加载 §1.5 示例；共享会话不启用（否则会一并阻断 architect 写 docs） | 如启用，记录会话配置；不构成子代理级强制 |
| 仓库保护（L2） | CODEOWNERS 覆盖 docs/scripts/.github/.claude/docker/config；分支保护要求 code owner 审查 | PR 审查记录 |
| 路径守卫（L3） | CI `path-guard`：`architect/*|docs/*` 才能改 docs；`audit/*` 才能改 scripts/tests-contract；`ops/*` 才能改 .github/.claude/docker/config/tests-acceptance；backend/frontend/tests-unit 等业务路径由 builder 白名单约束 | CI 日志 + 变更列表 |
| 审查（L4） | PR 模板声明角色/路径；reviewer 查越界 | PR 记录 |
| 审计（L5） | 定期核对 CODEOWNERS、path-guard、脚本 SHA | 审计报告 |

诚实说明：v1.0 曾写“builder 加载 §1.5 配置，deny 优先，越权调用被拒”，该能力当前不存在。Claude Code 的 `permissions` 是会话级设置，无法对子代理单独生效；L1 的实际落地是 builder 系统提示词 + 交付审查，最终兜底是 L2 分支保护与 L3 CI path-guard。审计与 PR 记录不得引用“工具强制拒绝”作为证据。

### 1.5 工具权限示例（独立 builder 环境的配置示例，deny 优先；非子代理级强制）

以下 JSON 仅作为**独立 builder 会话**的配置示例；当前默认不应用，也不得表述为已对子代理生效。若在共享会话应用，会同时阻断 architect 写 docs 等合法操作。

```json
{"permissions": {
  "allow": ["Read(**)","Write(backend/**)","Edit(backend/**)","Write(frontend/**)","Edit(frontend/**)",
            "Write(tests/unit/**)","Edit(tests/unit/**)","Write(tests/integration/**)","Edit(tests/integration/**)",
            "Write(tests/e2e/**)","Edit(tests/e2e/**)","Bash(python scripts/contract_audit.py:*)","Bash(pytest:*)","Bash(npm test:*)","Bash(npm run build:*)"],
  "deny": ["Write(docs/**)","Edit(docs/**)","Write(scripts/**)","Edit(scripts/**)","Write(.github/**)","Edit(.github/**)",
           "Write(.claude/**)","Edit(.claude/**)","Write(docker/**)","Edit(docker/**)","Write(config/**)","Edit(config/**)",
           "Write(tests/contract/**)","Edit(tests/contract/**)","Write(tests/fixtures/golden/**)","Edit(tests/fixtures/golden/**)",
           "Write(tests/acceptance/**)","Edit(tests/acceptance/**)","Bash(git commit --no-verify:*)","Bash(git push --force:*)"]
}}
```

Bash 是独立写通道，工具权限无法穷举；**CI path-guard + 分支保护是最终兜底**。该示例不得被引用为“子代理权限已隔离”的证据。

### 1.6 明确例外

1. 本轮 architect 创建并于 2026-12-05 升版本文 v1.1、v1.2、v1.3：仅限本文，不扩展为任意改 docs。
2. 经授权 audit-maintainer 完善 `scripts/contract_audit.py` 并起草 `tests/contract/manual_review_list.md`：单独 `audit/*` PR、`audit-change` 标签、main/用户批准、附 `--self-test` 通过证据；不得与业务代码同 PR。清单起草不构成最终批准。当前工作区同时含 `.github/` 与 `docs/` 变更，提交时必须按 §9.1 拆分，不得以单个 `audit/*` PR 混合。
3. main Claude 维护 `.github/`、`.claude/`、`docker/`、`config/`：受控资产变更，需用户知情；不得由 builder 代写。本轮经用户授权引入 CI Actions 两个，登记于 §3.5。
4. 口头授权不构成例外，必须留 PR/裁决记录。
5. `tests/contract/manual_review_list.md` 的最终批准权在用户；audit-maintainer 起草与审计脚本的 PASS 仅证明“已登记”，不证明“已批准”。用户验收前，C-10 的 PASS 不得被表述为人工审查已签署完成。

## 2. 契约优先原则

### 2.1 四类必须停止的信号

1. **冲突**：两文档对同一字段/状态/路由/错误码/评分规则定义不同。
2. **歧义**：存在两种以上合理解释，且影响 API 行为、数据结构、状态转换或用户可见结果。
3. **状态不一致**：DB CHECK、TS union、Pydantic Literal、EventType、路由错误码、`system_config` 键集合不一致。
4. **API 未定义**：需调用的接口/字段/事件/错误码/权限/配置键在 phase2 不存在。

依赖未批准、许可证不合规、安全边界无法满足，也按 BLOCKED（`DEPENDENCY_UNAPPROVED`/`LICENSE_VIOLATION`/`SECURITY_BOUNDARY`）。

### 2.2 禁止推测

不得自行推测：评分公式/权重/Elo/提示阶梯/冷却/尝试次数/扣分/截止；请求响应字段名/类型/可空/必填/默认值/分页参数；session/sandbox/task/evaluation/report 状态集合与迁移条件；新增错误码或改 HTTP 状态；新增事件/payload/visibility；角色能力/资源归属/DB 权限/黑板写权限；新增配置键/默认值/生效范围；任何安全边界绕过；任何依赖增删改。

允许内部实现细节：私有函数、内部异常、缓存结构、代码组织；前提是不改变对外契约与可观察行为。

### 2.2.1 默认决策表（v1.5）

先核对目标基线。phase2 专项规定优先于通则，通则优先于本表。表中条件全部满足即为已有依据，不触发 §2.1 的歧义流程。不得据此改写已有接口、推断未声明的字段属性或增加错误码。

| 编号 | 已知条件 | 直接处理 | 验收重点 |
|---|---|---|---|
| D01 | 请求模型已声明必填性、可空性 | 分别判断缺省和显式 null。必填缺省拒绝，可选缺省按声明处理。仅可空字段接受 null | 必填可空仍须传键，可选非空可省略 |
| D02 | 部分更新已声明可修改字段与清空语义 | 未提供的字段保持原值。显式 null 仅按已定义的清空规则执行 | 省略、清空、非法值无写 |
| D03 | 字符串按字符数限制且无专门计量规则 | 按 Unicode 码点计数，含上下界。不截断、不自行 trim 或归一化。空串不等于 null | 用参数化覆盖边界及越界一位 |
| D04 | 普通参数校验失败且路由适用 §3.2 通用校验错误 | 400 `VALIDATION_ERROR`。业务拒绝按已登记错误码和状态返回 | 区分参数错误与业务错误。CSV 行错误、整批错误和配置校验沿用专项条款 |
| D05 | 路由采用 §3.1 通用分页 | 缺省 limit 为 20，上限 100。游标视为不透明值，不替换为页码 | 缺省、上限、越界。SSE 续读另按 §3.7 |
| D06 | 同一批接口共享同一条款、输入模型和错误语义 | 一次判定，复用参数化测试和相同提交的有效门禁结果 | 只补各路由特有分支，保留逐资源授权验收 |

新接口设计时，architect 可直接采用以下默认值并按 §2.6 一次写入 phase2。已有客户端或专项约定时沿用原契约。

- D07 同步创建单个新资源返回 201，读取、返回结果的更新和批量处理返回 200，成功且无响应体的删除返回 204。
- D08 PATCH 可编辑字段默认可省略，省略保持原值。只有业务允许清空且存储支持时声明可空。长度上限优先复用同一字段创建与更新的已有约束，未定义时按业务用途和存储容量统一确定。

示例：班级 PATCH 的 name 可省略但不可清空，term 可显式清空。CSV 导入中一行非法不能直接套用 D04 拒绝整批。创建成功取 200 还是 201、删除是否返回 204 均查路由契约，不从 HTTP 动词推断。

若缺少明确的常规技术细节，主会话统一选定并由 architect 按 §2.6 批量补齐后实现，无需逐字段提问。新需求、相互冲突的事实基线、未授权依赖或不可满足的安全约束按 §2.1、§2.4 处理。只暂停受影响的工作，独立任务继续。

鉴权、跨班隔离、审计、幂等写入、沙箱与敏感凭据不得用本表推导权限或放宽保护。沿用专项核验和负向测试。对相同问题仅在条款、风险或适用范围发生变化时重新会商。

### 2.3 契约面与审计映射

| 契约面 | 章节 | 检查 |
|---|---|---|
| 路由/方法/鉴权/请求响应 | §3.3、§3.3.1 | C-01~C-05、C-24 |
| TS/Pydantic | §3.4、§3.5、§3.6 | C-06~C-11 |
| 错误码 | §3.2 | C-12~C-15 |
| 表/列/约束/索引 | §2.2 | C-16、C-17 |
| DB 权限 | §2.6 | C-18 |
| 配置键/默认值 | §2.3.2、§5.13 | C-19 |
| 事件/payload | §3.8、§3.8.1 | C-20、C-21 |
| SSE/WS | §3.7、§3.9 | C-22 |
| SM 内部 API | §3.10 | C-23 |
| 场景/算法/安全/边界/依赖/DoR | §2.7/§5.9/§5.10/§5.1~5.8/§1.4/§7 | 人工+集成+C-25~C-28 |

### 2.4 BLOCKED 报告格式

builder 不写 docs，BLOCKED 以结构化文本随最终回复/PR 提交，main Claude 转 architect/用户：

```text
【BLOCKED】<ID>
- 任务: <task/分支>
- 触发类型: CONTRACT_CONFLICT | CONTRACT_AMBIGUITY | STATE_INCONSISTENCY | UNDEFINED_API | MISSING_CONTRACT | DEPENDENCY_UNAPPROVED | LICENSE_VIOLATION | SECURITY_BOUNDARY
- 位置: <文件:行号/章节>（冲突至少两处）
- 冲突/缺口: <一句话>
- 证据: 1) <文档A §x>: "<逐字原文>"  2) <文档B §y>: "<逐字原文>"
- 影响: <路由/表/字段/事件/状态/测试/US>
- 已暂停: <工作项>
- 可继续: <工作项；无则写“无”>
- 选项与影响: A) ... B) ... C) ...
- 推荐默认值: <仅建议，不执行>
- 决策人: 用户 / 主 Claude（转 architect）
- 需要动作: <升版/裁决/依赖批准/安全评审>
- 基线: <commit SHA；文档版本>
```

规则：证据逐字引用，转述不算；BLOCKED 范围零代码/零迁移/零期望值；推荐值不是授权；裁决后记录编号与新版本文档再恢复；禁止“临时实现”绕过。

### 2.5 状态一致性自检

实现任一状态/枚举前对照五处：①§3.4 TS union；②§3.5 Pydantic Literal；③§2.2 DB CHECK；④§3.8 EventType/payload；⑤phase1 §3.2 M 契约/US 验收。任一不一致 -> BLOCKED，不得选边。对应 C-09/C-14/C-20/C-21。

### 2.6 版本流程

v1.6（R-052，用户授权）在既定 brief 和已批准业务、安全范围内，主会话可决定契约细化和规则调整。按需核验证据，记录依据、风险与验证结果，先固化再向用户汇报。取消此范围的独立决策 PR。需要变更 brief、扩大权限、数据采集、真实环境或部署授权时仍须用户明确决定。不得以技术澄清绕过安全审查。

同一业务能力优先一次交付。architect/* 或 docs/* 分支先独立提交契约与必要任务记录，审计通过后 builder 只改授权业务路径，代码与测试另提交，同一 PR 统一验收。进度随功能或下一次相关文档提交归档。保留总预算、路径权限、负测、独立审查、最终 CI 和合并前核验。治理规则自身不得与业务代码同 PR。审计、受控资产和依赖沿用各自分离要求。

v1.6.1（R-055）用户授权主会话自动合并本次治理变更及已授权的 W3 PR。逐个核对目标 main、差分、前置依赖与最终提交 SHA。独立审查和所需专项审查完成、无未决阻断项、所需审批齐备且最终提交的全部门禁实跑成功后，才可锁定该 SHA 执行合并。空转、跳过和警告本身不算通过，警告须核实并披露。提交变化或基线影响验收时重新核验。不得绕过仓库保护或扩大授权。合并后抓取 main 核对实际内容。用户撤回授权或条件不满足时停止自动合并。

需求变更：用户确认 -> brief 升版 -> phase2 升版 -> 审计基准更新 -> builder 重新基线。纯技术澄清：architect 升 phase2 补丁版并记录原因 -> 审计通过 -> 继续。禁止“只改代码不回写文档”；C-01/C-07/C-16 会判 P0。

## 3. 依赖管理

### 3.1 范围与禁止

范围：Python、前端、容器基础镜像/系统包、CI Actions、DB 扩展、LLM SDK。

| 类别 | 规则 |
|---|---|
| phase2 明确不引入 | Redis、Celery、LangChain、LangGraph；直接拒绝，除非用户先改 phase2 |
| 许可证 | 禁止复制 AGPL/GPL 代码；新增优先 MIT/Apache-2.0/BSD/PSF；copyleft 需用户书面批准 |
| 镜像 | 固定 digest，禁止 `latest`，运行时禁公网拉取（Q-10） |
| 默认拒绝 | 不在 phase2 §1.3 或已批准清单中的依赖视为未批准 |

### 3.2 申请模板与顺序

```text
【DEPENDENCY_REQUEST】<ID>
- 名称/版本:   - 类别: runtime|dev|build|ci|image|db-extension
- 用途/必要性:  - 不引入后果:
- 替代方案（至少一个）:  - 许可证:
- 安全: 已知 CVE / 最近更新 / 维护活跃度
- 传递依赖/体积:  - 锁定方式: lockfile/hash/digest
- 影响模块:  - 建议批准人: 用户
```

顺序：申请 -> 用户批准 -> architect 更新 phase2 §1.3/批准清单并升版 -> builder 新分支改依赖+锁文件 -> CI 依赖/许可证检查 -> 合并。禁止先加后补、业务 PR 夹带依赖、先升级再申请。

### 3.3 版本与可复现

1. 运行时依赖可复现：Python 采用**全量 `==` 精确锁定（含传递依赖）**，锁文件由 Python 3.12 干净环境 `pip freeze` 生成；前端 `npm ci` + 锁文件；镜像 digest。
2. 禁止代码写死版本/模型名/价格/配额；模型映射走 `llm.tier_map`+`config_data`。
3. `backend/requirements.txt` 与 `backend/requirements-dev.txt` **已全量 `==` 锁定（含传递依赖）**（R-002，commit 824a787；G-05 关闭）；**不引入 `pip-tools`/`uv`**。`requirements-dev.txt` 允许以 `-r requirements.txt` 复用运行锁，但 dev 依赖必须逐条全量 `==`；生成流程见 §3.3.1。
4. 依赖升级单独 PR，附变更日志、CVE、回归结果；不得与功能混提；升级后按 §3.3.1 重新生成锁文件。
5. CI Actions 必须固定 commit SHA；本轮已固定 `actions/checkout` 与 `actions/setup-python`（§3.5）；SHA 变更视同 CI 依赖升级，按 §3.2 申请并附出处复核。

### 3.3.1 依赖锁生成流程（R-002）

1. **环境**：干净的 **CPython 3.12.x** 虚拟环境；**禁止使用开发机 Python 3.14 生成锁文件**。PR 中记录生成环境的 Python 精确版本、OS 与命令。
2. **运行依赖**：安装经批准的顶层依赖后执行 `python -m pip freeze > backend/requirements.txt`；输出只保留 `name==version`，禁止 `-e`、本地路径、URL 直链与范围版本；传递依赖一并入锁。
3. **开发依赖**：`backend/requirements-dev.txt` 首行可写 `-r requirements.txt`（复用运行锁），其后追加 dev 依赖的逐条全量 `==`，不得写范围版本；C-27 审计对 `-r` 行跳过并校验其余行已锁定（自测夹具 `c27_dev_file`）。
4. **验证**：在干净 3.12 环境分别执行 `pip install -r backend/requirements.txt` 与 `pip install -r backend/requirements-dev.txt`，可复现安装且 `pip check` 无冲突。
5. **变更控制**：锁文件变更独立 PR，附生成环境、顶层依赖变更与 `pip freeze` 命令；CI C-27 校验；禁止从非批准环境复制或手工拼写版本号。

### 3.4 CI 检查

| 检查 | 失败语义 |
|---|---|
| 未批准新增/升级/删除 | P1 FAIL |
| 禁止依赖 | P0 FAIL |
| AGPL/GPL | P0 FAIL |
| high/critical CVE | P1 FAIL（除非用户书面接受） |
| 非 digest/`latest` 镜像 | P1 FAIL |
| 锁文件缺失/漂移 | P1 FAIL |
| 依赖非全量 `==` 锁定 / 锁文件生成环境非 Python 3.12 | P1 FAIL（R-002） |
| CI Actions 未固定 commit SHA | P1 FAIL（C-27 明细） |

审计 C-27；检查工具本身也属依赖变更，按 §3.2 申请。

### 3.5 本轮经用户授权引入的 CI 依赖

2026-12-05 审查修复轮，经用户授权由 main Claude 引入 `.github/workflows/contract-audit.yml`。仅以下两个 Action 获批，不得据此引入其他 Action：

| 名称 | 版本 | 类别 | 用途 | 许可证 | 锁定状态 |
|---|---|---|---|---|---|
| `actions/checkout` | `v4` → `11d5960a326750d5838078e36cf38b85af677262` | ci | 拉取仓库与 base 分支脚本 | MIT | **commit SHA 已固定**（v4 对应 SHA；待用户复核出处） |
| `actions/setup-python` | `v5` → `a26af69be951a213d495a4c3e4e4022e16d87065` | ci | 提供 Python 3.12 运行审计脚本 | MIT | **commit SHA 已固定**（v5 对应 SHA；待用户复核出处） |

说明：两个 commit SHA 已写入 `.github/workflows/contract-audit.yml`，出处为 GitHub API `refs/tags`（checkout v4、setup-python v5）；PR 描述须附出处链接/命令，待用户复核后确认。SHA 固定不改变 phase2 运行时技术栈；后续变更 SHA 视同升级 CI 依赖，按 §3.2 申请并附出处，不得改回 tag。新增任何其他 Action 仍须按 §3.2 申请并经用户批准。

## 4. 智能体协作边界

### 4.1 三通道与唯一例外

1. 智能体之间禁止直接 import/调用；只经任务（Dispatcher/`agent_tasks`）、黑板（`session_contexts`，版本化+写权限）、事件（先落库再 `pg_notify`，SSE 推送）。
2. 唯一例外：API 进程可同步调用**单个**智能体纯函数（tutor chat/hint、simulation actions/counterfactual、只读查询）；跨智能体仍只经三通道。
3. 智能体不得出网、不得持有模型 key、不得直连 provider；LLM 只经 `llm_client -> llm_gateway`。
4. Docker socket 只有 sandbox_manager 持有；api/worker/agents 不得 import docker 或访问 socket。

### 4.2 导入/调用矩阵

| 调用方 -> 被调用方 | 允许 | 说明 |
|---|---|---|
| agent A -> agent B | 禁止 | 只经任务/黑板/事件 |
| agent -> base/common/security/llm_client/Repository | 允许 | 不得依赖 API/worker/SM 内部 |
| api -> 单个 agent 纯函数 | 允许 | 仅同步用例，不跨智能体编排 |
| api -> worker 内部函数 | 禁止 | 异步必须进 `agent_tasks` |
| api/worker -> sandbox_manager | 允许 | 只经 §3.10 内部 API+HMAC |
| 任意 -> Docker Engine | 禁止 | 仅 sandbox_manager |
| 任意 -> LLM provider | 禁止 | 仅 llm_gateway |
| agent -> 直接 DB/对方表 | 禁止 | 只经 Repository 与归属校验 |

### 4.3 Dispatcher/EventBus/黑板

1. 异步任务必须写 `agent_tasks`（M-01：kind/agent/priority/idempotency/timeout/input）；同 `(session_id, agent_kind)` 串行，不同智能体可并行。
2. 重试默认 2 次、退避 1s/3s（D-06 默认实现）；禁止业务代码另写重试循环。
3. 幂等键 `(requester_id, idempotency_key)` 唯一；JSON 规范化后比较，冲突 409 `IDEMPOTENCY_CONFLICT`。
4. 服务重启 `running -> queued`；不得把任务状态留内存。API 请求内不得跑 >5s 或需重试/幂等任务。
5. 事件先落库再广播；payload 必须符合 §3.8；禁止 flag/hidden/完整 prompt/原始输入；visibility 由查询层过滤。
6. 黑板根键 `session/tutor/simulation/coder/evaluator/reporter/profile`；只能写自己命名空间，写入校验 agent_kind；`UPDATE ... WHERE version=?`，冲突 409 `BLACKBOARD_VERSION_CONFLICT`。

### 4.4 降级边界

| 智能体 | LLM 失败 | 禁止 |
|---|---|---|
| tutor | 预设提示/引导问句 | 泄题/越级 |
| simulation | 模板旁白，量化不变 | 自由生成攻击方案 |
| coder | `TASK_FAILED`，不降级 | 平台进程执行代码 |
| evaluator | 模板评语，分数仍确定性 | LLM 决定分数/补证据 |
| reporter | 纯证据草稿 | 代替学生确认/教师评定 |
| profile | 模板摘要，Elo 仍更新 | 重复加分 |

### 4.5 强制检查

C-26 AST/import 图（越界 = P0）；`tests/architecture/test_import_boundaries.py` 为 CI 必跑；reviewer 查三通道/幂等/串行/黑板权限/事件先落库。不得以“联调方便”留直接调用/TODO。

## 5. 安全红线

### 5.1 DataSanitizer（绝对红线）

1. 所有通往 LLM 网关的请求必须经 DataSanitizer，fail-closed；含同步 tutor、异步 evaluator/reporter/coder、mock、测试。
2. 去 PII + 拦截 `flag{...}`、hidden 原文、参考路径、完整提示词、密钥/凭据模式。
3. Sanitizer 不可用/超时/解析失败 -> 500 `SANITIZER_UNAVAILABLE`，不得直连 provider。
4. 禁止 bypass 开关/调试豁免/环境变量豁免；测试 bypass 只能指向 fake gateway 且不进生产镜像。
5. 验收：含 flag/PII 请求 provider 收不到敏感串；sanitizer 故障 provider 零调用。

### 5.2 PolicyGuard

1. pre 拦索要答案/越界用途，post 过滤泄露；确定性规则，不用 LLM 判定。
2. 每次 block/mask/allow 写 `policy_events`（只存摘要）；allow 记录但不计过程扣分。
3. 学生可见 `policy.blocked` 必须脱敏（无 rule_id/原始输入/详情/hidden）；教师经班级接口看原始记录。
4. 提示阶梯/冷却/拒答由代码确定性执行，模型不能越级。
5. 验收：越界 422 `POLICY_BLOCKED` 且 provider 零调用；输出 flag 样式被 post 打码；教师可见留痕。

### 5.3 flag/密钥/PII

1. flag 明文禁止进 DB/事件/日志/LLM/测试报告/CI artifact/错误响应。
2. 生成：HMAC-SHA256(`FLAG_KEY`, `scenario_id:scenario_version:student_id:flag_id`)；DB 只存 `sessions.flag_digest` 摘要。
3. 注入：文件注入 root:root 0400；应用非 root 经受限 helper 读取；禁止 env；`flag_files[].value` 仅 SM 内存，写完清零。
4. 密钥：`jwt_key/flag_key/range_cookie_key/sm_api_*_key/DB 密码/provider key` 走 Docker secrets/.env（不进库），禁止进代码/日志/快照。
5. PII：Sanitizer 去除；日志/事件/错误不记完整姓名/学号/邮箱/原始输入；教师按班级最小化。
6. 泄露：停止相关提交、轮换密钥、上报；不得删证据或静默修复。

### 5.4 容器/网络/DB/鉴权

1. 每会话独立 `range_internal_{sandbox_id}`，internal=true 禁出网；code_exec `network=none`。
2. 靶场不发布宿主机端口；`/range` 走 Nginx->range_proxy->容器；端口白名单来自 `spec.runtime.ports`。
3. Docker socket 只挂 SM；`no-new-privileges`、资源限制、镜像 digest；运行时禁公网拉取。
4. 销毁/对账回收容器/网络/孤儿网络；失败重试后 orphaned+告警。
5. DB 五账号最小权限，业务账号无 DDL，migrate 独立；禁止共用凭据。
6. 每请求回查 DB role/status，不信 JWT role；学生仅本人数据；越权统一 403 不泄露存在性。
7. 禁止对真实网络/目标扫描攻击；仅隔离容器内。

### 5.5 日志/报告/CI

禁止 flag/密钥/token/Cookie/完整 prompt/原始学生输入进日志/报告/artifact；敏感值 `<redacted>`；artifact 最小权限；泄露按事故处理，评估历史并轮换。

### 5.6 强制验收

| 红线 | 检查 | 失败 |
|---|---|---|
| Sanitizer 必经 | C-25+集成 | 绕过 P0 |
| PolicyGuard 留痕 | 集成+C-21 | 未留痕/泄露 P0 |
| flag 文件注入/禁 env | §5.17.5+C-25 | env/明文 P0 |
| 容器隔离 | 集成+Docker 配置 | 共网/出网/端口 P0 |
| DB 最小权限 | C-18 | 多授权/PUBLIC P0 |
| 鉴权回查 | 集成（降级旧 JWT） | 信任 JWT P0 |
| 日志脱敏 | C-25+审查 | 敏感串 P0 |

安全验收是交付门槛；任一 P0 未关不得合并/宣称完成。

## 6. 提交门禁

### 6.1 builder 本地提交前（缺一不可）

```bash
git diff --check
python scripts/contract_audit.py --mode dev        # 始终必跑；必须 exit 0
python -m pytest backend/tests -q                  # backend/tests 存在时必须跑
npm --prefix frontend test -- --run                # frontend/package.json 存在时必须跑
npm --prefix frontend run build
```

1. 审计退出码必须为 0；非 0 不得提交。2. 测试必须实际运行，禁止凭代码阅读宣称通过。3. 不得 `git commit --no-verify`。4. 不得修改审计脚本/基准/金样来变绿。5. 交付三件套未完成不得提交。

**骨架期适用条件**：`backend/tests` 与 `frontend/` 尚不存在时，pytest/npm 命令按“存在时必须跑”执行，不得伪造通过；CI `backend-tests`/`frontend-tests` 以 `::warning::` NOTICE 输出（不计为 PASS），集成开始前必须创建测试/前端并让门禁真实执行。builder.md 的“有测试时必须跑/前端存在时必须跑”与本条一致。

**审计门禁现状**：2026-12-05 phase2 v1.4 落盘后 `--mode dev` 实测 **exit 0（13 PASS / 0 FAIL / 15 NI）**，本条的 exit 0 门禁已达成；15 项 NI 仍是“文档有、代码无”的未实现项，不得计为 PASS（§8.8）；release 模式门槛见 §6.2.1，未达成前不得宣称可发布。不得用 `--check` 跳过检查、修改期望值或降低严重度变绿；若用户书面批准阶段性放行，须按 §8.7 记录豁免（`文件:行号+owner+到期日+用户批准`），口头放行无效。

### 6.2 CI 必跑任务

| Job | 内容 | 失败 |
|---|---|---|
| `path-guard` | 按分支前缀校验变更路径 | 越界 P0，阻断 |
| `audit-self-test` | `contract_audit.py --self-test` | 自测失败，阻断 |
| `contract-audit` | PR 用 **base 分支**审计脚本跑 `--mode dev`；main 推送用 main 分支脚本跑 `--mode dev`；**release 仅 `v*` tag 触发**（R-006） | PR/main dev 非 0 阻断；tag release 非 0 阻断并受 §6.2.1 门槛约束 |
| `contract-artifact-drift` | OpenAPI 与前端类型生成物漂移 diff（phase2 §5.18；W3 生成器落地后启用） | 非零 diff 阻断 |
| `backend-tests` | pytest + 覆盖率门槛 | 失败/低于门槛阻断 |
| `frontend-tests` | `npm ci` + lint + test + build | 失败阻断 |
| `secret-scan` | flag/密钥/token/Cookie 扫描 | 命中 P0，阻断 |
| `import-boundary` | C-26 AST/import 图 | 越界 P0，阻断 |

覆盖率门槛（治理默认，调整需用户批准）：后端整体 line ≥80%，`security/agents/domain` 确定性内核 ≥90%；前端 `src/api/**`、`src/features/**` line ≥70%；沙箱异常三件套（启动超时/心跳回收/重启对账）必须有测试，不以百分比替代。

分域 90% 启用时点（R-009，2026-12-05 用户批准）：`security/agents/domain` 包不存在时该分域无度量对象、不计入；自 W1 对应包落地起按本条默认生效，不再单独审批；W0 仅启用后端整体 line ≥80%。

骨架期例外：`backend/tests` 无测试文件、`frontend/package.json` 不存在时，对应 CI job 输出 NOTICE（当前工作流为 `::warning::`），不计为 PASS，也不视为门槛已达成；集成开始前必须闭合。

### 6.2.1 演示前 release 门槛（R-006）

1. `release` 模式仅由 `v*` tag 触发（`.github/workflows/contract-audit.yml`）；PR 与 main 推送使用 `dev` 模式，避免日常开发因未实现项常红。
2. 演示/发布前必须满足：`python scripts/contract_audit.py --mode release` 退出码 0。
3. release 门槛以 NOT_IMPLEMENTED 清零为准：全部 P0 检查项（C-01/C-02/C-04/C-05/C-07/C-16/C-21/C-23/C-25/C-26）不得存在 NI；P1 项在 release 下同样映射为阻断（§8.4），故须同步清零或按 §8.7 书面豁免。
4. 豁免必须记录 `文件:行号+owner+到期日+用户批准`（§8.7）；口头放行无效，不得以 `--check` 跳过、修改期望值或降低严重度。
5. tag 发布流水线不得复用 PR 的 dev 结论；release 结果与 tag 一一对应，失败不得发布。

#### 6.2.1 R-088 · W3 无前端差分的限定适用范围

用户单次批准。依据 §2.6，须先在有效工作树独立登记、通过代码和安全专项审查并单独固化。本条不自行授权其生效，不改变仓库保护、工作流或任何检查的原始状态。仅适用于本轮 G0 数据库工作流整改、本条单文件同步和以 4cf097a2ad2c 为目标内容的七批契约与未接线适配。除治理同步外不接受其他基线漂移。仅限本轮授权期（最迟 2026-12-23 14:34 UTC），自撤回、到期或本批结束即失效。
- 必须独立核对 main、候选和实际合并结果均无前端、前端改动、对外入口或部署变更。仅此前提下，保留 frontend-tests 运行及缺席警告，单列为不适用，不计 PASS。没有执行该作业、出现其他异常或证据不足均不得适用。
- §6.1、§6.2 的集成前闭合要求对前后端集成照旧。首个涉及前端的变更即恢复全量要求。其余适用检查须真实成功，含后端、数据库、覆盖、安全、审批和最终 SHA 复核。禁止删检、绕过保护、放行故障草稿、真实运行器、部署或学生使用。

### 6.2.2 R-094 · W3 生命周期适配的前端适用条件

依 §2.6，用户单独批准，须在有效工作树独立登记、经代码与安全专项审查并单独固化后生效。本条不自行授权。仅限本条单文件同步和从 d715cec6033b 至 f99b6728e7b1 的十一批生命周期判定及配套测试，除本条同步外不接受基线漂移。撤回、本轮结束或 2026-12-24 05:30 UTC 以先到者为准，届时失效。
- 逐批核对 main、候选及实际合入树均无前端，且无对外入口或部署变更。须保留 frontend-tests 实跑及前端缺席警告，单列不适用，不计 PASS。作业未运行、出现其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁须全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。本条不授权接线、部署或学生使用。

### 6.2.3 R-097 · W3 独立验证者的前端适用条件

依 §2.6，用户单独批准，在有效工作树独立登记、经代码与安全专项审查并单独固化后生效。本条不自行授权。仅限本条单文件同步与基线 fb89dc91250c 至 5ffb58c8b634 的独立验证者本地契约、实现及测试，除本条同步外不接受基线漂移。撤回、本轮结束或 2026-12-24 10:01 UTC 以先到者为准，届时失效。
- 逐批核对 main、候选及实际合入树均无前端，且无对外入口或部署变更。保留 frontend-tests 实跑及前端缺席警告，单列不适用，不计 PASS。未运行、其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。本条不授权接线、部署或学生使用。

### 6.2.4 R-102 · 通用场景与隔离判据的前端适用条件

依 §2.6，用户单独批准，在有效工作树独立登记、经代码与安全专项审查并单独固化后生效。本条不自行授权。仅限本条单文件同步、R-099、R-100、R-101 按 8280da491587 → 2c7d40bddbbe → 333464715ad3 → b7880ed69a0f 依次集成，除本条同步外不接受基线漂移。撤回、本轮结束或 2026-12-24 10:54 UTC 以先到者为准，届时失效。
- 逐批核对 main、候选及实际合入树均无前端，且无对外入口或部署变更。保留 frontend-tests 实跑及前端缺席警告，单列不适用，不计 PASS。未运行、其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。本条不授权接线、部署或学生使用。

### 6.2.5 R-104 · 布设、隔离与撤权审计的前端适用条件

依 §2.6，用户单独批准，在有效工作树独立登记、经代码与安全专项审查并单独固化后生效。本条不自行授权。仅限本条单文件同步与 R-103 A1–A4 按 8c28550e3a00 → ceff4232732d → 1e5e2f00874c → 00f57b2524a2 → b5a2f8ccc6e4 依次集成，除本条同步外不接受基线漂移。撤回、本轮结束或 2026-12-24 12:40 UTC 以先到者为准，届时失效。
- 逐批核对 main、候选及实际合入树均无前端，且无对外入口或部署变更。保留 frontend-tests 实跑及前端缺席警告，单列不适用，不计 PASS。未运行、其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。本条不授权接线、部署或学生使用。

### 6.2.6 R-107 · 沙箱只读列表与详情的前端适用条件

依 §2.6，须用户单独批准、有效工作树登记、独立代码及安全审查并单独固化后生效。本条不自行授权。仅限本条单文件同步与 R-105、R-106 两项后端 GET 按 04e1c218d972 → 784e937d8bc6 → a79ad983310e 依序集成。除本条外不接受基线漂移。撤回、本轮结束或 2026-12-24 14:22 UTC 以先到者为准，届时失效。
- 逐批核 main、候选及合入树均无前端、无实际对外开放或部署。保留 frontend-tests 作业实跑及缺席警告，单列不适用，不计 PASS。未执行、其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。不授权运行器、实库专项、部署或学生接入。

### 6.2.7 R-108 · 既有业务十五批的前端适用条件

依 §2.6，须用户单独批准、有效工作树登记、独立代码及安全审查并单独固化后生效。本条不自行授权。仅限本条单文件同步与 既有业务 X、Y、R1–13 从 c48580ae47ca 起按以下树序集成。除本条外不接受基线漂移。撤回、本轮结束或 2026-12-24 15:23 UTC 以先到者为准，届时失效。
- X 48eb46b8573f、Y 215925c8eccc、R1 55524471bd4d、R2 8fc401cdb297、R3 fde125e785ce、R4 25f403334a6a、R5 3cd3ea39cccb、R6 33194ab68ad9、R7 5a4488e41a72、R8 da7de139a453、R9 22c361fa4330、R10 2cec9a2e100a、R11 ab819b7d64bb、R12 6e408d335716、R13 8ffa65c5e3f6。R1–11 组合验收前不放行中间态。
- 逐批核 main、候选及合入树均无前端、无实际对外开放或部署。保留 frontend-tests 作业实跑及缺席警告，单列不适用，不计 PASS。未执行、其他前端异常或证据不足即停。首个涉及前端的变更适用完整集成要求。
- 其余适用门禁全部实跑成功，保留后端、数据库、覆盖率、安全、独立双审、警告核验、审批、讨论及最终 SHA 复核。禁止删检、绕过保护或放宽发布条件。不授权运行器、实库专项、部署或学生接入。

**R-109 续行**　用户另批，自独立登记、双审及单独固化起，仅对 66b4464186bf 之后的本条单文件治理同步及 R2–R13 以本段替代上列对应锁树。#219 保留原草稿，不重跑。原截止、R1–11 联验、前端适用条件与所有其他门禁不变。
- 除本条外，仅将上列各批的 backend/tests/integration/test_session_detail_api.py 替换为 Git blob 5fda9928b913f3114f1983a55c3376138cff5300，保留生产鉴权和只读事务。按原口径，以下树不含本条治理差分，合入前后另核实际父提交和完整树。
- R2 0a41f576685a、R3 839f468d52e4、R4 3dbae30d648c、R5 82de04090105、R6 23d450e9cffb、R7 1b7524511a08、R8 e16d83354387、R9 5b46e5536028、R10 967446841c39、R11 1aacd3664737、R12 ff2e98c36f86、R13 664a5b711553。不接受其他漂移。

### 6.2.8 R-114 · 通用运行器本地只读接口的前端适用条件

依 §2.6 经用户单独批准、有效树登记、独立代码与安全专项审查及单独固化后生效。本条不自行授权。仅限本条单文件治理同步与 R-113 A/B/C 三批，基线 3df4f5a79f74，扣除本条后的树依次 4e44ac832a13、45f5e7e69ce7、808e912f7e30。B/C 联验。撤回、本轮结束或 2026-12-25 15:47 UTC 以先到者为准。
- 每批核主线、候选和合入树均无前端、实际开放或部署。保留 frontend-tests 实跑及前端缺席警告，单列不适用，不计通过。未执行、其他前端异常或缺证即停。涉及前端时适用完整门禁。
- 其余检查须实跑成功，保留后端、契约库、覆盖率、安全、审查、审批讨论、警告和最终 SHA 核验。不得删检、绕过保护或放宽发布条件。不含其他测试差分、真实接线、实库专项或部署。

### 6.2.9 R-115 · 原运行器测试集成的前端适用条件

依 §2.6 经用户委托监督会话独立批准、有效树登记、独立代码及安全审查并单独固化后生效。本条不自行授权。仅限本条单文件同步及 R-115 原九组测试与辅助文件，基线 e8a4239aa8a2。撤回、本轮结束或 2026-12-19 00:17 UTC 以先到者为准。
- 除本条外不得漂移。扣除本条后树依次为 1 2bdd8aa13351、2 9071080b4185、3 0f2f8fcd39b3、4 1af7caa1f229、5 b3d98b414d90、6 43746d6732c3、7 9064350df1a1、8 d547a682545b、9 b5ccccb10e3f。组 2、3 必须联验，辅助单独不计新增测试成果。
- 逐批核主线、候选与合入树均无前端、实际开放或部署。保留 frontend-tests 实跑与前端缺席警告，单列不适用，不计通过。缺证、未执行或其他异常即停。涉及前端时恢复完整要求。
- 其余门禁全部实跑成功。保留后端、契约库、覆盖率、安全、独立双审、警告、审批讨论与最终 SHA 核验。不删检、不绕过保护、不放宽发布条件。不授权改源码、依赖、工作流、部署、实机或实库专项。

### 6.2.10 R-123 · W4 历史事件查询的前端适用条件

D09-A 经用户确认，仅在有效树单独登记、独立代码与安全专项审查通过并单独固化后，按另批的正式交付授权使用。责任人为主会话。仅限本条及版本头的单文件治理同步、读取层和查询路由两批，依次各一次。用户撤回、授权到期、本轮结束或 2026-12-26 13:49 UTC 以先到者为准，届时失效。
- 以 main 提交 35e14bb2c3ab26ec6254fd3f701bfc24bcc8f39c 为起点。仅还原本条及版本头后，治理、首批、第二批完整树须依次等于 5cc5598601a1a7ed2845cb73594b3a703316ebdc、9b434b06f5320f10eadf9d2ed0316943fbe47487、e7751bf8d1239cb46aeee9f407dd17c6b5d7cff9。另核真实父提交、治理差分、最终 SHA 与完整合入树，漂移即停。
- §6.1、§6.2 仅前端缺席按本条处理。逐批核对主线、候选和合入结果均无 frontend/、无外部接线、实际开放或部署。后端新增 GET /api/v1/events 不授权对外开放。本地前端命令记未执行。每次 PR 与 main 的 frontend-tests 均须实跑成功且保留工作流第 348 行缺席警告，前端验收单列不适用，不计 PASS。缺证、跳过或其他异常即停。涉及前端即恢复完整要求。
- 其余适用门禁须实跑成功，保留后端全量、契约实库、覆盖率、安全、独立双审、警告核实、审批、讨论和分支保护。不得删检、变更工作流、绕过保护或放宽发布条件。本条不授予实库、提交、推送、CI、合并、部署或学生使用权限。

### 6.2.11 R-136 · W4 续读与联合验收的限定适用条件

用户批准 D22-A。主会话负责，代码和安全独立双审通过后，仅适用于以 c28edbf115ab3733a63506f7aca66e77b4218299 为起点的下列五批，依次各一次。用户撤回、本轮结束、2026-12-20 11:36 UTC 取最早者，届时失效。不得延用 §6.2.10。
- 逐批锁定原父提交、治理单文件内容、实际完整树和最终 SHA。仅将本条和版本头还原至起点后，五批完整树须依次为治理 f312042491f03c38c099e1f33fdd2dac2d747955、B 契约和序号样例 02cb848c93175eb5457d77ed1e74bdc6c5bad365、C 教学回归 5c0d17570a3c7e493d90345d5beab0f9a412b5ad、E 请求往返 e5d9bc7dd43a59638084f0dfd6274c2a42821e29、D21 两通道联测 0e4bfeabdb8fa5209a5d6bd9f8876f174c43566a。不得混入其他变更。
- 仅当主线、候选和合入树一直没有 frontend/ 且无外部接线或部署，§6.1、§6.2 的前端项单列不适用。本地 npm 未执行，前端不得计通过。PR 与 main 的 frontend-tests 均须实跑成功且核实主线工作流第 348 行的缺席警告。出现前端即恢复完整要求。漂移、缺证、跳过、异常均停。
- 根 tests/unit 在本轮为独立离线核验。逐业务树锁 Python 3.12、48 项依赖、Node 24.21.0 和适用文件摘要。自 B 起强制执行 event_wire.py → event_sequence.test.mjs，核 9 组、无跳过及空输入拒绝。自 E 起另执行 event_wire.py → event_resume.mjs → event_resume.py，核三次查询、五个起点及两次拒绝。逐段核非空输出、真实退出码及负例。不得以 CI 成功代替。
- 治理单文件独立同步。业务四树分别核后端全量、独占契约库及覆盖，适用安全门槛不变。保留独立审查、主会话复验、警告核对、全部适用 CI、保护和审批，不改工作流。本条不授予执行、合并、发布或学生访问权限。

### 6.2.12 W6 治理与注册架构师两批的限定适用条件

仅经用户书面批准、主会话负责的两批，顺序为本条及版本头、R-159 注册角色原件。2026-12-24 16:00 UTC、用户撤销或两批结束取最早。各批一次，不承接历史授权。
- 起点 2aa6d2d7ec24673ca181d6a894910c87f09d6e43。只将本文件恢复至起点后，两批完整树须依次为 50de397a7d75f740fe4c2bb86c3247147cc0718e、9473ae8126def6a2b5ae4dd1e4992a949ab5f7ea。锁定每批实际父提交、治理文件、完整树及最终 SHA。禁止其他差分。
- 仅当起点、候选和合入树始终缺少 frontend/ 且无业务、外部接线或部署变化，§6.1、§6.2 前端项可单列不适用。本地未执行 npm，PR 和 main 的 frontend-tests 必须真实运行、成功且核缺席警告，均不得将警告计为通过。
- 仅这两份非业务差分，§6.1 本地后端全测须经另行书面限定，延至各批 PR 真实后端和独立契约库检查，合入前必须核全部适用测试、覆盖与警告，合后复验。未批准延期不得提交。保留其余检查、独立双审、主验、保护和审批。
- 漂移、额外差分、缺证、跳过、异常、到期即停。不得据此授权 CI、实库、费用、合入、发布、修改工作流或扩展至其他批次。

### 6.3 GitHub 手动配置步骤（用户执行）

1. 将 `.github/CODEOWNERS` 推送到 main。示例（替换 `<owner>`）：

```text
/docs/ @<architect-or-main>
/scripts/ @<audit-owner>
/.github/ @<main>
/.claude/ @<main>
/docker/ @<main>
/config/ @<main>
/backend/ @<backend-reviewer>
/frontend/ @<frontend-reviewer>
```

2. 仓库 Settings -> Branches -> Add branch protection rule；Branch name pattern 填 `main`。
3. 勾选 Require a pull request before merging；Required approvals 填 1（若只有单一维护者，填 0，但必须保留以下全部状态检查，并在治理记录中注明补偿控制）。
4. 勾选 Dismiss stale approvals；勾选 Require review from Code Owners。
5. 勾选 Require status checks to pass；选择 `path-guard`、`audit-self-test`、`contract-audit`、`backend-tests`、`frontend-tests`、`secret-scan`、`import-boundary`；勾选 Require branches to be up to date。
6. 勾选 Require conversation resolution；勾选 Require linear history（推荐）。
7. 勾选 Do not allow bypassing the above settings（include administrators）。
8. 取消 Allow force pushes；取消 Allow deletions；Save。
9. Settings -> Rules -> Rulesets 可替代第 2~8 步：target `main`，require PR + required checks + block force push，bypass list 留空；另建 `v*` tag ruleset 限制创建/更新/删除。
10. Settings -> Actions -> General：Workflow permissions 设 Read-only；fork PR 需批准；禁止 Actions 直接 push main。
11. 只有单一维护者时：必须使用 PR（不可直推）、必须等全部 status checks 绿、合并前人工看 diff。仅在 §2.6 用户明确授权自动合并且仓库要求审批人数为 0 时，由独立审查员审查差分、主会话复核后合并，保留两项记录。

### 6.4 审计脚本完整性

1. PR 的 `contract-audit` 必须用 base 分支脚本，防止 PR 改脚本自证：

```bash
git show "origin/${GITHUB_BASE_REF}:scripts/contract_audit.py" > /tmp/contract_audit_base.py
python /tmp/contract_audit_base.py --root "$GITHUB_WORKSPACE" --mode dev
sha256sum /tmp/contract_audit_base.py | tee artifacts/audit-script.sha256
```

2. 修改审计脚本必须单独 `audit/*` PR、`audit-change` 标签、main/用户批准、`--self-test` 通过；不得与业务代码同 PR。
3. CI 不得对审计步骤使用 `continue-on-error`、`|| true`、`if: always()` 或跳过条件。
4. 审计基准（文档版本、检查登记表、期望值）变更必须与脚本变更同 PR 说明，并由 main 审查。

### 6.5 禁止的绕过行为

`--no-verify`；`continue-on-error`；`|| true`；删除/跳过失败测试；修改审计脚本/金样/期望值；把 P0 写成 P2；用 `# noqa`/`type: ignore` 掩盖契约错误；在业务 PR 夹带依赖/CI/权限变更；force push 受保护分支；直接向 main 提交。违反者 PR 关闭，按治理违规上报用户。

### 6.6 提交信息与追溯

```text
<type>(<scope>): <subject>

Contract: phase2 v1.4 §3.3, §2.2
US: US-002
Audit: PASS (exit 0; 13 PASS / 0 FAIL / 15 NI)
Tests: 42 passed, 0 failed, 2 skipped
Blocked: none
```

`type` 取 feat/fix/test/refactor/chore；`chore` 不得改变业务行为。每个 PR 必须关联 US/M/C/S/决议编号与 phase2 章节。审计行必须如实抄录退出码，不得把 exit 2 写成 PASS。

### 6.7 失败处理

1. 代码缺陷：builder 修复并重跑。2. 文档缺陷（如错误码重复）：builder 不得改 docs，提交 BLOCKED，architect 升版后再继续。3. 环境缺陷：注明环境、命令、错误，不能在交付中写“通过”。4. 审计脚本缺陷：停用该检查并上报，不得静默跳过；修复走 `audit/*` PR。

## 7. 模块交付三件套模板

### 7.1 契约对照表

| 序号 | 契约来源 | 契约条目 | 实现位置 | 状态 | 偏差说明 | 验证证据 |
|---|---|---|---|---|---|---|
| 1 | phase2 §3.3 / US-002 | POST /sessions | `backend/.../sessions.py:42` | 已实现 | 无 | `tests/...::test_start_session` |
| 2 | phase2 §2.2 表 8 | sessions 列/约束 | `backend/.../models/sessions.py:15` | 已实现 | 无 | 迁移测试/审计 C-16 |

规则：每个改动的路由/表/字段/事件/配置/权限必须有行；“已实现”必须有代码+测试证据；“部分实现”列出缺口；“未实现”必须对应缺口 ID；不得只写汇总。

### 7.2 测试结果

```text
- Commit: <SHA>；环境: <OS/Python/Node/DB/Docker>
- 命令: python -m pytest backend/tests -q
- 结果: 42 passed, 0 failed, 2 skipped
- 覆盖率: line 83.4%（门槛 80%）；branch 71.2%
- 审计: python scripts/contract_audit.py --mode dev -> exit 0 | exit 2（缺口清单）
- 未执行: sandbox timeout e2e（需 Docker；CI job sandbox-e2e）
- 跳过原因/风险: <逐条>
```

规则：粘贴实际命令与最后摘要，不得转述；覆盖率写 line/branch 与门槛；审计退出码必须列出；未执行测试必须写原因、替代 CI、风险；禁止“代码阅读确认通过”。

### 7.3 缺口上报

| ID | 类型 | 位置 | 影响 | 严重度 | 阻塞? | 建议 | 决策人 |
|---|---|---|---|---|---|---|---|
| GAP-001 | CONTRACT_AMBIGUOUS | phase2 §3.3 | 前端错误映射 | P1 | 是 | 升版澄清 | architect |

类型：CONTRACT_MISSING/CONTRACT_AMBIGUOUS/STATE_INCONSISTENCY/UNIMPLEMENTED/UNCOVERED_EXCEPTION/TECH_RISK/DEPENDENCY/DECISION_NEEDED。规则：无缺口写“未发现”；每个“部分/未实现”必须有缺口 ID；阻塞项必须关联 BLOCKED ID；不得把缺口藏在散文里。

### 7.4 验收

main Claude 检查三件套完整性、测试真实性、缺口是否隐藏、契约对照是否覆盖全部改动、审计是否通过。缺一退回；虚假测试声明按治理违规处理。

## 8. 契约审计方案（附录 A）

### 8.1 目标、非目标、计数口径

目标：在编码前/提交前发现契约漂移；输出可定位、可复核、可机器读取的三态结果。非目标：不替代集成/e2e；不判定业务语义；不自动修文档/代码；不用 LLM 推断缺失字段；不把跳过/不可解析计为 PASS。

计数口径：按 §0.2 契约对象计数，字段级断言在对象内展开，不重复计数；路由按 **HTTP 操作**计（一个方法行内的多方法展开为多个操作）；错误码按**去重后的唯一码**计（同一码重复登记属文档缺陷，不重复计数）。phase2 关键契约共 **619** 个对象（口径与明细见 §8.6）。

### 8.2 三态与严重度

PASS = 执行且一致；FAIL = 违规/不可解析/文档内部矛盾；NOT_IMPLEMENTED = 文档有、代码无。FAIL 必须含 `文件:行号`、检查 ID、expected、actual、contract_ref。P0 = 对外契约冲突/安全红线/DDL 结构/越权；P1 = 字段/事件/配置/权限/一致性；P2 = 计数/文档卫生/查询参数完整性。P2 FAIL 默认不阻断，但不得显示为 PASS；`--strict-p2` 可阻断。

### 8.3 检查项登记表（28 项，v2.2 全部注册）

状态列说明：“检查实现”指 `contract_audit.py` v2.2 的已落码检查逻辑；“实测”为 2026-12-05 phase2 v1.4 落盘后 `--mode dev` 运行结果。v1.0 的“已实现（雏形）”表述作废。**登记规则超出已落码范围的检查按“部分实现”标注，未实现部分不得计为 PASS。**

| ID | 检查项 | 对象/来源 | 判定规则（摘要） | 严重度 | 检查实现（v2.2，诚实标注） | 2026-12-05 实测（v1.4 复测） |
|---|---|---|---|---|---|---|
| C-01 | 后端路由 vs §3.3 | 路由注册/鉴权/schema；§3.3、OpenAPI、api/v1 | 多/错方法路径/鉴权=P0；文档有代码无=NI | P0 | **部分实现**：仅解析代码方法+路径并与 §3.3 比对；§3.3 鉴权列未比对（鉴权规则未实现） | NI：`DOC_ROUTES_UNIMPLEMENTED(83)`（仅 GET /healthz 已实现） |
| C-02 | 前端 API vs 后端路由 | `frontend/src/api/**`；§3.3/OpenAPI | 多调用/错路径=P0；无前端=NI(NO_FRONTEND) | P0 | 已实现（存在性分支；参数化路径 `{param}`→单段匹配已修复，夹具 c02_param_path_valid） | NI：`NO_FRONTEND` |
| C-03 | 路由表内部完整性 | §3.3 表 | 重复/路径参数/类型未定义=P1；缺回溯=P2 | P1 | 已实现（解析路由表与类型引用） | PASS（67 类型引用、84 路由行核验一致） |
| C-04 | OpenAPI diff vs §3.3 | openapi.json；§3.3 | 读 `artifacts/openapi.json`，operation 对齐 §3.3，schema/security 对齐 §3.5/§3.3；WS 由 C-05/C-22、`/range` 四方法展开；多 operation/schema/security=P0；无产物=NI | P0 | **部分实现（operation-only）**：仅比对 operation 集合与 §3.3；schema/security 级 diff 未实现（§5.18 语义待 `audit/*` PR） | NI：`NO_OPENAPI_ARTIFACT` |
| C-05 | 特殊通道 | /range 4 方法、WS、SSE；§3.7/§3.9/§5.16 | 多方法/绕过认证=P0；语义缺失=P1；无代码=NI | P0 | 已实现（存在性） | NI：`NO_REALTIME_CODE` |
| C-06 | TS vs Pydantic | §3.4/§3.5 | 字段/类型/可空/枚举/必填不一致=P1；仅引用未展开=NI；不可解析=FAIL | P1 | 已实现（解析 TS/Pydantic 字段逐条比对 + R-003 乙类等价规则；11 个 c06 夹具） | **PASS（94 对模型字段一致）**（R-004；G-03/G-08/G-09 关闭） |
| C-07 | 后端 schema vs §3.5 | Pydantic/路由 schema | 多字段/模型=P0；少字段=P1；`extra=forbid` 缺失=P1；无模型=NI | P0 | **部分实现（字段名级）**：AST 解析代码模型并与 §3.5 字段名级比对；`extra=forbid` 检查未实现（§5.18 语义待 `audit/*` PR） | NI：`NO_BACKEND_MODELS` |
| C-08 | 前端类型 vs §3.4/OpenAPI | frontend types/client | 以 §3.4 为参考对 `frontend/src/api/schema.gen.ts` 字段级比对，防生成物自证；helper 只允许嵌套于 `components["schemas"]`/`$defs`，顶层多出类型=P0；多字段=P0；少字段=P1；无前端=NI | P1 | **部分实现（名称级）**：仅类型名级存在性（读 `schema.d.ts`）；字段级比对未实现（§5.18 语义待 `audit/*` PR） | NI：`NO_FRONTEND` |
| C-09 | 枚举全集 | TS/Pydantic/DB CHECK/EventType/M | 代码多值=P0；文档间不一致=P1；不可解析=FAIL；无代码=NI | P1 | 已实现（DB CHECK 与 TS union 逐域比对；无 TS 对应域判 NI） | **NI：`ENUM_DOMAINS_UNCOVERED(3)：ck_messages_kind、ck_sim_runs_status、ck_learning_signals_kind`** |
| C-10 | 复杂类型人工清单 | Record/dict/JSONB 无 schema | 未登记/无审查签署=P1 FAIL；无复杂类型=PASS | P1 | 已实现（扫描复杂类型并核对清单类型行；夹具 c10_missing_type_line） | PASS（9 个复杂类型已登记；首版待用户验收） |
| C-11 | M-01~M-08 字段 | phase1 §3.2 vs phase2 | 缺字段/类型=P1；改名/多外部字段=P0 | P1 | 已实现（锁定字段存在性） | PASS（17 个锁定字段存在） |
| C-12 | 路由错误码登记 | §3.3 错误列 vs §3.2 | 未登记/状态不一致=P1；无路由表=FAIL | P1 | 已实现（登记与 HTTP 状态核对） | PASS（27 错误码已登记且 HTTP 状态一致；R-001） |
| C-13 | 代码错误码登记 | raise/错误构造/前端映射 | 未登记/硬编码=P1；无代码=NI | P1 | 已实现（扫描代码错误码） | NI：`NO_ERROR_CODE_USAGE` |
| C-14 | 错误码唯一性 | §3.2/路由表 | 同一码多 HTTP 状态=P1；重复行=P2 | P1 | 已实现（按码聚合 HTTP 状态与重复行） | PASS（55 错误码状态唯一；R-001） |
| C-15 | 错误响应覆盖 | 异常处理器/ApiError | 非统一信封/裸 500=P1；无 API=NI | P1 | 已实现（异常处理器 + 统一信封存在性） | **NI：`NO_ERROR_ENVELOPE_IMPL(handlers=[], envelope=False)`** |
| C-16 | DDL vs Alembic vs ORM | §2.2、迁移、模型 | 列/类型/可空/默认/PK/FK/CHECK=P0；索引/注释=P1；无迁移=NI | P0 | 已实现（三源逐表比对） | PASS（25 表一致） |
| C-17 | 表计数 | 声明/DDL/迁移/ORM | 任一不等=P2；声明缺失=FAIL | P2 | 已实现 | PASS（25/25/25/25） |
| C-18 | DB 权限矩阵 | §2.6 vs GRANT | 多授权/PUBLIC=P0；少授权=P1；无 GRANT=NI | P1 | 已实现（存在性） | NI：`NO_GRANT_MIGRATION` |
| C-19 | system_config 种子 | §2.3.2 vs 迁移/代码 | 缺键/值类型/写死=P1；无种子=NI | P1 | 已实现（文档与迁移双向比对） | PASS（41 键双向一致） |
| C-20 | EventType vs payload | §3.8/§3.8.1 | 枚举/payload 缺一=P1；重复=P1 | P1 | 已实现（双向覆盖） | PASS（49 事件 ↔ payload 一致） |
| C-21 | 事件生产/消费 | emitters/SSE/前端 | 多事件/敏感 payload=P0；缺字段/未知消费=P1；无代码=NI | P0 | **部分实现**：仅事件发布字符串/枚举登记核对；敏感 payload 检查未实现 | NI：`NO_EVENT_EMITTER_CODE` |
| C-22 | SSE/WS 帧 | §3.7/§3.9 | 认证缺失=P0；帧/重放不符=P1；无代码=NI | P1 | 已实现（存在性；帧级校验待集成测试） | NI：`NO_REALTIME_CODE` |
| C-23 | SM 内部 API | §3.10 | 鉴权/caller 越权=P0；字段/错误码=P1；无代码=NI | P0 | 已实现（存在性） | NI：`NO_SM_CODE` |
| C-24 | 查询参数 | §3.3.1 vs 实现 | 多/少/类型/默认值=P1；无路由=NI | P2 | 已实现（代码查询参数路由与 §3.3.1 比对） | **PASS（`无带查询参数的路由实现`：当前仅 /healthz；路由实现后重新评估）** |
| C-25 | 安全红线扫描 | 代码/配置/日志模板 | flag/密钥/env/verify=False/shell=True/直连 provider=P0；无代码=NI | P0 | **部分实现**：flag/凭据字面量/provider SDK/直连扫描；gateway 目录按相对路径豁免。未实现：env 注入、verify=False、shell=True、分离式直连检测 | NI：`NO_LLM_GATEWAY_CODE`（扫描零命中，但机制代码不存在，不能断言安全） |
| C-26 | 智能体边界 | AST/import 图 | agent 互 import/直连 Docker/provider=P0；api 调 worker 内部=P1；无代码=NI | P0 | **部分实现**：AST 覆盖 agent 互 import、docker/provider 越界、api→worker；相对导入已解析，P1 严重度聚合已修复。未实现：agent 直接 import cyberlab.db/asyncpg 检测 | NI：`NO_AGENT_CODE` |
| C-27 | 依赖/许可证 | requirements/package/lock/镜像/Actions | 未批准=P1；禁止依赖/AGPL=P0；范围/无锁/latest=P1；无 CI=NI | P1 | 已实现（依赖白名单/锁定/Actions 白名单+SHA；`-r` 跳过、dev 文件锁定；夹具 c27_dev_file） | PASS（45 依赖合规且全量锁定；R-002） |
| C-28 | DoR | phase2 §7 | P0 未 `[x]`=P1 升级；P1 缺失=P2；表缺失=FAIL | P2 | 已实现（P0/P1 分级扫描） | PASS（P0/P1 全部 `[x]`） |

**C-04/C-07/C-08 实现差距说明**：v2.2 已落码部分为 C-04 operation-only、C-07 字段名级、C-08 名称级（读 `schema.d.ts`）；§5.18 定义的 schema/security diff、`extra=forbid` 检查、`schema.gen.ts` 字段级比对待 `audit/*` PR 实现，实现前不得宣称这三项达到 §5.18 语义。**C-15/C-24 口径说明**：C-15 无 `exception_handler` 与统一信封，判 NI；C-24 无带查询参数路由，判 PASS。主 Claude 交付报告以 JSON `checks[]` 明细为准；若 JSON 与本表不同，以 JSON 回填下一版并复核脚本版本。

v1.0 的 7 项检查已全部并入 v2.1（表计数->C-17；路由引用类型->C-03；路由错误码->C-12；M 字段->C-11；事件覆盖->C-20；config 种子->C-19；DoR->C-28）。v2.1 共注册 28 项，无删除、无降低严重度。

### 8.4 CLI、退出码、输出

```bash
python scripts/contract_audit.py --root . --mode dev|release --format text|json \
  --check C-01,C-06 --self-test --strict-p2 --output artifacts/contract-audit.json
```

退出码：0=无阻断 FAIL；1=存在 P0 FAIL；2=存在 P1 FAIL（无 P0）；3=自测失败；4=审计内部错误/基线解析失败。P2 FAIL 默认不改变退出码；`--strict-p2` 映射为 2。`--mode release` 下 P0/P1 的 NOT_IMPLEMENTED 视为未就绪（P0->1，P1->2）。任何解析失败不得返回 0。

文本输出（2026-12-05 v1.2 复测摘要）：

```text
[PASS] C-17 表计数 (25/25)
[FAIL] C-14 错误码唯一性
  docs/phase2-architecture.md:1181 C-14 expected=每个错误码唯一HTTP状态 actual=SANDBOX_LOST 同时登记于409和410
[FAIL] C-27 依赖与许可证
  .github/workflows/contract-audit.yml:-1 C-27 expected=Actions 固定 commit SHA actual=actions/checkout@v4
[NOT_IMPLEMENTED] C-01 后端路由 vs §3.3 路由清单 reason=DOC_ROUTES_UNIMPLEMENTED(83) path=backend/src
SUMMARY total=28 pass=9 fail=4 not_implemented=15 exit=2
```

JSON 至少含：`schema_version/generated_at/commit/mode/summary{total,pass,fail,not_implemented,exit_code}/checks[{id,name,severity,status,reason,details[{file,line,expected,actual,contract_ref}]}]`。FAIL 必须有 `file:line`；稳定排序按 ID；不得输出敏感原文。**交付报告口径：以 JSON `checks[]` 明细为准；text 摘要只作人读；审计覆盖率按被检查契约条数计（§8.6）。**

### 8.5 自测设计（--self-test）

在临时目录构造 fixture，断言退出码与三态输出；不得读写仓库 docs，不得联网/连 DB/Docker。2026-12-05 实测 `python scripts/contract_audit.py --self-test` 退出码 0。自测共 **39 个用例单元**（38 个 `run_case` 夹具 + 1 组全局不变量断言），与下表 39 行一一对应。

| # | Fixture / 用例 | 故意违规/目的 | 期望 |
|---|---|---|---|
| 1 | clean | 无 | exit 0，全 PASS，C-01 PASS |
| 2 | extra_route | 代码多路由 | C-01 FAIL，exit 1 |
| 3 | extra_model_field | 代码多字段 | C-07 FAIL，exit 1 |
| 4 | missing_model_field | 代码少字段 | C-07 FAIL，exit 2 |
| 5 | unregistered_error | 未登记错误码 | C-13 FAIL，exit 2 |
| 6 | duplicate_error | `SANDBOX_LOST` 双状态 | C-14 FAIL，exit 2 |
| 7 | event_payload_missing | 枚举无 payload | C-20 FAIL，exit 2 |
| 8 | unparseable_complex | 复杂类型无清单 | C-10 FAIL，exit 2 |
| 9 | documented_route_no_code | 文档有代码无 | C-01 NOT_IMPLEMENTED，dev exit 0，不得出现 PASS |
| 10 | table_count_mismatch | 声明 24/实际 25 | C-17 FAIL，dev exit 0 |
| 11 | table_count_mismatch_strict | 同上 + `--strict-p2` | C-17 FAIL，exit 2 |
| 12 | sanitizer_bypass | 直连 provider + key 字面量 | C-25 FAIL、C-26 FAIL，exit 1 |
| 13 | agent_cross_import | 智能体互相 import | C-26 FAIL，exit 1 |
| 14 | p0_p1_mixed_exit_priority | P0 与 P1 同时 FAIL | exit 1（P0 优先于 P1） |
| 15 | c25_no_gateway_code | 无 gateway 代码、扫描零命中 | C-25 NOT_IMPLEMENTED，exit 0（不得假 PASS） |
| 16 | seed_migration_value_mismatch | 迁移种子值与文档不一致 | C-19 FAIL，exit 2 |
| 17 | seed_migration_empty | 迁移种子为空 | C-19 FAIL，exit 2 |
| 18 | c02_unknown_frontend_call | 前端调用未登记路径 | C-02 FAIL，exit 1 |
| 19 | c08_extra_frontend_type | 前端多出未登记类型 | C-08 FAIL，exit 1 |
| 20 | c27_unknown_dependency | 引入未批准依赖 | C-27 FAIL，exit 2 |
| 21 | c25_empty_gateway_dir | gateway 目录存在但为空 | C-25 NOT_IMPLEMENTED，exit 0（不得假 PASS） |
| 22 | c01_multimethod_route | 文档 `GET/POST/PUT/DELETE /range/{sandbox_id}/{path}` 无代码 | C-01 NOT_IMPLEMENTED（多方法展开核验），exit 0 |
| 23 | c25_gateway_positive | gateway 代码存在且无违规 | C-25 PASS，exit 0 |
| 24 | c27_dev_file | `requirements-dev.txt` 含 `-r requirements.txt` 且 dev 依赖已锁定 | C-27 PASS，exit 0（`-r` 跳过与 dev 文件锁定） |
| 25 | c02_param_path_valid | 前端 `/api/v1/classes/123` 匹配路由 `/classes/{class_id}` | C-02 PASS，exit 0（参数化路径匹配） |
| 26 | c26_agent_p1 | agent 导入 `cyberlab.api`（非 P0 越界） | C-26 FAIL（P1 聚合），exit 2 |
| 27 | c10_missing_type_line | 复杂类型未在清单类型行登记 | C-10 FAIL，exit 2 |
| 28 | c06_datetime_string_positive | TS `string` ↔ Py `datetime` 等价（R-003 乙-1） | C-06 PASS，exit 0 |
| 29 | c06_datetime_optional_positive | 可空 datetime ↔ `string \| null` 等价 | C-06 PASS，exit 0 |
| 30 | c06_datetime_list_positive | `list[string]` ↔ `list[datetime]` 等价 | C-06 PASS，exit 0 |
| 31 | c06_datetime_number_negative | datetime vs number 不等价 | C-06 FAIL，exit 2 |
| 32 | c06_datetime_bool_negative | datetime vs boolean 不等价 | C-06 FAIL，exit 2 |
| 33 | c06_datetime_nullability_negative | 可空性标记不一致 | C-06 FAIL，exit 2 |
| 34 | c06_any_unknown_positive | `Any` ↔ `unknown` 等价（R-003 乙-2） | C-06 PASS，exit 0 |
| 35 | c06_record_dict_positive | `dict[str,Any]` ↔ `Record<string,unknown>` 等价 | C-06 PASS，exit 0 |
| 36 | c06_any_string_negative | Any vs string 不等价 | C-06 FAIL，exit 2 |
| 37 | c06_unknown_number_negative | unknown vs number 不等价 | C-06 FAIL，exit 2 |
| 38 | c06_any_concrete_object_negative | Any vs 具体对象类型不等价 | C-06 FAIL，exit 2 |
| 39 | 全局不变量断言组（非夹具） | 每个用例执行后强制校验 | 见下 |

第 **39** 项为贯穿每个用例的强制断言组：FAIL 明细必须含 `file:line/expected/actual`；JSON 输出必须可解析；`total` 必须恒为 28；精确状态断言（如 C-01 PASS、C-25 NI）；fixture 执行前后文件哈希不变（证明检查只读）；退出码与预期严格相等。

脚本 `self_test()` 当前由 38 个 `run_case` 夹具 + 1 组逐用例断言组成，合计 39 个自测用例单元。新增夹具不得减少上述断言；夹具哈希不变用于证明审计不写仓库。v2.1 批次新增 5 个夹具：`c25_gateway_positive`、`c27_dev_file`、`c02_param_path_valid`、`c26_agent_p1`、`c10_missing_type_line`；R-003 乙类批次新增 11 个 `c06_*` 夹具（上表 28–38 行：5 正 / 6 负）。

> **乙类等价规则已合入（R-003）**：`datetime`↔ISO-8601 UTC string、`Any`↔`unknown`、`dict[str,Any]`↔`Record<string,unknown>` 三类解析器等价规则（对应 G-09 的 3 条乙类差异）已随 `audit/*` PR 合入 v2.2 并附 11 个正反夹具；G-09 闭环。

### 8.6 覆盖率模型（以契约条数计，619 个对象）

v1.0 的 618 已作废。本次重算口径：

1. **路由按操作计**：§3.3 当前 81 个方法行；其中 `/range/{sandbox_id}/{path}` 一行含 GET/POST/PUT/DELETE 四个方法，按操作展开为 4 个，故 80+4=**84** 个路由操作（v1.0 的 82 作废）。
2. **错误码按去重计**：phase2 v1.3.2 R-001 后 §3.2 共 **55 条登记**、**55 个唯一错误码**（已删除 409 重复的 `SANDBOX_LOST`，G-02 关闭）；同一码重复登记属文档缺陷，不重复计数，也不增加审计对象数。

| 类别 | 对象数 | 自动可检 | 集成可检 | 人工审查 |
|---|---:|---:|---:|---:|
| 路由操作 | 84 | 45 | 27 | 12 |
| 错误码 | 55 | 35 | 15 | 5 |
| 事件 | 49 | 30 | 14 | 5 |
| 数据表 | 25 | 22 | 2 | 1 |
| DB 权限单元 | 125 | 125 | 0 | 0 |
| system_config | 41 | 30 | 8 | 3 |
| TS 声明 | 105 | 60 | 20 | 25 |
| Pydantic 类 | 42 | 42 | 0 | 0 |
| SM 端点 | 6 | 3 | 3 | 0 |
| WS 帧变体 | 7 | 4 | 3 | 0 |
| 列表接口 | 15 | 15 | 0 | 0 |
| M 模块 | 8 | 2 | 3 | 3 |
| spec_json 分区 | 8 | 4 | 2 | 2 |
| 状态 | 27 | 10 | 12 | 5 |
| 安全红线 | 15 | 4 | 9 | 2 |
| 时序图 | 7 | 0 | 6 | 1 |
| **合计** | **619** | **431（69.63%）** | **124（20.03%）** | **64（10.34%）** |

本次调整明细：路由 82->84（按当前 §3.3 的 81 个方法行重算，`/range` 一行按 GET/POST/PUT/DELETE 展开为 4 个操作，即 80+4=84；净增 2 个对象相对 v1.0 的 82，归入集成可检，需真实代理/容器验证）；错误码登记 56->55（R-001 删除 409 重复行，去重后唯一码仍为 55；对象数不变）。其余类别计数不变，仅因总数变化重算百分比；**619 总数不变**。

> **R-004 口径注**：phase2 v1.4 后 §3.5 Pydantic 类由 42 增至 **101**（新增 59 个：§3.4 视图 51 + `Page` + 6 个分量组件 + `PracticalBreakdown`），619 为 R-004 前口径；如需正式重算覆盖率模型，另立 `audit/*` 任务，不影响 C-01~C-28 的判定。

三分类口径：**自动可检** = 可由 C-01~C-28 静态解析/存在性检查执行；**集成可检** = 需真实 PostgreSQL/Docker/浏览器/代理端到端验证；**人工审查** = 需复杂类型清单、文档语义或人工签署。分类是覆盖率模型，不等于当前 PASS 数；v2.1 实际 PASS/FAIL/NI 见 §8.8。

现状：v1.0 的“现有 7 项检查约覆盖 206/618（33.3%）”为旧脚本估算，已作废，不再沿用。v2.1 已注册 28 项检查；集成可检正式记录 0/124、人工审查 0/64，阶段三随模块交付登记。**审计覆盖率以被检查契约条数计，不以脚本行数/检查项数计；主 Claude 交付报告以 JSON 明细为准。**

### 8.7 维护与变更控制

新增 phase2 章节/字段/路由/事件/表/配置键时，必须同步新增/更新检查登记表与计数（D-02 表计数规则）；审计脚本变更走 `audit/*` PR + 自测；不得删除检查、降低严重度、扩大 NOT_IMPLEMENTED 豁免来变绿；豁免必须 `文件:行号+owner+到期日+用户批准`，不得全仓 allowlist。

### 8.8 全量基线实测（2026-12-05 phase2 v1.4 落盘复测，替代 v1.0~v1.3 口径）

执行：`python scripts/contract_audit.py --mode dev`（phase2 v1.4 落盘后）。结果：**SUMMARY total=28 pass=13 fail=0 not_implemented=15 exit=0**。PASS = C-03/C-06/C-10/C-11/C-12/C-14/C-16/C-17/C-19/C-20/C-24/C-27/C-28；其余 15 项 NI。历史口径备查：R-004 前复测为 12 PASS / 0 FAIL / 16 NI，exit 0（C-06=NI `VIEWS_NOT_EXPANDED(52)`）；更早的 9 PASS / 4 FAIL / 15 NI，exit 2（G-02/G-05/G-08/G-09）已全部关闭，不再作为当前基线。

**dev 模式语义**：FAIL（P0/P1）决定退出码；NOT_IMPLEMENTED 仅记录、不计 PASS、不阻断。`release` 模式下 P0/P1 的 NOT_IMPLEMENTED 分别映射 exit 1/2。当前 exit 0 由零 FAIL 产生，§6.1 的“exit 0 才可提交”已达成；**15 项 NI 仍是“文档有、代码无”的未实现项，release 门槛（§6.2.1）未达成**。

| ID | 实测状态 | 实测依据/缺口 |
|---|---|---|
| C-01 | NI | `DOC_ROUTES_UNIMPLEMENTED(83)`，path=`backend/src`（仅 GET /healthz 已实现） |
| C-02 | NI | `NO_FRONTEND`，path=`frontend/src` |
| C-03 | PASS | 67 类型引用、84 路由行核验一致 |
| C-04 | NI | `NO_OPENAPI_ARTIFACT`，path=`artifacts/openapi.json`（W3 生成器落地后重跑） |
| C-05 | NI | `NO_REALTIME_CODE`，path=`backend/src/cyberlab/realtime` |
| C-06 | PASS | **94 对模型字段一致**（§3.4 全部非泛型接口 + §5.9.1 `PracticalBreakdown`；R-004，G-03/G-08/G-09 关闭） |
| C-07 | NI | `NO_BACKEND_MODELS`，path=`backend/src`（backend 模型落码后重跑） |
| C-08 | NI | `NO_FRONTEND`，path=`frontend/src`（`schema.gen.ts` 生成后重跑） |
| C-09 | NI | `ENUM_DOMAINS_UNCOVERED(3)：ck_messages_kind、ck_sim_runs_status、ck_learning_signals_kind`（3 个 DB CHECK 无 TS 对应；不得计为 PASS） |
| C-10 | PASS | 9 个复杂类型已在 `tests/contract/manual_review_list.md` 登记（首版待用户验收） |
| C-11 | PASS | 17 个 M 锁定字段存在 |
| C-12 | PASS | 27 错误码已登记且 HTTP 状态一致（R-001，G-02 关闭） |
| C-13 | NI | `NO_ERROR_CODE_USAGE`，path=`backend/src` |
| C-14 | PASS | 55 错误码状态唯一（R-001，G-02 关闭） |
| C-15 | NI | `NO_ERROR_ENVELOPE_IMPL(handlers=[], envelope=False)`，path=`backend/src`（无 `exception_handler`/统一信封） |
| C-16 | PASS | 25 张表 DDL/迁移/ORM 三源一致 |
| C-17 | PASS | 25/25/25/25 |
| C-18 | NI | `NO_GRANT_MIGRATION`，path=`backend/alembic/versions` |
| C-19 | PASS | 41 个 system_config 键文档与迁移双向一致 |
| C-20 | PASS | 49 个事件与 payload 双向一致 |
| C-21 | NI | `NO_EVENT_EMITTER_CODE`，path=`backend/src` |
| C-22 | NI | `NO_REALTIME_CODE`，path=`backend/src/cyberlab/realtime` |
| C-23 | NI | `NO_SM_CODE`，path=`backend/src/cyberlab/sandbox_manager` |
| C-24 | PASS | `无带查询参数的路由实现`：当前仅 /healthz，无 Query 参数路由；路由实现后重新评估 |
| C-25 | NI | `NO_LLM_GATEWAY_CODE`：扫描零命中，但 gateway/security 机制代码不存在，不能断言安全 |
| C-26 | NI | `NO_AGENT_CODE`，path=`backend/src/cyberlab/agents` |
| C-27 | PASS | 45 依赖合规且全量锁定（R-002，锁文件 824a787，G-05 关闭） |
| C-28 | PASS | DoR P0/P1 全部 `[x]` |

**FAIL 清零记录（历史 4 个 FAIL → 现全部 PASS）**：

| FAIL（历史） | 严重度 | 根因 | 关联 G/裁决 | 关闭方式 | 现状态 |
|---|---|---|---|---|---|
| C-06 | P1 | 9 条字段级不一致（G-08/G-09）+ §3.5 响应视图未展开 52 项（G-03） | G-03/G-08/G-09、R-003/R-004 | phase2 v1.3.2 R-003 甲类统一 + 乙类等价规则；v1.4 §3.5 补齐 59 个显式模型 | PASS（94 对一致） |
| C-12 | P1 | 路由 `410 SANDBOX_LOST` 与 §3.2 首次登记 409 不一致 | G-02、R-001 | phase2 v1.3.2 删除 §3.2 的 409 重复行、保留 410 | PASS |
| C-14 | P1 | `SANDBOX_LOST` 同时登记 409/410（重复行 + 多 HTTP 状态） | G-02、R-001 | 同上（与 C-12 同根因一次关闭） | PASS |
| C-27 | P1 | requirements 范围版本无锁 + CI Actions 未固定 SHA | G-05、R-002 | 锁文件 824a787 全量 `==` 锁定 + Actions 固定 commit SHA | PASS |

**R-004 落盘后的重跑结论（2026-12-05，已执行）**：C-06 PASS（94 对，G-03 关闭）；C-12/C-14 PASS（G-02 关闭）；C-27 PASS（G-05 关闭）；C-04 待 W3 `artifacts/openapi.json` 生成后重跑、C-07 待 backend 模型落码后、C-08 待 `frontend/src/api/schema.gen.ts` 生成后，三者当前均为 NI，不得因 R-004 文档落盘宣称为 PASS；release 门槛仍不满足（NI 未清零），不得以 dev exit 0 宣称可发布。

## 9. 基线冲突与待确认问题

| ID | 冲突/缺口 | 影响 | 建议 | 级别 | 状态（2026-12-05） |
|---|---|---|---|---|---|
| G-01 | 现有 `.claude/agents/builder.md` 允许 builder 写 `docker/`、`scripts/`、`config/`，与本文 §1.1 仅 backend/frontend/tests 冲突 | 工具权限/提示词不一致，可能越界 | main Claude 按本文更新 builder.md；更新前本文优先，CI path-guard 阻断 | P0 | **【已闭环】** builder.md 已按 §1.1 收紧（仅 backend/frontend/tests 可写），保留 CI path-guard 兜底 |
| G-02 | phase2 §3.2 `SANDBOX_LOST` 同时登记 409 与 410 | 前端映射/审计 C-12、C-14 FAIL | 删除 §3.2 的 409 `SANDBOX_LOST`，保留 410（与 §3.3 路由一致）；phase2 升 v1.3.2 | P1 | **【已闭环】** R-001 已写入 phase2 v1.3.2（删除 409 重复行、保留 410）；§5.6/§5.7/phase1 M-02/时序图核验无 409 依赖；待重跑 C-12/C-14 确认 PASS |
| G-03 | phase2 §3.5 仅显式定义 41 个请求/事件模型；响应视图仅写“同名同字段”，未逐字段展开 | 其余未展开响应视图的字段级审查；R-003 后 C-06 因此判 NI | 按 R-004 决策：后端以显式 Pydantic 响应模型为准（extra=forbid），OpenAPI/前端类型由生成物锁定；architect 出方案草案并说明 C-04/C-07/C-08 影响 | P1 | **【已闭环】** R-004 已落盘 phase2 v1.4：§3.5 补齐 59 个显式模型（合计 101 类）+ §5.18 OpenAPI/前端类型锁定；C-06 实测 PASS（94 对） |
| G-04 | phase1 头部写基线 brief v0.2，phase2 §0 写 phase1 v1.0，实际 phase1 为 v1.1 | 追溯版本漂移 | architect 更新 phase2 §0 引用；phase1 仅历史，不影响代码 | P2 | **【已闭环】** phase2 v1.3.2 §0 已将 phase1 引用更新为 v1.1（R-005） |
| G-05 | `backend/requirements.txt` 与 `backend/requirements-dev.txt` 使用范围版本，无锁文件；CI Actions 亦为 tag 版本 | 构建不可复现，依赖漂移；C-27 FAIL | 全量 `==` 锁定（R-002，流程见 §3.3.1，覆盖 requirements-dev.txt）；Actions 固定 commit SHA（§3.5）；不引入 pip-tools/uv | P1 | **【已闭环】** R-002 已落地：锁文件全量 `==`（824a787，Python 3.12 生成）；Actions SHA 固定（§3.5，用户复核出处待办）；C-27 实测 PASS |
| G-06 | 现有 `contract_audit.py` 仅读 docs、7 项检查、无三态/自测；21 项新检查未落码 | 本方案暂不可执行 | 经授权 audit-maintainer 单独 PR 重写；先过 `--self-test`，再接入 CI | P1 | **【已闭环】** v2.1 重写完成：28 项全部注册，28 个自测用例单元（27 个 `run_case` 夹具 + 1 组全局不变量断言）exit 0，CI 已接入 |
| G-07 | §3.3.1 查询参数表用 `{id}`，§3.3 路由用 `{class_id}`/`{session_id}` | 文档路径参数命名不一致，C-24 可能误报 | 统一 §3.3.1 为完整参数名；phase2 补丁版 | P2 | **【已闭环】** phase2 v1.3.2 §3.3.1 八处 `{id}` 已改为 `{class_id}`/`{session_id}`（R-005） |
| G-08 | phase2 §3.4 TS `ApiError` 将 `error` 内嵌展平为 `{code,message,details,request_id}`，§3.5 Pydantic 为 `ApiError{error: ApiErrorBody}`，字段形态不一致 | C-06 FAIL；前端错误映射/类型生成不一致 | phase2 下一补丁版统一为 `ApiError{error: ApiErrorBody}`（TS 与 Pydantic 同名同字段）；C-06 解析器同步兼容 | P1 | **【已闭环】** phase2 v1.3.2 R-003 甲类统一 TS 为 `ApiError{error: ApiErrorBody}`，与 §3.5 同名同字段；待重跑确认该条 details 清零 |
| G-09 | phase2 §3.4/§3.5 另有 8 条字段级不一致：`TeacherReviewRequest.manual_scores`、`ReReviewRequest.manual_scores`、`AssignmentCreateRequest.max_attempts`、`ExecutionSpec.requested`、`ExecutionSpec.timeout_seconds`、`TimelineEntry.occurred_at`、`EventView.created_at`、`SystemConfigUpdateRequest.config_json` | C-06 FAIL（与 G-08 合计 9 条） | architect 在 phase2 下一补丁版逐条统一字段名/可空/类型；与 G-08 同批升版；用户确认 | P1 | **【已闭环】** R-003 甲类已写入 phase2 v1.3.2（`ManualScores`、`max_attempts`、`requested`、`timeout_seconds`）；3 条乙类等价规则已随 `audit/*` PR 合入 v2.2 并附 11 个 c06 正反夹具；C-06 实测 PASS |

以上均为“只上报、不静默假设”。**G-01~G-09 已全部闭环**（G-01/G-02/G-04/G-06/G-07/G-08 见各状态列；G-09 甲类+乙类均闭环；G-05 闭环；G-03 经 R-004 闭环）。dev 审计实测 13 PASS / 0 FAIL / 15 NI，exit 0（§8.8）；15 项 NI 为“文档有、代码无”的待实现项，release 门槛（§6.2.1）未达成，不得以“dev 下 NI 不阻断”为由宣称可发布。所有 G 项均不得由 builder 直接修改 docs/phase2 解决。

### 9.1 当前工作区变更集提交拆分（F14）

当前工作区变更集跨 `scripts/`、`.github/`、`docs/` 三类受保护路径。按 §1.4 path-guard 与 §1.6，提交时必须拆分为三个独立 PR，不得混合：

| 变更类 | 路径 | 分支前缀 | PR 要求 |
|---|---|---|---|
| 审计脚本与清单 | `scripts/contract_audit.py`、`tests/contract/manual_review_list.md` | `audit/*` | 按 §1.6 第 2 条：独立 `audit/*` PR、`audit-change` 标签、main/用户批准、附 `--self-test` 通过证据；先合并，后续 PR 才能引用新脚本 |
| CI 工作流 | `.github/workflows/contract-audit.yml` | `ops/*` | 按 §1.6 第 3 条：受控资产变更，需用户知情；不得新增/升级 Actions；SHA 固定按 G-05 处理 |
| 治理文档 | `docs/development-governance.md` | `docs/*` 或 `architect/*` | 本文件 v1.2/v1.3 变更；按 §1.6 第 1 条授权范围，仅限本文 |

顺序：`audit/*` -> `ops/*` -> docs 授权 PR。任一 PR 不得夹带其他两类路径；`git commit` 前按本表拆分，禁止单次提交同时包含 `scripts/`、`.github/`、`docs/` 变更。审计脚本 PR 未合并前，CI 仍使用 base 分支脚本（§6.4），不得以 HEAD 脚本自证。

> 本文修改须升版并遵守 §2.6。builder 只读。

## 交付粒度与依赖分支（R-044 追加）

未开始阶段单 PR 以 250 行为复核点，同一可独立验收的业务变更及其测试可合至 500 行，按增删合计。不得突破已批任务预算。预计超过 500 行或存在独立回滚边界，先按业务能力拆分。保留逐文件估算、阶段停点、80% 复核、§2.6 的路径分离和专项安全审查。
独立变更直接基于 main。紧密依赖优先同 PR 分提交。必须分 PR 时先合契约，再交依赖实现，等待期间在本地组合树验证。前置批次进入 main 后一次对齐，按内容核对差分，压缩合并不依赖旧提交祖先关系。仅冲突、基线影响或门禁要求触发再次对齐。复用未变范围审查，最终提交仍须 CI，合并按 §2.6 执行。
