# W3 首批作业与会话准入

基线 42ede78，brief v0.4、phase2 v1.22.1（P）、治理 §2.2.1 与 §2.6，R-045/046。US-001/002/009/010/011。本包不授权部署。允许技能为空。

## 已有依据的执行范围

| 阶段 | 允许路径与增删估算 | 上限 / 停点 | 可验收结果 |
|---|---|---|---|
| 记录 | docs/contract-review-decision-log.md 10，docs/tasks/W3-00-runtime-ADR.md 24，本文件 20，docs/progress/PROGRESS.md 1 | 140 / 112 | 五项裁决、运行时边界、业务范围归档 |
| A1 | backend/src/cyberlab/common/db/repositories/classes.py 50，backend/tests/integration/test_assignments.py 105 | 240 / 192 | 本班教师查询。实际在任且启用，跨班、未知、撤权一致拒绝。状态与场景过滤、分页不能越权 |
| A2 | backend/src/cyberlab/common/db/repositories/sessions.py 60，backend/tests/integration/test_session_admission.py 170 | 320 / 256 | R-045 学生级锁、活动配额与历史编号。独立连接验证争位、回滚及存量不变 |

A1 与 A2 分别验证数据库行为，不发布不完整的 HTTP 路由。两个阶段均不自行决定学生可见性或新增事件。每文件核对差分，独立审查权限、并发和负测，dev 审计基线 20/0/8。最终以每个 PR 的检查为准。

独立决策包 W3-D1–D4 仅 docs/tasks/W3-admission-decision.md 约 32 行，预算 60，停点 48。涉及作业可见性、次数、写审计和会话去重。未决定时仅暂停依赖这些规则的公开入口。

## 组合退出条件

真实教师布置并激活，学生只能选择获授权的日志场景。管理员收紧配额后两个作业争一席，仅一个 202，另一个 429 带 Retry-After。独立连接核对持久状态、回滚、事件及撤权。预置数据、内部查询或模拟结果均不能单独宣称业务闭环。

## R-047 · #133 用户手合后续（904d339）

D1–D4 已决定。A1/A2 已合并，沿用教师单语句授权查询及学生级准入锁。以下执行范围按治理末节分批，契约由 architect 升版并合入后才接通公开路径。受保护验收另行授权，不阻塞 D1。

| 阶段 | 文件与增删估算 | 预算 / 停点 | 退出证据 |
|---|---|---|---|
| 契约 | docs/phase2-architecture.md 105，docs/contract-review-decision-log.md 13，本文件 20，docs/progress/PROGRESS.md 1 | 260 / 208，phase2 单独 200 / 160 | 审计 20/0/8 不退，核对事件、DTO、授权与目标迁移 |
| B1 班级作业读 | api/schemas/classes.py 18，api/v1/classes.py 25，common/db/repositories/classes.py 48，integration/test_assignments.py 117 | 320 / 256 | 两班三角色，教师全状态，学生在开放期有效，跨班和未知不可区分，筛选与续页重验 |
| B2 场景读 | api/schemas/scenarios.py 22，api/v1/scenarios.py 52，common/db/repositories/scenarios.py 70，main_api.py 2，integration/test_scenarios.py 134 | 400 / 320 | 首次布置前教师可选，详情同权，公开投影、撤权、下架、无重复行 |
| B3 作业审计 | events/types.py 30，events/store.py 24，unit/test_event_types.py 65 | 180 / 144 | 旧事件与新增事件分验。错误信封、可见性或敏感字段在取号前拒绝，无写入或通知 |
| B4 作业写 | api/schemas/assignments.py 38，api/v1/assignments.py 95，common/db/repositories/assignments.py 85，main_api.py 2，integration/test_assignment_writes.py 155 | 490 / 392 | 草稿→激活→学生可读→关闭→延期重开。独立回读；锁后撤权、非法头、归档与审计失败无写入 |

代码路径相对 backend/src/cyberlab，测试路径相对 backend/tests。逐阶段复估，严禁超预算先写后拆。不增依赖。B1/B2 实测真实鉴权与 PostgreSQL，复用原班级鉴权、游标和错误约定，学生授权在过滤和分页前执行。共享规则只维护一处，不新增服务。

D4 与 B1/B2 分离。先补独立审计覆盖，再独立迁移，最后接通日志会话。请求摘要不可进入响应、日志或事件。迁移前复核已有 0003/0004、旧记录和唯一范围，另出按文件预算。不能拿新列尚未落库的组合或仅仓储测试宣布 POST /sessions 完成。

