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