## e7b6441 交付与组合验证

B1 与 B2 共用授权查询，合计增删 477 行，两阶段分别 189、288。B3 独立交付。B4 依赖两者，在本地组合树用真实 HTTP 验证，前置合入后只对齐一次。B4 复估按上表文件顺序 41、91、73、2、174，预算与停点不变。

D4 按 R-048 分开。审计三文件估算见专项授权，实际增删 178 行。组合树不得随业务提交审计差分。先前的历史重放固定到原版；新增版本独立验证。无新增依赖。
- 本地迁移预验仅 backend/alembic/versions/0005_session_digest.py 40、backend/src/cyberlab/db/models/sessions.py 7，预算 100、停点 80。迁移前先验证现行 0004。迁移只增加可空请求摘要与学生范围唯一索引。
- 后续回归仅 backend/tests/test_migrations.py 108、backend/tests/test_grants.py 18、backend/tests/integration/test_config_history.py 12，预算 220、停点 176。核对旧行保持、同学生冲突、跨学生复用、多 NULL、含摘要禁止降级、空库往返、各版本矩阵与重放。保留原断言保护。
- 文档归档仅 docs/contract-review-decision-log.md 8、本文件 10、docs/progress/PROGRESS.md 1，预算 50、停点 40。

## 日志会话组合验收 · 72ba4c0

#138–141 已合入。B4 和 0005 分别基于 main 提交，二者在本地组合验证，不能以组合结果代替最终 CI 或上线授权。实库 0005 到 head、角色、往返、旧行和拒绝有损降级均验证后，才挂载隔离测试应用。沿用 R-046、R-047 与 R-048。允许技能为空。

| 阶段 | 文件与增删估算 | 预算 / 停点 | 真实验收 |
|---|---|---|---|
| 物理基线预验 | docs/phase2-architecture.md 约 34 | 90 / 72 | 仅在本地迁移树核 25 表、81 个命名索引、125 权限单元。#143 手合后独立文档 PR 将 §2.4.2 并入 §2.2，C-16 禁止降回 0004 |
| S1 锁与读取 | common/db/repositories/sessions.py 115，integration/test_session_admission.py 115 | 320 / 256 | 复用 A2 学生锁，锁后以新语句复核凭据与资源，去重早于尝试和配额。已退班、归档、过期与下架拒绝 |
| S2 日志事务 | api/schemas/sessions.py 80，api/v1/sessions.py 120，api/middleware/errors.py 15，integration/test_log_session_start.py 150 | 490 / 392 | 教师创建与激活，学生选择后经真实 HTTP 创建及重放，独立回读会话、推演和事件。失败共同回滚。验证响应及错误无请求标识或摘要 |
| S3 并发 | integration/test_log_session_concurrency.py 150 | 220 / 176 | 双连接同键只建一次，跨作业争最后名额，重启与撤权后重放，通知和回滚无重复 |
| 归档 | 本文件 16，docs/progress/PROGRESS.md 1 | 40 / 32 | 记录已提交与仅本地验证的边界 |

业务路径相对 backend/src/cyberlab，测试相对 backend/tests。S1–S3 逐阶段审查，累计超单 PR 上限时按准入读取和 HTTP 事务拆分。测试仅使用合成日志场景，预置已发布场景不算场景管理、数据集接口或评分已交付。

生产应用不注册未完成的路由。Web 分支缺少可用沙箱与分期拒绝契约，见决策专用 #144。该项单独决定，不能用模拟成功替代。若分期方案获批，须先同步契约，再验无权用户无法枚举、拒绝无业务写入、无外部调度。

## D5 接通范围 · 77fffdc

#142–145 已手合，R-049 记录分期边界。0005 已在隔离库验证旧数据、唯一范围、权限、降级保护及往返。物理基线与分期契约同一文档 PR 分提交，前者先同步已合入结构。仅在本地组合验证期间使用合成场景，不部署。

| 阶段 | 逐文件增删估算 | 预算 / 停点 | 验收 |
|---|---|---|---|
| D5 文档 | 前置物理同步实际 39，docs/phase2-architecture.md 分期追加约 55，docs/contract-review-decision-log.md 8，本文件 14，docs/progress/PROGRESS.md 1 | 全 PR 210 / 168，分期契约单独 110 / 88 | C-16 对照已迁移结构、503 唯一映射、阶段顺序与权限 |
| S4 正式入口 | common/db/repositories/sessions.py 12，api/v1/sessions.py 24，main_api.py 2，integration/test_log_session_start.py 24，integration/test_log_session_concurrency.py 25，integration/test_session_rollout.py 110 | 280 / 224 | 两类场景真实鉴权、重放、503、无副作用，保留 S2/S3 回归 |

S1 仅内部读取。S2/S3 在此前隔离应用中已验证，S4 改用实际应用启动流程和路由注册，不在测试中单独挂载入口。按治理末节逐批对齐。合入前置契约后再交依赖实现。若合计超过 500 行，先按准入逻辑、HTTP 事务与并发验收拆分，保留每阶段的真实测试。
- 未登录、跨班、退班、关联不符或同键异作业不得被 503 覆盖。已有授权重放核对当前关联与响应投影，拒绝回显标识、摘要或其他任务细节。
- 未命中重放的 Web 请求即使次数或活动配额已满，仍按分期规则拒绝。独立连接比较会话、摘要、推演、任务、沙箱和事件，核对无通知、无外部调度。未授权启用学生环境。

## 教师核实学生会话 · aab133c

#148 已接通日志创建。#149 由用户手合，按 R-050 先固化列表契约。仅在隔离合成环境组合验证，契约合入后再提交实现。保持 R-046 和 D5 限制。路径同 S2。

| 阶段 | 逐文件增删估算 | 预算 / 停点 | 验收 |
|---|---|---|---|
| D6 | docs/phase2-architecture.md 45，docs/contract-review-decision-log.md 8，本文件 12，docs/progress/PROGRESS.md 1 | 130 / 104 | 列表与订阅、创建权限分别核对，不扩展详情或采集 |
| L1 | common/db/repositories/sessions.py 85，api/v1/sessions.py 75，api/schemas/sessions.py 20，integration/test_session_list.py 195 | 500 / 400 | 教师发布、学生启动、教师按学生和作业核实同一会话。覆盖三角色、归档退班、换任后续页、班级错配、外班与未知同拒、参数错误、同刻分页、时间端点和摘要不外泄 |

L1 复用 SessionView 和现有分页约定，单语句限权与过滤，账号状态及凭据每页复核。独立审查权限与负测，dev 基线 20/0/8。

## 同作业尝试验收与后续依赖 · 3bc3eb9

- 依据 W3-plan 第 29 行、R-045、phase2 §2.5，S5 仅 backend/tests/integration/test_log_session_concurrency.py 估增删 85，预算 150、停点 120。独立于 L1。沿用真实 HTTP 与隔离库，双键同作业有足够名额时必须得到两个不同编号。另触发真实数据库唯一冲突，验证 409 ATTEMPT_CONFLICT、事务回滚及重查。禁止模拟成功或改运行逻辑。
- 本次归档仅本文件约 7 行、docs/progress/PROGRESS.md 1 行，预算 30、停点 24。按 §3.3 逐方法核对公开 HTTP 路由，四种 range 方法分别计数，WS 单列。主线应用 OpenAPI 仅匹配 33/86，T08 全量导出仍受阻。此数只衡量路由登记。
- 下一步先核对日志数据读取与提交。§5 日志流程要求结束时入队评价，未提交转缺证据。S-07 规定 completing 仍占名额。未提交的 sim_run 终态需随结束阶段裁决。评价入队、重试和完成语义具备前，暂停结束与释放验收。

## 合成日志练习 · 4b00ca3

用户已合入 #152–154，R-051 按 D7 交付。只在隔离合成环境验收，不部署。路径相对 backend/src/cyberlab 和 backend/tests。按 v1.26 先固化契约，复用会话授权与事务，不另建数据服务。

| 阶段 | 逐文件增删估算 | 上限 / 停点 | 验收 |
|---|---|---|---|
| 契约与规则 | phase2 85，治理 12，AGENTS 与 CLAUDE 各 8，决策日志 10，任务包 16，PROGRESS 2，含前次归档 | 240 / 192 | 角色与路径边界一致，D7 无权限扩张 |
| D7a 数据读取 | domain/log_analysis.py 100，api/schemas/sessions.py 30，common/db/repositories/sessions.py 55，api/v1/sessions.py 55，integration/test_log_dataset.py 125 | 500 / 400 | 教师布置、学生启动、分页、换任撤权、历史版本、缺失拒绝与不泄露 |
| D7b 最新提交 | api/schemas/sessions.py 65，common/db/repositories/sessions.py 95，api/v1/sessions.py 90，integration/test_log_submission.py 135 | 500 / 400 | 学生提交、教师回读、重放、异载与旧序、双连接竞争、回滚和提交后通知 |

按实际文件复核增删，两个业务阶段同 PR 仅限合计不超过 500 行。未交付的接口不挂载。dev 审计基线 20/0/8，独立核验授权、并发及无敏感字段。结束与评分分开验收。

## E1 · 实验评估的日志实战分

基线 cd981c4，R-053，§5.9。按治理 v1.6 §2.6 同一 PR 先固化契约再提交实现。仅在隔离库验证。不得直接调用其他智能体，不对外提供答案或分数，不写成绩，不改变会话和名额。

| 阶段 | 文件与增删估算 | 上限 / 复核 |
|---|---|---|
| 依据与存档 | phase2 60，决策日志 6，本文件 12，PROGRESS 1 | 110 / 88 |
| E1 | backend/src/cyberlab 下 agents/__init__.py 1、agents/evaluator.py 150、common/db/repositories/evaluation.py 80、dispatcher/handlers/log_evaluation.py 12（含包标记），backend/tests 下 unit/test_evaluator.py 85、integration/test_log_evaluation.py 90 | 全 PR 500 / 400 |

验收真实配置和持久化合成提交的 68.33 算例，区分空提交、未提交与缺失证据，覆盖重叠匹配、时间边界、版本错配、输出脱敏。智能体代码行覆盖率至少 90%。首次引入 agents 后 C-26 应从未实现转通过，dev 预期 21/0/7，其他项不得回退。worker 内部只读入口连接证据与评分，按 §1.4 不从 API 直调。D7b 合入前用合成记录验证读取，另在组合树核对实际 HTTP 提交。队列、自动触发、评价落库与释放名额另验。

## E2–E3 · 日志评价与名额释放（7f14486）

#156、#157 已合入，D7b 与 E1 联测见 #158。R-054 仅隔离合成练习，复用 PostgreSQL、现有配置、任务及事件，不开新服务或新增权限。运行路径相对 backend/src/cyberlab，测试相对 backend/tests/integration。

| 阶段 | 文件增删估算 | 预算 / 复核 | 验收 |
|---|---|---|---|
| 契约及归档 | phase2 80，决策日志 6，本文件 13，PROGRESS 2 | 130 / 104 | 按 v1.6 与 E2a 同 PR 分提交 |
| E2a | dispatcher/handlers/log_evaluation.py 85、common/db/repositories/evaluation.py 85、test_log_completion.py 150 | 含文档 500 / 400 | 真 worker 受理已领取任务。绑定、并发、权重、扣分、缺证据、重复完成、回滚、事件与配额 |
| E2b | dispatcher/worker.py 130、common/db/repositories/tasks.py 85、test_log_worker.py 150 | 500 / 400 | 只领取本期任务。失败重试、超时、重启恢复、并发互斥、事件与提交后通知 |
| E3 | api/v1/sessions.py 65、api/schemas/sessions.py 8、common/db/repositories/sessions.py 60、test_log_end.py 140 | 500 / 400 | 本人提交后结束，双请求只入队一次，失败保留占位，成功释放后再建会话。先与 D7b 组合验收 |

独立代码及 Dispatcher 专项安全审查。审计基线 21/0/7。只有实际完成的阶段计入交付，不将自动草稿当作教师确认成绩。

### R-054 组合验收补记

E2b 增补 main_worker.py 与执行事务共享锁，实计 480 行。常规 worker 以 cyberlab_worker 运行，独占恢复前先停止旧实例。守护连接意外关闭时仍须在领取、执行和失败写回事务复核角色及互斥。E3 增补 middleware/errors.py 的输入保密，实计 345 行。独立验收结束与提交争用、拒领外来任务、自动草稿和缺证据、回滚及 429 到 202 的释放。

## R-056 · 合成日志评价卡读取

治理 §2.6、phase2 v1.28 §3.3.10。只交付按会话和按评价 ID 的详情 GET，不开放初评写入。学生先确认报告的前置条件保持不变。独立审查和授权边界专项审查，dev 基线 21/0/7。

- 文档阶段估算 phase2 37、决策日志 4、本文件 9、PROGRESS 2 行，预算 80，复核 64。
- 业务阶段相对 backend/src/cyberlab，api/schemas/evaluations.py 40、api/v1/evaluations.py 55、main_api.py 3、common/db/repositories/evaluation_read.py 80。测试 backend/tests/integration/test_evaluation_read.py 175。含文档总预算 500，400 行停点。
- 分两阶段调用 builder，先实现路由、投影与授权（预估 178），再补真实数据库测试（预估 175）。两路均验角色、本人历史、退班和换任、防枚举、关联错配、缺证据与异常数据拒绝、无内部明细。不得新增依赖、权限或采集。

## R-057 · 合成日志报告

仅隔离合成场景，按 phase2 v1.29 执行。路径相对 backend/src/cyberlab，测试相对 backend/tests/integration。每包上限 500、400 复核、250 检查。逐包先实现再单独调用补测试。dev 21/0/7，独立及安全专项审查。

| 包 | 文件增删估算 | 真实验收 |
|---|---|---|
| A | phase2 65、决策 4、任务包 11、PROGRESS 2。agents/reporter.py 50、common/db/repositories/reports.py 85、dispatcher/handlers/log_report.py 65、test_log_report.py 145 | 预置已领取任务，worker 身份校验、草稿及缺证据、事件、幂等、错绑拒绝与原子回滚 |
| B | common/db/repositories/tasks.py 65、dispatcher/worker.py 22、test_log_report_worker.py 120 | 真实调度、恢复互斥、拒领、失败隔离、评价回归 |
| C | api/schemas/reports.py 15、api/v1/reports.py 60、api/middleware/errors.py 4、main_api.py 2、common/db/repositories/reports.py 56、test_report_generate.py 120 | 真实 HTTP 入队、师生并发防重、角色撤权、保密、worker 生成 |

B、C 复用 A 的契约。确认和初评各自先落契约再实现。

## R-058 · 报告读取和学生本人确认

phase2 v1.30。预算 500，250 检查，400 停点复核。相对 backend/src/cyberlab，逐阶段复估，先源文件，再测试。

- 契约阶段 phase2 57、决策 4、任务包 8、PROGRESS 2 行。
- 实现阶段 common/report_template.py 20、agents/reporter.py 20、api/schemas/reports.py 25、common/db/repositories/evaluation_read.py 4、common/db/repositories/reports.py 65、api/v1/reports.py 75。
- backend/tests/integration/test_report_confirm.py 150。真实 GET 与确认，覆盖历史权限、换任退班、拒绝代签、错绑损坏、并发重复、冻结及事件回滚。独审与安全专项，dev 21/0/7。

## R-059 · 日志教师初评与最终成绩

phase2 v1.31，按 A、B 分 PR，每包上限 500，250 检查、400 停点。路径相对 backend/src/cyberlab，仓储相对 common/db/repositories，测试相对 backend/tests/integration。

- A 契约 phase2 75、决策 4、本包 10、PROGRESS 2。计分及读取 common/review_scores.py 58、仓储 evaluation_review.py 82、evaluation_read.py 6、reports.py 18、api/v1/evaluations.py 23、api/v1/reports.py 7。分阶段补 test_evaluation_review_read.py 120、test_review_scores.py 46。
- B 初评事务仓储 reports.py 24、teacher_review.py 98，api/schemas/evaluations.py 36、api/v1/evaluations.py 52、api/middleware/errors.py 4、main_api.py 2。测试 test_teacher_review.py 130、test_teacher_review_api.py 102。
- 先验算及三路读取，再原子写入。缺失与零分分开、精度和快照、截止、跨班及撤权、未确认拒绝、并发唯一修订、事件回滚与输入保密必须真实验证。独审与专项审查，dev 基线 21/0/7。

## W3 日志组合验收 · R-054 至 R-059

基线 29bb683。按本包组合退出条件及 W3-plan 第 4 项，仅验证隔离合成日志，不改生产代码、测试标准、权限或部署。文档阶段本文件 6 行、PROGRESS 2 行。测试阶段新增 backend/tests/integration/test_w3_log_flow.py 约 145 行。总预算 250，200 停点，dev 21/0/7，独立审查和授权专项复核。

同一流程经教师布置、管理员限额、两个作业争一席、学生提交及结束、worker 评价、重新准入、报告确认与教师初评。独立连接验证状态、事件和修订，检查失败请求无副作用、跨班拒绝、变更权重后旧成绩保留原快照、新评价使用新权重。纯夹具或内部查询不得替代业务入口。
